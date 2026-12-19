use chrono::{DateTime, NaiveDateTime, Timelike, Utc};
use serde::Serialize;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use sqlx::{PgPool, Postgres, Row, Transaction};
use uuid::Uuid;

use crate::{
    BackendRuntimeConfig, BackendRuntimeError,
    backend_runtime::build_moments_diary_cron_scheduler_runtime_plan_from_env,
    public_api::error::ApiError,
    social_auto_rules::{DiaryAutoRule, MomentAutoRule, MomentSchedule},
    social_tasks::{SocialTaskKind, SocialTaskStatus, SubmitSocialTask, submit_task},
};

#[derive(Debug, Serialize)]
pub struct ScheduleResult {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub kind: SocialTaskKind,
    pub decision: &'static str,
    pub task_id: Option<Uuid>,
    pub error_code: Option<&'static str>,
    pub error_message: Option<String>,
    #[serde(skip)]
    pub notify_queued: bool,
}

struct Occurrence {
    key: String,
    roll: Option<f64>,
    decision: &'static str,
}

/// Clock and randomness are supplied by the caller; PostgreSQL owns deduplication and quota.
pub async fn tick(
    pool: &PgPool,
    now: DateTime<Utc>,
    random: &(dyn Fn() -> f64 + Sync),
) -> Result<Vec<ScheduleResult>, ApiError> {
    let candidates = sqlx::query("SELECT c.user_id, c.id FROM ai_characters c JOIN users u ON u.id=c.user_id WHERE u.status='active' AND (c.diary_enabled OR c.moment_enabled) ORDER BY c.user_id,c.id")
        .fetch_all(pool).await?;
    let mut results = Vec::new();
    for row in candidates {
        for kind in [SocialTaskKind::Diary, SocialTaskKind::Moment] {
            results.push(
                schedule_character(pool, row.get("user_id"), row.get("id"), kind, now, random)
                    .await?,
            );
        }
    }
    Ok(results)
}

async fn save_state(
    tx: &mut Transaction<'_, Postgres>,
    result: &ScheduleResult,
    now: DateTime<Utc>,
) -> Result<(), ApiError> {
    sqlx::query("INSERT INTO social_schedule_state(user_id,character_id,kind,decision,job_id,error_code,error_message,checked_at) VALUES($1,$2,$3,$4,$5,$6,$7,$8) ON CONFLICT(user_id,character_id,kind) DO UPDATE SET decision=EXCLUDED.decision,job_id=EXCLUDED.job_id,error_code=EXCLUDED.error_code,error_message=EXCLUDED.error_message,checked_at=EXCLUDED.checked_at")
        .bind(result.user_id).bind(result.character_id).bind(result.kind.as_str()).bind(result.decision)
        .bind(result.task_id).bind(result.error_code).bind(&result.error_message).bind(now).execute(tx.as_mut()).await?;
    Ok(())
}

