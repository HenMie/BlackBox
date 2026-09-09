use chrono::{NaiveDateTime, Timelike};
use serde::Deserialize;
use serde_json::Value;

#[derive(Debug, Clone, PartialEq, Eq, thiserror::Error)]
#[error("{field}: {reason}")]
pub struct AutoRuleError {
    pub field: &'static str,
    pub reason: &'static str,
}

fn invalid(field: &'static str, reason: &'static str) -> AutoRuleError {
    AutoRuleError { field, reason }
}

/// Local wall-clock time. Parsing never repairs or replaces a submitted value.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct LocalMinute(u16);

impl LocalMinute {
    fn parse(value: &str, field: &'static str) -> Result<Self, AutoRuleError> {
        let bytes = value.as_bytes();
        if bytes.len() != 5
            || bytes[2] != b':'
            || ![bytes[0], bytes[1], bytes[3], bytes[4]]
                .into_iter()
                .all(|byte| byte.is_ascii_digit())
        {
            return Err(invalid(field, "must use HH:MM"));
        }
        let hour = (bytes[0] - b'0') * 10 + bytes[1] - b'0';
        let minute = (bytes[3] - b'0') * 10 + bytes[4] - b'0';
        if hour > 23 || minute > 59 {
            return Err(invalid(field, "must be a valid local time"));
        }
        Ok(Self(u16::from(hour) * 60 + u16::from(minute)))
    }

