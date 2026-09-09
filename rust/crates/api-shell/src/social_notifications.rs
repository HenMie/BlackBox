use async_trait::async_trait;
use chrono::{DateTime, Duration, Utc};
use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Postgres, Row, Transaction};
use uuid::Uuid;

use crate::{
    public_api::error::ApiError,
    social_tasks::{SocialTaskKind, TaskClaim},
};

#[derive(Debug, Clone, Serialize, utoipa::ToSchema)]
pub struct NotificationDelivery {
    pub id: Uuid,
    pub character_id: Uuid,
    pub task_id: Uuid,
    pub result_id: Uuid,
    pub kind: String,
    pub status: String,
    pub attempts: i32,
    pub error_code: Option<String>,
    pub error_message: Option<String>,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

pub enum DeliveryOutcome {
    Accepted,
    Rejected {
        code: &'static str,
        message: &'static str,
    },
    Unknown,
}

#[async_trait]
pub trait BarkDeliveryPort: Send + Sync {
    async fn deliver(&self, url: &str, title: &str, body: &str) -> DeliveryOutcome;
}

pub struct HttpBarkDelivery<'a> {
    pub client: &'a reqwest::Client,
}

#[async_trait]
impl BarkDeliveryPort for HttpBarkDelivery<'_> {
    async fn deliver(&self, url: &str, title: &str, body: &str) -> DeliveryOutcome {
        let Ok((base, key)) = crate::notify::split_bark_url(url) else {
            return DeliveryOutcome::Rejected {
                code: "bark_configuration_invalid",
                message: "Bark address is invalid; update notification settings",
            };
        };
        let result = self
            .client
            .post(format!("{base}/push"))
            .json(&crate::notify::bark_push_payload(&key, title, body))
            .send()
            .await;
        let response = match result {
            Ok(response) => response,
            Err(error) if error.is_connect() => {
                return DeliveryOutcome::Rejected {
                    code: "bark_connection_failed",
                    message: "Bark connection failed before delivery",
                };
            }
            Err(_) => return DeliveryOutcome::Unknown,
        };
        let status = response.status();
        #[derive(Deserialize)]
        struct Reply {
            code: u16,
        }
        let Ok(reply) = response.json::<Reply>().await else {
            return DeliveryOutcome::Unknown;
        };
        if status == reqwest::StatusCode::OK && reply.code == 200 {
            DeliveryOutcome::Accepted
        } else if status.is_client_error() && reply.code == status.as_u16() {
            DeliveryOutcome::Rejected {
                code: "bark_rejected",
                message: "Bark rejected the notification; check notification settings",
            }
        } else {
            // A gateway or APNs failure does not prove the notification was never accepted.
            DeliveryOutcome::Unknown
        }
    }
}

pub async fn enqueue(
    tx: &mut Transaction<'_, Postgres>,
    claim: &TaskClaim,
    result_id: Uuid,
    content: &str,
    scheduled_moment: bool,
    now: DateTime<Utc>,
) -> Result<(), ApiError> {
    if claim.task.kind == SocialTaskKind::Moment && !scheduled_moment {
        return Ok(());
    }
    let row = sqlx::query("SELECT c.name,u.bark_enabled,u.bark_url FROM ai_characters c JOIN users u ON u.id=c.user_id WHERE c.id=$1 AND u.id=$2")
        .bind(claim.task.character_id).bind(claim.user_id).fetch_one(tx.as_mut()).await?;
    let name: String = row.try_get("name")?;
    let title = match claim.task.kind {
        SocialTaskKind::Diary => format!(
            "{name} 写好了 {} 的日记",
            claim
                .task
                .target_date
                .ok_or_else(|| ApiError::internal("Diary notification has no date"))?
        ),
        SocialTaskKind::Moment => format!("{name} 发了一条新动态"),
        SocialTaskKind::MomentReply => format!("{name} 回复了你的评论"),
    };
    let enabled = row.try_get::<bool, _>("bark_enabled")?
        && row
            .try_get::<Option<String>, _>("bark_url")?
            .is_some_and(|url| !url.is_empty());
    let kind = match claim.task.kind {
        SocialTaskKind::Diary => "diary",
        SocialTaskKind::Moment => "moment",
        SocialTaskKind::MomentReply => "moment_reply",
    };
    sqlx::query("INSERT INTO bark_notification_deliveries (id,user_id,character_id,task_id,result_id,kind,title,body,status,created_at,updated_at) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$10) ON CONFLICT (task_id) DO NOTHING")
        .bind(Uuid::new_v4()).bind(claim.user_id).bind(claim.task.character_id).bind(claim.task.id).bind(result_id).bind(kind)
        .bind(title).bind(crate::notify::excerpt(content,60)).bind(if enabled {"pending"} else {"disabled"}).bind(now).execute(tx.as_mut()).await?;
    Ok(())
}