async fn schedule_character(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    kind: SocialTaskKind,
    now: DateTime<Utc>,
    random: &(dyn Fn() -> f64 + Sync),
) -> Result<ScheduleResult, ApiError> {
    let mut tx = pool.begin().await?;
    // Use the same lock order as manual submissions, before checking occupied quota.
    sqlx::query("SELECT pg_advisory_xact_lock(hashtextextended($1,0))")
        .bind(format!("social-submit:{user_id}:{}", kind.as_str()))
        .execute(tx.as_mut())
        .await?;
    let row = sqlx::query("SELECT u.status,u.timezone,c.diary_enabled,c.moment_enabled,c.diary_auto_rule,c.moment_auto_rule FROM ai_characters c JOIN users u ON u.id=c.user_id WHERE c.id=$1 AND c.user_id=$2 FOR SHARE OF c,u")
        .bind(character_id).bind(user_id).fetch_optional(tx.as_mut()).await?;
    let mut result = ScheduleResult {
        user_id,
        character_id,
        kind,
        decision: "disabled",
        task_id: None,
        error_code: None,
        error_message: None,
        notify_queued: false,
    };
    let Some(row) = row else { return Ok(result) };
    let enabled: bool = row.get(if kind == SocialTaskKind::Diary {
        "diary_enabled"
    } else {
        "moment_enabled"
    });
    if !enabled || row.get::<String, _>("status") != "active" {
        save_state(&mut tx, &result, now).await?;
        tx.commit().await?;
        return Ok(result);
    }
    let timezone: String = row.get("timezone");
    let valid_timezone: bool =
        sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM pg_timezone_names WHERE name=$1)")
            .bind(&timezone)
            .fetch_one(tx.as_mut())
            .await?;
    if !valid_timezone {
        result.decision = "invalid_configuration";
        result.error_code = Some("invalid_timezone");
        result.error_message = Some("User timezone is not a recognized IANA timezone".into());
        save_state(&mut tx, &result, now).await?;
        tx.commit().await?;
        return Ok(result);
    }
    let local: NaiveDateTime = sqlx::query_scalar("SELECT $1::timestamptz AT TIME ZONE $2")
        .bind(now)
        .bind(&timezone)
        .fetch_one(tx.as_mut())
        .await?;
    let minute = (local.hour() * 60 + local.minute()) as u16;
    let rule: Value = row.get(if kind == SocialTaskKind::Diary {
        "diary_auto_rule"
    } else {
        "moment_auto_rule"
    });
    let parsed = if kind == SocialTaskKind::Diary {
        DiaryAutoRule::parse(&rule)
            .map(|rule| (minute >= rule.time.value(), "daily".to_string(), None))
    } else {
        MomentAutoRule::parse(&rule).map(|parsed| {
            let revision = format!("{:x}", Sha256::digest(rule.to_string().as_bytes()));
            let (due, key) = match parsed.schedule {
                MomentSchedule::FixedTime(time) => (minute >= time.value(), "daily".to_string()),
                MomentSchedule::Probability {
                    interval_minutes, ..
                } => (true, format!("{revision}:{}", minute / interval_minutes)),
                MomentSchedule::RandomWindow { start, end, .. } => (
                    (start.value()..end.value()).contains(&minute),
                    format!("{revision}:{minute}"),
                ),
            };
            (due, key, Some(parsed))
        })
    };
    let (due, key, moment_rule) = match parsed {
        Ok(value) => value,
        Err(error) => {
            result.decision = "invalid_configuration";
            result.error_code = Some("invalid_auto_rule");
            result.error_message = Some(error.to_string());
            save_state(&mut tx, &result, now).await?;
            tx.commit().await?;
            return Ok(result);
        }
    };
    if !due {
        result.decision = "not_due";
        save_state(&mut tx, &result, now).await?;
        tx.commit().await?;
        return Ok(result);
    }
    let key = format!("{}:{key}", local.date());
    if let Some(prior) = sqlx::query("SELECT job_id FROM social_schedule_occurrences WHERE user_id=$1 AND character_id=$2 AND kind=$3 AND occurrence_key=$4")
        .bind(user_id).bind(character_id).bind(kind.as_str()).bind(&key).fetch_optional(tx.as_mut()).await? {
        result.decision="duplicate";
        result.task_id=prior.get("job_id");
        save_state(&mut tx,&result,now).await?;
        tx.commit().await?;
        return Ok(result);
    }
    let mut occurrence = Occurrence {
        key,
        roll: None,
        decision: "created",
    };
    if let Some(rule) = moment_rule {
        let occupied: i64 = sqlx::query_scalar(MOMENT_DAILY_QUOTA_QUERY)
            .bind(user_id)
            .bind(character_id)
            .bind(local.date())
            .bind(&timezone)
            .fetch_one(tx.as_mut())
            .await?;
        if occupied >= rule.daily_max_posts {
            occurrence.decision = "quota_reached";
        } else {
            let probability = match rule.schedule {
                MomentSchedule::FixedTime(_) => None,
                MomentSchedule::Probability { probability, .. } => Some(probability),
                MomentSchedule::RandomWindow {
                    start,
                    end,
                    expected_posts,
                } => Some(expected_posts as f64 / f64::from(end.value() - start.value())),
            };
            if let Some(probability) = probability {
                let roll = random();
                if !roll.is_finite() || !(0.0..1.0).contains(&roll) {
                    return Err(ApiError::internal(
                        "Scheduler random source returned an invalid probability",
                    ));
                }
                occurrence.roll = Some(roll);
                if roll >= probability {
                    occurrence.decision = "not_selected";
                }
            }
        }
    }
    result.decision = occurrence.decision;
    if occurrence.decision == "created" {
        let request = SubmitSocialTask {
            user_id,
            character_id,
            kind,
            business_key: if kind == SocialTaskKind::Diary {
                format!("{character_id}:{}", local.date())
            } else {
                format!("scheduled:{character_id}:{}", occurrence.key)
            },
            target_date: (kind == SocialTaskKind::Diary).then_some(local.date()),
            source_interaction_id: None,
            input: if kind == SocialTaskKind::Diary {
                json!({"character_id":character_id,"target_date":local.date()})
            } else {
                json!({"character_id":character_id,"trigger_type":"scheduled"})
            },
        };
        let key_hash = format!(
            "{:x}",
            Sha256::digest(format!(
                "{user_id}:{character_id}:{}:{}",
                kind.as_str(),
                occurrence.key
            ))
        );
        let task = submit_task(&mut tx, &request, &format!("schedule:{key_hash}"), now).await?;
        result.task_id = Some(task.id);
        result.notify_queued = task.status == SocialTaskStatus::Queued;
    }
    sqlx::query("INSERT INTO social_schedule_occurrences(user_id,character_id,kind,occurrence_key,local_date,rule,random_value,decision,job_id,created_at) VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)")
        .bind(user_id).bind(character_id).bind(kind.as_str()).bind(&occurrence.key).bind(local.date()).bind(rule)
        .bind(occurrence.roll).bind(occurrence.decision).bind(result.task_id).bind(now).execute(tx.as_mut()).await?;
    save_state(&mut tx, &result, now).await?;
    tx.commit().await?;
    Ok(result)
}

