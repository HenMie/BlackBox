use axum::{
    Json,
    extract::{Path, Query, State},
};
use reqwest::Method as ReqwestMethod;
use serde::Deserialize;
use serde_json::{Map, Value, json};
use sqlx::Row;
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::{
    app::AppState,
    hindsight::{HindsightError, memory_bank_id},
};

#[derive(Debug)]
struct OwnedCharacter {
    name: String,
    memory_enabled: bool,
}

#[derive(Debug, Deserialize)]
pub struct CharacterPath {
    character_id: Uuid,
}

#[derive(Debug, Deserialize)]
pub struct ResourcePath {
    character_id: Uuid,
    resource_id: String,
}

#[derive(Debug, Deserialize)]
pub struct QueryMemoryRequest {
    mode: String,
    query: String,
    #[serde(default)]
    profile_id: Option<Uuid>,
    #[serde(default)]
    max_tokens: Option<u32>,
}

#[derive(Debug, Deserialize, Default)]
pub struct ListQuery {
    q: Option<String>,
    tags: Option<String>,
    tags_match: Option<String>,
    types: Option<String>,
    status: Option<String>,
    #[serde(rename = "type")]
    operation_type: Option<String>,
    detail: Option<String>,
    limit: Option<u32>,
    offset: Option<u32>,
}

fn db_pool(state: &AppState) -> Result<&sqlx::PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool is not configured"))
}

fn map_hindsight_error(error: HindsightError) -> ApiError {
    eprintln!("Hindsight request failed: {error}");
    ApiError {
        status: error.status(),
        detail: error.public_detail(),
    }
}

fn sanitize_hindsight_response(value: &mut Value) {
    match value {
        Value::Object(object) => {
            object.remove("bank_id");
            for value in object.values_mut() {
                sanitize_hindsight_response(value);
            }
        }
        Value::Array(values) => {
            for value in values {
                sanitize_hindsight_response(value);
            }
        }
        _ => {}
    }
}

fn sanitized(mut value: Value) -> Json<Value> {
    sanitize_hindsight_response(&mut value);
    Json(value)
}

