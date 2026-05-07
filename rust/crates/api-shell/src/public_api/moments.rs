use axum::{
    Json,
    extract::{Path, Query, State},
};
use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use std::collections::{HashMap, HashSet};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::app::AppState;

const DEFAULT_MOMENTS_LIMIT: i64 = 20;
const MAX_MOMENTS_LIMIT: i64 = 50;

#[derive(Debug, Deserialize)]
pub struct MomentsFeedQuery {
    pub character_id: Option<Uuid>,
    pub cursor: Option<String>,
    pub limit: Option<i64>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct MomentInteractionResponse {
    pub id: Uuid,
    pub moment_id: Uuid,
    pub user_id: Uuid,
    pub interaction_type: String,
    pub content: Option<String>,
    pub actor_type: String,
    pub created_at: DateTime<Utc>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct MomentMediaResponse {
    pub id: Uuid,
    pub media_asset_id: Uuid,
    pub display_order: i32,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct MomentResponse {
    pub id: Uuid,
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub content: String,
    pub trigger_type: String,
    pub published_at: DateTime<Utc>,
    pub created_at: DateTime<Utc>,
    pub media: Vec<MomentMediaResponse>,
    pub interactions: Vec<MomentInteractionResponse>,
    pub like_count: i64,
    pub comment_count: i64,
    pub user_liked: bool,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct MomentFeedResponse {
    pub moments: Vec<MomentResponse>,
    pub next_cursor: Option<String>,
}

#[derive(Debug, Clone)]
struct MomentRow {
    id: Uuid,
    user_id: Uuid,
    character_id: Uuid,
    content: String,
    trigger_type: String,
    published_at: DateTime<Utc>,
    created_at: DateTime<Utc>,
}

#[derive(Debug, Clone)]
struct MomentMediaRow {
    id: Uuid,
    moment_id: Uuid,
    media_asset_id: Uuid,
    display_order: i32,
}

#[derive(Debug, Clone)]
struct MomentInteractionRow {
    id: Uuid,
    moment_id: Uuid,
    user_id: Uuid,
    interaction_type: String,
    content: Option<String>,
    actor_type: String,
    created_at: DateTime<Utc>,
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn validate_moments_limit(limit: i64) -> Result<(), ApiError> {
    if !(1..=MAX_MOMENTS_LIMIT).contains(&limit) {
        return Err(ApiError::unprocessable("limit must be between 1 and 50"));
    }
    Ok(())
}

fn parse_cursor(cursor: Option<&str>) -> Result<Option<DateTime<Utc>>, ApiError> {
    cursor
        .map(|value| {
            DateTime::parse_from_rfc3339(value)
                .map(|timestamp| timestamp.with_timezone(&Utc))
                .map_err(|_| ApiError::bad_request("Invalid cursor format"))
        })
        .transpose()
}

fn moment_row_from_pg(row: sqlx::postgres::PgRow) -> MomentRow {
    MomentRow {
        id: row.get("id"),
        user_id: row.get("user_id"),
        character_id: row.get("character_id"),
        content: row.get("content"),
        trigger_type: row.get("trigger_type"),
        published_at: row.get("published_at"),
        created_at: row.get("created_at"),
    }
}

fn media_row_from_pg(row: sqlx::postgres::PgRow) -> MomentMediaRow {
    MomentMediaRow {
        id: row.get("id"),
        moment_id: row.get("moment_id"),
        media_asset_id: row.get("media_asset_id"),
        display_order: row.get("display_order"),
    }
}

fn interaction_row_from_pg(row: sqlx::postgres::PgRow) -> MomentInteractionRow {
    MomentInteractionRow {
        id: row.get("id"),
        moment_id: row.get("moment_id"),
        user_id: row.get("user_id"),
        interaction_type: row.get("interaction_type"),
        content: row.get("content"),
        actor_type: row.get("actor_type"),
        created_at: row.get("created_at"),
    }
}

fn response_from_interaction(row: MomentInteractionRow) -> MomentInteractionResponse {
    MomentInteractionResponse {
        id: row.id,
        moment_id: row.moment_id,
        user_id: row.user_id,
        interaction_type: row.interaction_type,
        content: row.content,
        actor_type: row.actor_type,
        created_at: row.created_at,
    }
}

fn response_from_media(row: MomentMediaRow) -> MomentMediaResponse {
    MomentMediaResponse {
        id: row.id,
        media_asset_id: row.media_asset_id,
        display_order: row.display_order,
    }
}

fn owned_moment_query() -> &'static str {
    "SELECT id FROM ai_moments WHERE id = $1 AND user_id = $2 LIMIT 1"
}

fn moment_interactions_query() -> &'static str {
    "SELECT id, moment_id, user_id, interaction_type, content, actor_type, created_at \
     FROM ai_moment_interactions WHERE moment_id = $1 ORDER BY created_at"
}

fn enrich_moment_rows(
    moments: Vec<MomentRow>,
    media_rows: Vec<MomentMediaRow>,
    interaction_rows: Vec<MomentInteractionRow>,
    user_id: Uuid,
) -> Vec<MomentResponse> {
    let mut media_map: HashMap<Uuid, Vec<MomentMediaResponse>> = HashMap::new();
    for media in media_rows {
        media_map
            .entry(media.moment_id)
            .or_default()
            .push(response_from_media(media));
    }

    let mut interaction_map: HashMap<Uuid, Vec<MomentInteractionResponse>> = HashMap::new();
    let mut like_counts: HashMap<Uuid, i64> = HashMap::new();
    let mut comment_counts: HashMap<Uuid, i64> = HashMap::new();
    let mut user_likes: HashSet<Uuid> = HashSet::new();

    for interaction in interaction_rows {
        if interaction.interaction_type == "like" {
            *like_counts.entry(interaction.moment_id).or_default() += 1;
            if interaction.user_id == user_id && interaction.actor_type == "user" {
                user_likes.insert(interaction.moment_id);
            }
        } else if interaction.interaction_type == "comment" {
            *comment_counts.entry(interaction.moment_id).or_default() += 1;
        }
        interaction_map
            .entry(interaction.moment_id)
            .or_default()
            .push(response_from_interaction(interaction));
    }

    moments
        .into_iter()
        .map(|moment| MomentResponse {
            id: moment.id,
            user_id: moment.user_id,
            character_id: moment.character_id,
            content: moment.content,
            trigger_type: moment.trigger_type,
            published_at: moment.published_at,
            created_at: moment.created_at,
            media: media_map.remove(&moment.id).unwrap_or_default(),
            interactions: interaction_map.remove(&moment.id).unwrap_or_default(),
            like_count: *like_counts.get(&moment.id).unwrap_or(&0),
            comment_count: *comment_counts.get(&moment.id).unwrap_or(&0),
            user_liked: user_likes.contains(&moment.id),
        })
        .collect()
}

async fn get_owned_moment_exists(
    pool: &PgPool,
    moment_id: Uuid,
    user_id: Uuid,
) -> Result<(), ApiError> {
    let exists = sqlx::query(owned_moment_query())
        .bind(moment_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load moment"))?
        .is_some();
    if !exists {
        return Err(ApiError::not_found("Ai Moment not found"));
    }
    Ok(())
}

async fn load_moment_media(
    pool: &PgPool,
    moment_ids: &[Uuid],
) -> Result<Vec<MomentMediaRow>, ApiError> {
    if moment_ids.is_empty() {
        return Ok(Vec::new());
    }
    let rows = sqlx::query(
        "SELECT id, moment_id, media_asset_id, display_order \
         FROM ai_moment_media WHERE moment_id = ANY($1) ORDER BY display_order",
    )
    .bind(moment_ids)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load moment media"))?;
    Ok(rows.into_iter().map(media_row_from_pg).collect())
}

async fn load_moment_interactions(
    pool: &PgPool,
    moment_ids: &[Uuid],
) -> Result<Vec<MomentInteractionRow>, ApiError> {
    if moment_ids.is_empty() {
        return Ok(Vec::new());
    }
    let rows = sqlx::query(
        "SELECT id, moment_id, user_id, interaction_type, content, actor_type, created_at \
         FROM ai_moment_interactions WHERE moment_id = ANY($1) ORDER BY created_at",
    )
    .bind(moment_ids)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load moment interactions"))?;
    Ok(rows.into_iter().map(interaction_row_from_pg).collect())
}

pub async fn get_moments_feed(
    Query(query): Query<MomentsFeedQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<MomentFeedResponse>, ApiError> {
    let limit = query.limit.unwrap_or(DEFAULT_MOMENTS_LIMIT);
    validate_moments_limit(limit)?;
    let cursor = parse_cursor(query.cursor.as_deref())?;
    let pool = db_pool(&state)?;
    let fetch_limit = limit + 1;

    let rows =
        match (query.character_id, cursor) {
            (Some(character_id), Some(cursor)) => sqlx::query(
                "SELECT id, user_id, character_id, content, trigger_type, published_at, created_at \
             FROM ai_moments \
             WHERE user_id = $1 AND character_id = $2 AND published_at < $3 \
             ORDER BY published_at DESC LIMIT $4",
            )
            .bind(user.id)
            .bind(character_id)
            .bind(cursor)
            .bind(fetch_limit)
            .fetch_all(pool)
            .await,
            (Some(character_id), None) => sqlx::query(
                "SELECT id, user_id, character_id, content, trigger_type, published_at, created_at \
             FROM ai_moments \
             WHERE user_id = $1 AND character_id = $2 \
             ORDER BY published_at DESC LIMIT $3",
            )
            .bind(user.id)
            .bind(character_id)
            .bind(fetch_limit)
            .fetch_all(pool)
            .await,
            (None, Some(cursor)) => sqlx::query(
                "SELECT id, user_id, character_id, content, trigger_type, published_at, created_at \
             FROM ai_moments \
             WHERE user_id = $1 AND published_at < $2 \
             ORDER BY published_at DESC LIMIT $3",
            )
            .bind(user.id)
            .bind(cursor)
            .bind(fetch_limit)
            .fetch_all(pool)
            .await,
            (None, None) => sqlx::query(
                "SELECT id, user_id, character_id, content, trigger_type, published_at, created_at \
             FROM ai_moments \
             WHERE user_id = $1 ORDER BY published_at DESC LIMIT $2",
            )
            .bind(user.id)
            .bind(fetch_limit)
            .fetch_all(pool)
            .await,
        }
        .map_err(|_| ApiError::internal("Failed to load moments feed"))?;

    let mut moments: Vec<MomentRow> = rows.into_iter().map(moment_row_from_pg).collect();
    let has_more = moments.len() as i64 > limit;
    if has_more {
        moments.truncate(limit as usize);
    }
    let moment_ids: Vec<Uuid> = moments.iter().map(|moment| moment.id).collect();
    let media_rows = load_moment_media(pool, &moment_ids).await?;
    let interaction_rows = load_moment_interactions(pool, &moment_ids).await?;
    let next_cursor = if has_more {
        moments
            .last()
            .map(|moment| moment.published_at.to_rfc3339())
    } else {
        None
    };

    Ok(Json(MomentFeedResponse {
        moments: enrich_moment_rows(moments, media_rows, interaction_rows, user.id),
        next_cursor,
    }))
}

pub async fn list_interactions(
    Path(moment_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<MomentInteractionResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    get_owned_moment_exists(pool, moment_id, user.id).await?;
    let rows = sqlx::query(moment_interactions_query())
        .bind(moment_id)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list moment interactions"))?;
    Ok(Json(
        rows.into_iter()
            .map(interaction_row_from_pg)
            .map(response_from_interaction)
            .collect(),
    ))
}

#[cfg(test)]
mod tests {
    use axum::{
        extract::{Path, Query, State},
        http::StatusCode,
    };
    use chrono::{DateTime, Utc};
    use serde_json::json;
    use uuid::Uuid;

    use super::{
        MomentInteractionRow, MomentMediaRow, MomentRow, MomentsFeedQuery, enrich_moment_rows,
        get_moments_feed, list_interactions, moment_interactions_query, owned_moment_query,
        parse_cursor, validate_moments_limit,
    };
    use crate::{app::AppState, public_api::middleware::AuthUser};
    use blackbox_runtime_kernel::RuntimeMode;

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000001011").expect("uuid should parse"),
            email: "moments@example.com".to_string(),
            username: "moments".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    fn ts(value: &str) -> DateTime<Utc> {
        DateTime::parse_from_rfc3339(value)
            .expect("timestamp should parse")
            .with_timezone(&Utc)
    }

    fn sample_moment(id: &str) -> MomentRow {
        MomentRow {
            id: Uuid::parse_str(id).expect("uuid should parse"),
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000001011")
                .expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000001012")
                .expect("uuid should parse"),
            content: "Had a wonderful walk today!".to_string(),
            trigger_type: "random".to_string(),
            published_at: ts("2026-02-09T12:00:00Z"),
            created_at: ts("2026-02-09T12:00:00Z"),
        }
    }

    #[test]
    fn moments_public_handler_prep_enriches_feed_like_python() {
        let moment = sample_moment("00000000-0000-0000-0000-000000001013");
        let moment_id = moment.id;
        let user_id = moment.user_id;
        let media_rows = vec![MomentMediaRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000001014").expect("uuid should parse"),
            moment_id,
            media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000001015")
                .expect("uuid should parse"),
            display_order: 0,
        }];
        let interaction_rows = vec![
            MomentInteractionRow {
                id: Uuid::parse_str("00000000-0000-0000-0000-000000001016")
                    .expect("uuid should parse"),
                moment_id,
                user_id,
                interaction_type: "like".to_string(),
                content: None,
                actor_type: "user".to_string(),
                created_at: ts("2026-02-09T13:00:00Z"),
            },
            MomentInteractionRow {
                id: Uuid::parse_str("00000000-0000-0000-0000-000000001017")
                    .expect("uuid should parse"),
                moment_id,
                user_id,
                interaction_type: "comment".to_string(),
                content: Some("Nice!".to_string()),
                actor_type: "user".to_string(),
                created_at: ts("2026-02-09T14:00:00Z"),
            },
        ];

        let enriched = enrich_moment_rows(vec![moment], media_rows, interaction_rows, user_id);

        assert_eq!(enriched.len(), 1);
        assert_eq!(enriched[0].like_count, 1);
        assert_eq!(enriched[0].comment_count, 1);
        assert!(enriched[0].user_liked);
        assert_eq!(enriched[0].media.len(), 1);
        assert_eq!(enriched[0].interactions.len(), 2);
    }

    #[test]
    fn moments_public_handler_prep_rejects_invalid_cursor_like_python() {
        let err = parse_cursor(Some("not-a-date")).expect_err("bad cursor should fail");
        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "Invalid cursor format");
    }

    #[test]
    fn moments_public_handler_prep_rejects_bad_limit() {
        let err = validate_moments_limit(51).expect_err("bad limit should fail");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "limit must be between 1 and 50");
    }

    #[test]
    fn moments_public_handler_prep_is_read_only_query_shape() {
        let joined = format!("{} {}", owned_moment_query(), moment_interactions_query());

        assert!(joined.contains("FROM ai_moments"));
        assert!(joined.contains("WHERE id = $1 AND user_id = $2"));
        assert!(joined.contains("FROM ai_moment_interactions"));
        assert!(joined.contains("WHERE moment_id = $1"));
        assert!(joined.contains("ORDER BY created_at"));
        assert!(!joined.contains("SELECT *"));
        assert!(!joined.contains("INSERT"));
        assert!(!joined.contains("UPDATE"));
        assert!(!joined.contains("DELETE"));
    }

    #[tokio::test]
    async fn get_moments_feed_invalid_cursor_fails_before_db_pool() {
        let err = get_moments_feed(
            Query(MomentsFeedQuery {
                character_id: None,
                cursor: Some("not-a-date".to_string()),
                limit: Some(20),
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("bad cursor should fail before db pool is required");

        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "Invalid cursor format");
    }

    #[tokio::test]
    async fn get_moments_feed_valid_request_reaches_db_pool_boundary() {
        let err = get_moments_feed(
            Query(MomentsFeedQuery {
                character_id: None,
                cursor: None,
                limit: Some(20),
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn list_interactions_valid_request_reaches_db_pool_boundary() {
        let err = list_interactions(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000001013").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }
}
