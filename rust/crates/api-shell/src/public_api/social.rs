use axum::{
    Json,
    extract::{Path, Query, State},
};
use chrono::Utc;
use serde::{Deserialize, Serialize};
use sqlx::Row;
use uuid::Uuid;

use super::{
    cursor,
    error::{ApiError, ErrorBody},
    middleware::AuthUser,
};
use crate::{
    app::AppState,
    social_tasks::{self, SocialGenerationTask, SocialTaskKind, SocialTaskPage},
};

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SocialTasksQuery {
    pub character_id: Option<Uuid>,
    pub kind: Option<SocialTaskKind>,
    pub cursor: Option<String>,
    pub limit: Option<u32>,
}

#[derive(Debug, Deserialize)]
pub struct ScheduleStateQuery {
    pub character_id: Uuid,
}

#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct ScheduleState {
    pub kind: SocialTaskKind,
    pub decision: String,
    pub task_id: Option<Uuid>,
    pub error_code: Option<String>,
    pub error_message: Option<String>,
    pub checked_at: chrono::DateTime<Utc>,
}

#[utoipa::path(get, path="/api/v1/social/schedules",tag="social",
    params(("character_id"=Uuid,Query)),
    responses((status=200,description="Latest automatic scheduling decisions for this character",body=[ScheduleState]),
        (status=401,description="Unauthenticated",body=ErrorBody),
        (status=404,description="Character not found",body=ErrorBody)),security(("bearer_auth"=[])))]
pub async fn get_schedule_state(
    State(state): State<AppState>,
    user: AuthUser,
    Query(query): Query<ScheduleStateQuery>,
) -> Result<Json<Vec<ScheduleState>>, ApiError> {
    let pool = pool(&state)?;
    let owned: bool =
        sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM ai_characters WHERE id=$1 AND user_id=$2)")
            .bind(query.character_id)
            .bind(user.id)
            .fetch_one(pool)
            .await?;
    if !owned {
        return Err(ApiError::not_found("Character not found"));
    }
    let rows=sqlx::query("SELECT kind,decision,job_id,error_code,error_message,checked_at FROM social_schedule_state WHERE user_id=$1 AND character_id=$2 ORDER BY kind")
        .bind(user.id).bind(query.character_id).fetch_all(pool).await?;
    let states = rows
        .into_iter()
        .map(|row| {
            let kind: String = row.get("kind");
            Ok(ScheduleState {
                kind: serde_json::from_value(serde_json::Value::String(kind))
                    .map_err(|_| ApiError::internal("Invalid stored schedule kind"))?,
                decision: row.get("decision"),
                task_id: row.get("job_id"),
                error_code: row.get("error_code"),
                error_message: row.get("error_message"),
                checked_at: row.get("checked_at"),
            })
        })
        .collect::<Result<Vec<_>, ApiError>>()?;
    Ok(Json(states))
}

fn pool(state: &AppState) -> Result<&sqlx::PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

#[utoipa::path(get,path="/api/v1/social/tasks/{task_id}/notification",tag="social",
    params(("task_id"=Uuid,Path)),
    responses((status=200,description="Notification delivery state; sent means Bark accepted, not device receipt",body=crate::social_notifications::NotificationDelivery),
        (status=404,description="No notification for this task",body=ErrorBody)),security(("bearer_auth"=[])))]
pub async fn get_notification(
    State(state): State<AppState>,
    user: AuthUser,
    Path(id): Path<Uuid>,
) -> Result<Json<crate::social_notifications::NotificationDelivery>, ApiError> {
    Ok(Json(
        crate::social_notifications::get(pool(&state)?, user.id, id).await?,
    ))
}

#[utoipa::path(post,path="/api/v1/social/tasks/{task_id}/notification/retry",tag="social",
    params(("task_id"=Uuid,Path)),
    responses((status=200,description="Explicitly retry a confirmed rejected notification",body=crate::social_notifications::NotificationDelivery),
        (status=404,description="Notification not found",body=ErrorBody),
        (status=409,description="Notification not retryable",body=ErrorBody)),security(("bearer_auth"=[])))]
pub async fn retry_notification(
    State(state): State<AppState>,
    user: AuthUser,
    Path(id): Path<Uuid>,
) -> Result<Json<crate::social_notifications::NotificationDelivery>, ApiError> {
    Ok(Json(
        crate::social_notifications::retry(pool(&state)?, user.id, id).await?,
    ))
}

#[utoipa::path(get, path = "/api/v1/social/tasks", tag = "social",
    params(("character_id" = Option<Uuid>, Query), ("kind" = Option<SocialTaskKind>, Query),
        ("cursor" = Option<String>, Query), ("limit" = Option<u32>, Query)),
    responses((status=200, description="Account-owned task history, newest first", body=SocialTaskPage),
        (status=400, description="Invalid cursor or page size", body=ErrorBody),
        (status=401, description="Unauthenticated", body=ErrorBody),
        (status=404, description="Character not found", body=ErrorBody)),
    security(("bearer_auth"=[])))]
pub async fn list_social_tasks(
    State(state): State<AppState>,
    user: AuthUser,
    Query(query): Query<SocialTasksQuery>,
) -> Result<Json<SocialTaskPage>, ApiError> {
    let limit = cursor::page_size(query.limit)?;
    let after = cursor::decode(query.cursor.as_deref())?;
    social_tasks::list_tasks(
        pool(&state)?,
        user.id,
        query.character_id,
        query.kind,
        after,
        limit,
    )
    .await
    .map(Json)
}

#[utoipa::path(get, path = "/api/v1/social/tasks/{task_id}", tag = "social",
    params(("task_id"=Uuid,Path)),
    responses((status=200,description="Current task status and result reference",body=SocialGenerationTask),
        (status=401,description="Unauthenticated",body=ErrorBody),
        (status=404,description="Task not found",body=ErrorBody)),security(("bearer_auth"=[])))]
pub async fn get_social_task(
    Path(id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<SocialGenerationTask>, ApiError> {
    social_tasks::get_task(pool(&state)?, user.id, id)
        .await
        .map(Json)
}

#[utoipa::path(post, path = "/api/v1/social/tasks/{task_id}/retry", tag = "social",
    params(("task_id"=Uuid,Path)),
    responses((status=200,description="Task queued, or current in-flight task returned",body=SocialGenerationTask),
        (status=401,description="Unauthenticated",body=ErrorBody),
        (status=404,description="Task not found",body=ErrorBody),
        (status=409,description="Task is not retryable",body=ErrorBody)),security(("bearer_auth"=[])))]
pub async fn retry_social_task(
    Path(id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<SocialGenerationTask>, ApiError> {
    let task = social_tasks::retry_task(pool(&state)?, user.id, id, Utc::now()).await?;
    crate::social_worker::notify_task_best_effort(&state, &task).await;
    Ok(Json(task))
}