async fn owned_character(
    state: &AppState,
    user_id: Uuid,
    character_id: Uuid,
) -> Result<OwnedCharacter, ApiError> {
    let row = sqlx::query(
        "SELECT name, COALESCE(memory_enabled, FALSE) AS memory_enabled \
         FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(character_id)
    .bind(user_id)
    .fetch_optional(db_pool(state)?)
    .await
    .map_err(|_| ApiError::internal("Failed to load memory character"))?
    .ok_or_else(|| ApiError::not_found("Ai Character not found"))?;

    Ok(OwnedCharacter {
        name: row.get("name"),
        memory_enabled: row.get("memory_enabled"),
    })
}

async fn verify_profile(state: &AppState, user_id: Uuid, profile_id: Uuid) -> Result<(), ApiError> {
    let exists = sqlx::query_scalar::<_, bool>(
        "SELECT EXISTS(SELECT 1 FROM user_profiles WHERE id = $1 AND user_id = $2)",
    )
    .bind(profile_id)
    .bind(user_id)
    .fetch_one(db_pool(state)?)
    .await
    .map_err(|_| ApiError::internal("Failed to validate user profile"))?;
    if !exists {
        return Err(ApiError::not_found("User profile not found"));
    }
    Ok(())
}

async fn ensure_bank(
    state: &AppState,
    user_id: Uuid,
    character_id: Uuid,
    character: &OwnedCharacter,
) -> Result<String, ApiError> {
    let bank_id = memory_bank_id(user_id, character_id);
    state
        .hindsight
        .bank_request(
            ReqwestMethod::PUT,
            &bank_id,
            &[],
            &[],
            Some(json!({
                "name": character.name,
                "enable_observations": true,
                "enable_temporal_retrieval": true,
                "enable_graph_retrieval": true,
                "enable_reranking": true
            })),
        )
        .await
        .map_err(map_hindsight_error)?;
    Ok(bank_id)
}

async fn bank_for_request(
    state: &AppState,
    user_id: Uuid,
    character_id: Uuid,
) -> Result<(String, OwnedCharacter), ApiError> {
    let character = owned_character(state, user_id, character_id).await?;
    if !character.memory_enabled {
        return Err(ApiError::conflict("Memory is disabled for this character"));
    }
    let bank_id = ensure_bank(state, user_id, character_id, &character).await?;
    Ok((bank_id, character))
}

fn push_list_query(query: &ListQuery, output: &mut Vec<(String, String)>) {
    for (name, value) in [
        ("q", query.q.as_ref()),
        ("tags_match", query.tags_match.as_ref()),
        ("status", query.status.as_ref()),
        ("type", query.operation_type.as_ref()),
        ("detail", query.detail.as_ref()),
    ] {
        if let Some(value) = value {
            output.push((name.to_string(), value.clone()));
        }
    }
    if let Some(types) = &query.types {
        for value in types
            .split(',')
            .map(str::trim)
            .filter(|value| !value.is_empty())
        {
            output.push(("types".to_string(), value.to_string()));
        }
    }
    if let Some(tags) = &query.tags {
        for value in tags
            .split(',')
            .map(str::trim)
            .filter(|value| !value.is_empty())
        {
            output.push(("tags".to_string(), value.to_string()));
        }
    }
    if let Some(limit) = query.limit {
        output.push(("limit".to_string(), limit.clamp(1, 100).to_string()));
    }
    if let Some(offset) = query.offset {
        output.push(("offset".to_string(), offset.to_string()));
    }
}

async fn proxy(
    state: &AppState,
    user_id: Uuid,
    character_id: Uuid,
    method: ReqwestMethod,
    path: &[&str],
    query: Vec<(String, String)>,
    body: Option<Value>,
) -> Result<Json<Value>, ApiError> {
    let (bank_id, _) = bank_for_request(state, user_id, character_id).await?;
    let response = state
        .hindsight
        .bank_request(method, &bank_id, path, &query, body)
        .await
        .map_err(map_hindsight_error)?;
    Ok(sanitized(response))
}

pub async fn overview(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let character = owned_character(&state, user.id, character_id).await?;
    if !character.memory_enabled {
        return Ok(Json(json!({
            "status": "disabled",
            "memory_enabled": false,
            "counts": {
                "memories": 0,
                "documents": 0,
                "mental_models": 0,
                "operations": 0
            }
        })));
    }
    let bank_id = ensure_bank(&state, user.id, character_id, &character).await?;
    let health = state
        .hindsight
        .health_ready()
        .await
        .map_err(map_hindsight_error)?;
    let one = vec![("limit".to_string(), "1".to_string())];
    let mental_model_page = vec![
        ("limit".to_string(), "1000".to_string()),
        ("detail".to_string(), "metadata".to_string()),
    ];
    let memories = state
        .hindsight
        .bank_request(
            ReqwestMethod::GET,
            &bank_id,
            &["memories", "list"],
            &one,
            None,
        )
        .await
        .map_err(map_hindsight_error)?;
    let documents = state
        .hindsight
        .bank_request(ReqwestMethod::GET, &bank_id, &["documents"], &one, None)
        .await
        .map_err(map_hindsight_error)?;
    let mental_models = state
        .hindsight
        .bank_request(
            ReqwestMethod::GET,
            &bank_id,
            &["mental-models"],
            &mental_model_page,
            None,
        )
        .await
        .map_err(map_hindsight_error)?;
    let operations = state
        .hindsight
        .bank_request(ReqwestMethod::GET, &bank_id, &["operations"], &one, None)
        .await
        .map_err(map_hindsight_error)?;

    Ok(Json(json!({
        "status": health.get("status").and_then(Value::as_str).unwrap_or("healthy"),
        "memory_enabled": character.memory_enabled,
        "counts": {
            "memories": memories.get("total").and_then(Value::as_u64).unwrap_or(0),
            "documents": documents.get("total").and_then(Value::as_u64).unwrap_or(0),
            "mental_models": mental_models.get("items").and_then(Value::as_array).map_or(0, Vec::len),
            "operations": operations.get("total").and_then(Value::as_u64).unwrap_or(0)
        }
    })))
}

pub async fn query_memory(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(request): Json<QueryMemoryRequest>,
) -> Result<Json<Value>, ApiError> {
    let query = request.query.trim();
    if query.is_empty() {
        return Err(ApiError::unprocessable("query cannot be empty"));
    }
    if let Some(profile_id) = request.profile_id {
        verify_profile(&state, user.id, profile_id).await?;
    }
    let endpoint = match request.mode.as_str() {
        "recall" => vec!["memories", "recall"],
        "reflect" => vec!["reflect"],
        _ => return Err(ApiError::unprocessable("mode must be recall or reflect")),
    };
    let mut body = Map::new();
    body.insert("query".to_string(), Value::String(query.to_string()));
    if let Some(max_tokens) = request.max_tokens {
        body.insert(
            "max_tokens".to_string(),
            Value::Number(max_tokens.clamp(1, 16_384).into()),
        );
    }
    if let Some(profile_id) = request.profile_id {
        body.insert("tags".to_string(), json!([format!("profile:{profile_id}")]));
        body.insert(
            "tags_match".to_string(),
            Value::String("all_strict".to_string()),
        );
    }
    proxy(
        &state,
        user.id,
        character_id,
        ReqwestMethod::POST,
        &endpoint,
        vec![],
        Some(Value::Object(body)),
    )
    .await
}

pub async fn list_memories(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    Query(query): Query<ListQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let mut params = Vec::new();
    push_list_query(&query, &mut params);
    proxy(
        &state,
        user.id,
        character_id,
        ReqwestMethod::GET,
        &["memories", "list"],
        params,
        None,
    )
    .await
}

pub async fn get_memory(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["memories", &path.resource_id],
        vec![],
        None,
    )
    .await
}