pub async fn run_once(
    pool: &PgPool,
    port: &dyn BarkDeliveryPort,
    now: DateTime<Utc>,
) -> Result<(), ApiError> {
    sqlx::query("UPDATE bark_notification_deliveries SET status=CASE WHEN phase='sending' THEN 'uncertain' ELSE 'pending' END, error_code=CASE WHEN phase='sending' THEN 'bark_delivery_unknown' ELSE NULL END,error_message=CASE WHEN phase='sending' THEN 'Notification may have been delivered; automatic replay is stopped' ELSE NULL END,lease_token=NULL,lease_until=NULL,updated_at=$1 WHERE status='processing' AND lease_until<=$1")
        .bind(now).execute(pool).await?;
    let token = Uuid::new_v4();
    let mut tx = pool.begin().await?;
    let row = sqlx::query("SELECT n.id,n.title,n.body,u.bark_url,u.bark_enabled,u.status AS user_status FROM bark_notification_deliveries n JOIN users u ON u.id=n.user_id WHERE n.status='pending' ORDER BY n.created_at,n.id FOR UPDATE OF n SKIP LOCKED LIMIT 1")
        .fetch_optional(tx.as_mut()).await?;
    let Some(row) = row else {
        tx.commit().await?;
        return Ok(());
    };
    let id: Uuid = row.try_get("id")?;
    let url: Option<String> = row.try_get("bark_url")?;
    if !row.try_get::<bool, _>("bark_enabled")?
        || row.try_get::<String, _>("user_status")? != "active"
        || url.as_ref().is_none_or(|value| value.is_empty())
    {
        sqlx::query(
            "UPDATE bark_notification_deliveries SET status='disabled',updated_at=$2 WHERE id=$1",
        )
        .bind(id)
        .bind(now)
        .execute(tx.as_mut())
        .await?;
        tx.commit().await?;
        return Ok(());
    }
    sqlx::query("UPDATE bark_notification_deliveries SET status='processing',phase='sending',lease_token=$2,lease_until=$3,attempts=attempts+1,updated_at=$4 WHERE id=$1")
        .bind(id).bind(token).bind(now+Duration::seconds(60)).bind(now).execute(tx.as_mut()).await?;
    tx.commit().await?;
    let url = url.ok_or_else(|| ApiError::internal("Notification address missing"))?;
    let title: String = row.try_get("title")?;
    let body: String = row.try_get("body")?;
    let sending = port.deliver(&url, &title, &body);
    tokio::pin!(sending);
    let mut interval = tokio::time::interval(std::time::Duration::from_secs(20));
    let outcome = loop {
        tokio::select! {
            outcome=&mut sending => break outcome,
            _=interval.tick() => {
                let result=sqlx::query("UPDATE bark_notification_deliveries SET lease_until=$3 WHERE id=$1 AND lease_token=$2 AND status='processing'")
                    .bind(id).bind(token).bind(Utc::now()+Duration::seconds(60)).execute(pool).await?;
                if result.rows_affected()!=1 { return Err(ApiError::conflict("Notification lease lost")); }
            }
        }
    };
    let (status, code, message) = match outcome {
        DeliveryOutcome::Accepted => ("sent", None, None),
        DeliveryOutcome::Rejected { code, message } => ("failed", Some(code), Some(message)),
        DeliveryOutcome::Unknown => (
            "uncertain",
            Some("bark_delivery_unknown"),
            Some("Notification may have been delivered; automatic replay is stopped"),
        ),
    };
    let result=sqlx::query("UPDATE bark_notification_deliveries SET status=$3,error_code=$4,error_message=$5,lease_token=NULL,lease_until=NULL,updated_at=$6 WHERE id=$1 AND lease_token=$2 AND status='processing'")
        .bind(id).bind(token).bind(status).bind(code).bind(message).bind(Utc::now()).execute(pool).await?;
    if result.rows_affected() != 1 {
        return Err(ApiError::conflict("Notification lease lost"));
    }
    Ok(())
}

fn from_row(row: sqlx::postgres::PgRow) -> Result<NotificationDelivery, ApiError> {
    Ok(NotificationDelivery {
        id: row.try_get("id")?,
        character_id: row.try_get("character_id")?,
        task_id: row.try_get("task_id")?,
        result_id: row.try_get("result_id")?,
        kind: row.try_get("kind")?,
        status: row.try_get("status")?,
        attempts: row.try_get("attempts")?,
        error_code: row.try_get("error_code")?,
        error_message: row.try_get("error_message")?,
        created_at: row.try_get("created_at")?,
        updated_at: row.try_get("updated_at")?,
    })
}

pub async fn get(
    pool: &PgPool,
    user_id: Uuid,
    task_id: Uuid,
) -> Result<NotificationDelivery, ApiError> {
    let row =
        sqlx::query("SELECT * FROM bark_notification_deliveries WHERE user_id=$1 AND task_id=$2")
            .bind(user_id)
            .bind(task_id)
            .fetch_optional(pool)
            .await?
            .ok_or_else(|| ApiError::not_found("Notification not found"))?;
    from_row(row)
}

pub async fn retry(
    pool: &PgPool,
    user_id: Uuid,
    task_id: Uuid,
) -> Result<NotificationDelivery, ApiError> {
    let result=sqlx::query("UPDATE bark_notification_deliveries SET status='pending',phase='preparing',error_code=NULL,error_message=NULL,updated_at=now() WHERE user_id=$1 AND task_id=$2 AND status='failed'")
        .bind(user_id).bind(task_id).execute(pool).await?;
    let current = get(pool, user_id, task_id).await?;
    if result.rows_affected() == 0 && current.status != "pending" && current.status != "processing"
    {
        return Err(ApiError::conflict("Notification is not retryable"));
    }
    Ok(current)
}