    pub fn value(self) -> u16 {
        self.0
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct DiaryRuleInput {
    time: String,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct DiaryAutoRule {
    pub time: LocalMinute,
}

impl DiaryAutoRule {
    pub fn parse(raw: &Value) -> Result<Self, AutoRuleError> {
        let input: DiaryRuleInput = serde_json::from_value(raw.clone())
            .map_err(|_| invalid("diary_auto_rule", "requires only a string time field"))?;
        Ok(Self {
            time: LocalMinute::parse(&input.time, "diary_auto_rule.time")?,
        })
    }
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "snake_case")]
enum Mode {
    FixedTime,
    Probability,
    RandomWindow,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct FixedTimeInput {
    time: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ProbabilityInput {
    interval_minutes: u16,
    probability: f64,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RandomWindowInput {
    start_time: String,
    end_time: String,
    posts_per_day: i64,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct MomentRuleInput {
    mode: Mode,
    daily_max_posts: i64,
    fixed_time: Option<FixedTimeInput>,
    probability: Option<ProbabilityInput>,
    random_window: Option<RandomWindowInput>,
}

#[derive(Debug, Clone, PartialEq)]
pub enum MomentSchedule {
    FixedTime(LocalMinute),
    Probability {
        interval_minutes: u16,
        probability: f64,
    },
    RandomWindow {
        start: LocalMinute,
        end: LocalMinute,
        expected_posts: i64,
    },
}

#[derive(Debug, Clone, PartialEq)]
pub struct MomentAutoRule {
    pub daily_max_posts: i64,
    pub schedule: MomentSchedule,
}

impl MomentAutoRule {
    pub fn parse(raw: &Value) -> Result<Self, AutoRuleError> {
        let input: MomentRuleInput = serde_json::from_value(raw.clone())
            .map_err(|_| invalid("moment_auto_rule", "invalid mode, fields, or field types"))?;
        if input.daily_max_posts <= 0 {
            return Err(invalid(
                "moment_auto_rule.daily_max_posts",
                "must be positive",
            ));
        }
        // Validate supplied inactive settings too, so changing mode cannot expose
        // a malformed value that was previously accepted by the write endpoint.
        let fixed = input
            .fixed_time
            .map(|setting| {
                LocalMinute::parse(&setting.time, "moment_auto_rule.fixed_time.time")
                    .map(MomentSchedule::FixedTime)
            })
            .transpose()?;
        let probability = input
            .probability
            .map(|setting| {
                if !(1..=1440).contains(&setting.interval_minutes) {
                    return Err(invalid(
                        "moment_auto_rule.probability.interval_minutes",
                        "must be between 1 and 1440",
                    ));
                }
                if !setting.probability.is_finite() || !(0.0..=1.0).contains(&setting.probability) {
                    return Err(invalid(
                        "moment_auto_rule.probability.probability",
                        "must be between 0 and 1",
                    ));
                }
                Ok(MomentSchedule::Probability {
                    interval_minutes: setting.interval_minutes,
                    probability: setting.probability,
                })
            })
            .transpose()?;
        let window = input
            .random_window
            .map(|setting| {
                let start = LocalMinute::parse(
                    &setting.start_time,
                    "moment_auto_rule.random_window.start_time",
                )?;
                let end = LocalMinute::parse(
                    &setting.end_time,
                    "moment_auto_rule.random_window.end_time",
                )?;
                if start.value() >= end.value() {
                    return Err(invalid(
                        "moment_auto_rule.random_window.end_time",
                        "must be after start_time on the same local day",
                    ));
                }
                if setting.posts_per_day <= 0 || setting.posts_per_day > input.daily_max_posts {
                    return Err(invalid(
                        "moment_auto_rule.random_window.posts_per_day",
                        "must be positive and not exceed daily_max_posts",
                    ));
                }
                Ok(MomentSchedule::RandomWindow {
                    start,
                    end,
                    expected_posts: setting.posts_per_day,
                })
            })
            .transpose()?;
        let (schedule, field) = match input.mode {
            Mode::FixedTime => (fixed, "moment_auto_rule.fixed_time"),
            Mode::Probability => (probability, "moment_auto_rule.probability"),
            Mode::RandomWindow => (window, "moment_auto_rule.random_window"),
        };
        Ok(Self {
            daily_max_posts: input.daily_max_posts,
            schedule: schedule
                .ok_or_else(|| invalid(field, "is required for the selected mode"))?,
        })
    }

    pub fn should_publish(&self, local_minute: u16, reserved_or_published: i64, roll: f64) -> bool {
        if reserved_or_published >= self.daily_max_posts {
            return false;
        }
        match self.schedule {
            MomentSchedule::FixedTime(time) => time.value() == local_minute,
            MomentSchedule::Probability {
                interval_minutes,
                probability,
            } => local_minute.is_multiple_of(interval_minutes) && roll < probability,
            MomentSchedule::RandomWindow {
                start,
                end,
                expected_posts,
            } => {
                (start.value()..end.value()).contains(&local_minute)
                    && roll < expected_posts as f64 / f64::from(end.value() - start.value())
            }
        }
    }
}

/// Scheduler SQL currently returns local time with a literal Z suffix. It is
/// deliberately parsed as a naive local timestamp, never converted from UTC.
pub fn scheduled_local_minute(value: &str) -> Result<u16, AutoRuleError> {
    let local = NaiveDateTime::parse_from_str(value, "%Y-%m-%dT%H:%MZ")
        .map_err(|_| invalid("local_minute", "invalid scheduler local timestamp"))?;
    Ok((local.hour() * 60 + local.minute()) as u16)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn defaults_and_each_mode_are_valid_without_inactive_settings() {
        let defaults =
            crate::character_write_defaults::build_character_create_write_defaults_payload(
                &serde_json::Map::new(),
            );
        assert_eq!(
            DiaryAutoRule::parse(&defaults["diary_auto_rule"])
                .unwrap()
                .time
                .value(),
            23 * 60
        );
        assert!(MomentAutoRule::parse(&defaults["moment_auto_rule"]).is_ok());
        for value in [
            json!({"mode":"fixed_time","daily_max_posts":1,"fixed_time":{"time":"20:00"}}),
            json!({"mode":"probability","daily_max_posts":3,"probability":{"interval_minutes":30,"probability":0.5}}),
            json!({"mode":"random_window","daily_max_posts":6,"random_window":{"start_time":"09:00","end_time":"21:00","posts_per_day":6}}),
        ] {
            let original = value.clone();
            assert!(MomentAutoRule::parse(&value).is_ok());
            assert_eq!(value, original);
        }
    }

    #[test]
    fn malformed_diary_time_is_not_silently_replaced() {
        for raw in [
            json!(null),
            json!({}),
            json!({"time":23}),
            json!({"time":"23:00","typo":true}),
        ] {
            assert!(DiaryAutoRule::parse(&raw).is_err());
        }
        for time in [
            "9:00", "23:60", "24:00", "-1:00", " 9:00", "12:３0", "12:00:00",
        ] {
            assert!(
                DiaryAutoRule::parse(&json!({"time":time})).is_err(),
                "{time}"
            );
        }
        for time in ["00:00", "23:59"] {
            assert!(DiaryAutoRule::parse(&json!({"time":time})).is_ok());
        }
    }

    #[test]
    fn malformed_moment_rules_are_rejected_instead_of_clamped() {
        for raw in [
            json!({}),
            json!({"mode":"fixed_time","daily_max_posts":1}),
            json!({"mode":"typo","daily_max_posts":1}),
            json!({"mode":"fixed_time","daily_max_posts":0,"fixed_time":{"time":"20:00"}}),
            json!({"mode":"fixed_time","daily_max_posts":1,"fixed_time":{"time":"25:00"}}),
            json!({"mode":"probability","daily_max_posts":1,"probability":{"interval_minutes":0,"probability":0.5}}),
            json!({"mode":"probability","daily_max_posts":1,"probability":{"interval_minutes":30,"probability":1.1}}),
            json!({"mode":"probability","daily_max_posts":1,"probability":{"interval_minutes":30,"probability":-0.1}}),
            json!({"mode":"random_window","daily_max_posts":1,"random_window":{"start_time":"22:00","end_time":"09:00","posts_per_day":1}}),
            json!({"mode":"random_window","daily_max_posts":1,"random_window":{"start_time":"09:00","end_time":"22:00","posts_per_day":2}}),
            json!({"mode":"fixed_time","daily_max_posts":1,"fixed_time":{"time":"20:00"},"probability":{"interval_minutes":60,"probability":4.0}}),
        ] {
            assert!(MomentAutoRule::parse(&raw).is_err(), "{raw}");
        }
    }

    #[test]
    fn schedule_decisions_use_local_time_and_existing_quota() {
        let rule = MomentAutoRule::parse(
            &json!({"mode":"fixed_time","daily_max_posts":1,"fixed_time":{"time":"20:00"}}),
        )
        .unwrap();
        let minute = scheduled_local_minute("2026-09-07T20:00Z").unwrap();
        assert!(rule.should_publish(minute, 0, 0.5));
        assert!(!rule.should_publish(minute, 1, 0.5));
        assert!(!rule.should_publish(minute + 1, 0, 0.5));
        assert!(scheduled_local_minute("2026-02-30T20:00Z").is_err());
    }
}