pub async fn update_memory(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<Value>,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::PATCH,
        &["memories", &path.resource_id],
        vec![],
        Some(body),
    )
    .await
}

pub async fn memory_history(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["memories", &path.resource_id, "history"],
        vec![],
        None,
    )
    .await
}

pub async fn clear_memory_observations(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::DELETE,
        &["memories", &path.resource_id, "observations"],
        vec![],
        None,
    )
    .await
}

pub async fn list_documents(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    Query(query): Query<ListQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let mut params = Vec::new();
    push_list_query(&query, &mut params);
    proxy(
        &state,
        user.id,
        character_id,
        ReqwestMethod::GET,
        &["documents"],
        params,
        None,
    )
    .await
}

pub async fn get_document(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["documents", &path.resource_id],
        vec![],
        None,
    )
    .await
}

pub async fn update_document(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<Value>,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::PATCH,
        &["documents", &path.resource_id],
        vec![],
        Some(body),
    )
    .await
}

pub async fn delete_document(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::DELETE,
        &["documents", &path.resource_id],
        vec![],
        None,
    )
    .await
}

pub async fn document_chunks(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["documents", &path.resource_id, "chunks"],
        vec![],
        None,
    )
    .await
}

pub async fn reprocess_document(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::POST,
        &["documents", &path.resource_id, "reprocess"],
        vec![],
        None,
    )
    .await
}

pub async fn list_mental_models(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    Query(query): Query<ListQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let mut params = Vec::new();
    push_list_query(&query, &mut params);
    proxy(
        &state,
        user.id,
        character_id,
        ReqwestMethod::GET,
        &["mental-models"],
        params,
        None,
    )
    .await
}

pub async fn create_mental_model(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<Value>,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        character_id,
        ReqwestMethod::POST,
        &["mental-models"],
        vec![],
        Some(body),
    )
    .await
}

pub async fn get_mental_model(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["mental-models", &path.resource_id],
        vec![],
        None,
    )
    .await
}

pub async fn update_mental_model(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<Value>,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::PATCH,
        &["mental-models", &path.resource_id],
        vec![],
        Some(body),
    )
    .await
}

pub async fn delete_mental_model(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::DELETE,
        &["mental-models", &path.resource_id],
        vec![],
        None,
    )
    .await
}

async fn mental_model_action(
    state: &AppState,
    user: &AuthUser,
    path: ResourcePath,
    action: &str,
) -> Result<Json<Value>, ApiError> {
    proxy(
        state,
        user.id,
        path.character_id,
        ReqwestMethod::POST,
        &["mental-models", &path.resource_id, action],
        vec![],
        None,
    )
    .await
}

pub async fn refresh_mental_model(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    mental_model_action(&state, &user, path, "refresh").await
}

pub async fn clear_mental_model(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    mental_model_action(&state, &user, path, "clear").await
}

pub async fn mental_model_history(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["mental-models", &path.resource_id, "history"],
        vec![],
        None,
    )
    .await
}

pub async fn list_operations(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    Query(query): Query<ListQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let mut params = Vec::new();
    push_list_query(&query, &mut params);
    proxy(
        &state,
        user.id,
        character_id,
        ReqwestMethod::GET,
        &["operations"],
        params,
        None,
    )
    .await
}

pub async fn get_operation(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["operations", &path.resource_id],
        vec![],
        None,
    )
    .await
}

pub async fn retry_operation(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::POST,
        &["operations", &path.resource_id, "retry"],
        vec![],
        None,
    )
    .await
}

pub async fn cancel_operation(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::DELETE,
        &["operations", &path.resource_id],
        vec![],
        None,
    )
    .await
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::sanitize_hindsight_response;

    #[test]
    fn upstream_bank_ids_are_never_exposed() {
        let mut value = json!({
            "bank_id": "secret",
            "items": [{"bank_id": "secret", "content": "hello"}]
        });
        sanitize_hindsight_response(&mut value);
        assert_eq!(value, json!({"items": [{"content": "hello"}]}));
    }
}