pub async fn run(config: &BackendRuntimeConfig) -> Result<(), BackendRuntimeError> {
    let plan = build_moments_diary_cron_scheduler_runtime_plan_from_env()?;
    let pool = sqlx::postgres::PgPoolOptions::new()
        .connect(&config.database_url)
        .await?;
    let queue = (!config.redis_url.trim().is_empty())
        .then(|| redis::Client::open(config.redis_url.trim()))
        .transpose()?
        .map(|client| crate::social_worker::RedisSocialTaskQueue {
            client,
            moments_queue: format!("{}:tasks-v1", config.moments_queue_name),
            diary_queue: format!("{}:tasks-v1", config.diary_queue_name),
        });
    let mut iteration = 0usize;
    loop {
        let results = tick(&pool, Utc::now(), &rand::random::<f64>)
            .await
            .map_err(|error| {
                BackendRuntimeError::Worker(format!("Social scheduler failed: {}", error.detail))
            })?;
        for result in results {
            if result.decision == "created"
                && result.notify_queued
                && let (Some(queue), Some(task_id)) = (&queue, result.task_id)
            {
                crate::social_worker::notify_queue_best_effort(queue, task_id, result.kind).await;
            }
            println!("{}", serde_json::to_string(&result)?);
        }
        iteration += 1;
        if plan
            .max_iterations
            .is_some_and(|maximum| iteration >= maximum)
        {
            return Ok(());
        }
        tokio::time::sleep(std::time::Duration::from_millis(plan.interval_ms)).await;
    }
}

pub(crate) const MOMENT_DAILY_QUOTA_QUERY: &str = "SELECT (SELECT COUNT(*) FROM ai_moments WHERE user_id=$1 AND character_id=$2 AND trigger_type <> 'user' AND published_at >= ($3::date::timestamp AT TIME ZONE $4) AND published_at < (($3::date+1)::timestamp AT TIME ZONE $4)) + (SELECT COUNT(*) FROM social_generation_tasks t JOIN async_jobs j ON j.id=t.job_id WHERE t.user_id=$1 AND t.character_id=$2 AND t.kind='moment' AND j.status IN ('queued','running','uncertain'))";

#[cfg(test)]
mod tests {
    use super::MOMENT_DAILY_QUOTA_QUERY;

    #[test]
    fn moment_daily_quota_excludes_user_authored_moments() {
        assert!(MOMENT_DAILY_QUOTA_QUERY.contains("FROM ai_moments"));
        assert!(MOMENT_DAILY_QUOTA_QUERY.contains("trigger_type <> 'user'"));
        assert!(MOMENT_DAILY_QUOTA_QUERY.contains("user_id=$1 AND character_id=$2"));
        assert!(MOMENT_DAILY_QUOTA_QUERY.contains("j.status IN ('queued','running','uncertain')"));
    }
}
