use axum::{
    Json,
    extract::{Path, Query, State},
    http::StatusCode,
};
use chrono::{DateTime, Utc};
use reqwest::Method as ReqwestMethod;
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value, json};
use sqlx::Row;
use uuid::Uuid;

use super::{
    error::{ApiError, ErrorBody},
    middleware::AuthUser,
};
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

#[derive(Debug, Deserialize, utoipa::ToSchema)]
pub struct QueryMemoryRequest {
    /// 查询模式:`"recall"`(原话检索)或 `"reflect"`(综合回忆)。
    pub mode: String,
    /// 自然语言问题或检索词;trim 后非空。
    pub query: String,
    /// 可选:限定某个用户身份 id(必须是当前用户的 profile)。
    #[serde(default)]
    pub profile_id: Option<Uuid>,
    /// 可选:上游最大返回 token 上限(服务端钳制在 1..=16384)。
    #[serde(default)]
    pub max_tokens: Option<u32>,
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

// MARK: - OpenAPI 契约类型(iOS 客户端消费)

/// 记忆库概览的计数组(Hindsight 代理;记忆是独立服务,可单独故障)。
#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct MemoryOverviewCounts {
    pub memories: u64,
    pub documents: u64,
    pub mental_models: u64,
    pub operations: u64,
}

/// `GET /memory/{character_id}/overview` 响应。
/// `memory_enabled = false` 时 `status = "disabled"` 且计数全 0(不触达上游)。
#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct MemoryOverviewResponse {
    /// `healthy` / `disabled` / 上游健康状态透传。
    pub status: String,
    pub memory_enabled: bool,
    pub counts: MemoryOverviewCounts,
}

/// 单条记忆(Hindsight `memories/list` 透传项的常用子集)。
/// 上游是第三方服务,字段全部按可选建模,客户端对缺失/多余字段保持宽容;
/// 时间字段保持字符串形态(RFC3339,可能带小数秒),由客户端宽容解析。
#[derive(Debug, Serialize, Deserialize, utoipa::ToSchema)]
pub struct MemoryListItem {
    #[serde(default)]
    pub id: Option<String>,
    #[serde(default)]
    pub text: Option<String>,
    #[serde(default)]
    pub context: Option<String>,
    /// `world` / `experience` / `observation`。
    #[serde(default)]
    pub fact_type: Option<String>,
    /// `valid` / `invalidated`("删除"= PATCH 置 `invalidated`,见 `update_memory`)。
    #[serde(default)]
    pub state: Option<String>,
    #[serde(default)]
    pub tags: Vec<String>,
    #[serde(default)]
    pub created_at: Option<String>,
    #[serde(default)]
    pub updated_at: Option<String>,
    #[serde(default)]
    pub mentioned_at: Option<String>,
    #[serde(default)]
    pub occurred_start: Option<String>,
    #[serde(default)]
    pub occurred_end: Option<String>,
}

/// `GET /memory/{character_id}/memories` 响应信封(与上游一致)。
#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct MemoryListResponse {
    pub items: Vec<MemoryListItem>,
    pub total: u64,
    #[serde(default)]
    pub limit: Option<u32>,
    #[serde(default)]
    pub offset: Option<u32>,
}

/// `PATCH /memory/{character_id}/memories/{resource_id}` 请求体(Hindsight curate 子集)。
/// 记忆是 append-only 设计,没有硬删除:"删除" = `state: "invalidated"`
/// (从召回/图谱中移除但保留审计轨迹);`text` 用于纠正内容。
/// 注意:observation 类记忆是派生物,PATCH 会被上游以 400 拒绝。
#[derive(Debug, Serialize, Deserialize, utoipa::ToSchema)]
pub struct MemoryUpdateRequest {
    /// `valid`(恢复)/ `invalidated`(作废,即用户视角的删除)。
    #[serde(default)]
    pub state: Option<String>,
    #[serde(default)]
    pub text: Option<String>,
}

/// 手动记忆内容上限(字符数)。
const MANUAL_MEMORY_MAX_CONTENT_CHARS: usize = 4000;
const MENTAL_MODEL_MAX_NAME_CHARS: usize = 120;
const MENTAL_MODEL_MAX_QUERY_CHARS: usize = 2000;
const MAX_HINDSIGHT_RESOURCE_ID_LEN: usize = 256;
const MAX_QUERY_TOKENS: u32 = 16_384;

/// `POST /memory/{character_id}/query` 返回的单条召回记忆(宽容建模)。
#[derive(Debug, Serialize, Deserialize, utoipa::ToSchema)]
pub struct MemoryQueryResultItem {
    #[serde(default)]
    pub id: Option<String>,
    #[serde(default)]
    pub text: Option<String>,
    #[serde(default)]
    pub context: Option<String>,
    #[serde(default)]
    pub fact_type: Option<String>,
    #[serde(default, rename = "type")]
    pub item_type: Option<String>,
    #[serde(default)]
    pub tags: Vec<String>,
    #[serde(default)]
    pub mentioned_at: Option<String>,
    #[serde(default)]
    pub occurred_start: Option<String>,
    #[serde(default)]
    pub occurred_end: Option<String>,
}

/// `POST /memory/{character_id}/query` 响应(兼容 `reflect` 与 `recall` 两种形态)。
#[derive(Debug, Serialize, Deserialize, utoipa::ToSchema)]
pub struct MemoryQueryResponse {
    /// `reflect` 模式返回的综合回忆正文。
    #[serde(default)]
    pub text: Option<String>,
    /// `recall` 模式返回的支撑记忆列表。
    #[serde(default)]
    pub results: Vec<MemoryQueryResultItem>,
    /// `reflect` 模式可选附带的来源依据(宽容 JSON)。
    #[serde(default)]
    pub based_on: Option<Value>,
}

/// 单条关系画像 / Mental Model(Hindsight 透传,宽容建模)。
#[derive(Debug, Serialize, Deserialize, utoipa::ToSchema)]
pub struct MentalModelItem {
    #[serde(default)]
    pub id: Option<String>,
    #[serde(default)]
    pub name: Option<String>,
    #[serde(default)]
    pub source_query: Option<String>,
    #[serde(default)]
    pub content: Option<String>,
    #[serde(default)]
    pub tags: Vec<String>,
    #[serde(default)]
    pub max_tokens: Option<u32>,
    #[serde(default)]
    pub last_refreshed_at: Option<String>,
    #[serde(default)]
    pub created_at: Option<String>,
    #[serde(default)]
    pub updated_at: Option<String>,
}

/// `GET /memory/{character_id}/mental-models` 响应信封。
#[derive(Debug, Serialize, Deserialize, utoipa::ToSchema)]
pub struct MentalModelListResponse {
    #[serde(default)]
    pub items: Vec<MentalModelItem>,
}

/// `POST /memory/{character_id}/mental-models` 请求体。
#[derive(Debug, Serialize, Deserialize, utoipa::ToSchema)]
pub struct MentalModelCreateRequest {
    /// 可选自定义 id;如提供必须满足资源 id 安全校验。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    /// 印象主题名称;trim 后非空,上限 120 字符。
    pub name: String,
    /// 生成此印象时使用的检索/综合问题;trim 后非空,上限 2000 字符。
    pub source_query: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub tags: Option<Vec<String>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub max_tokens: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub trigger: Option<Value>,
}

/// `PATCH /memory/{character_id}/mental-models/{resource_id}` 请求体。
#[derive(Debug, Default, Serialize, Deserialize, utoipa::ToSchema)]
pub struct MentalModelUpdateRequest {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub name: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub source_query: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub tags: Option<Vec<String>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub max_tokens: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub trigger: Option<Value>,
}

/// `POST /memory/{character_id}/mental-models/{resource_id}/refresh` 响应(宽容建模)。
#[derive(Debug, Serialize, Deserialize, utoipa::ToSchema)]
pub struct MentalModelRefreshResponse {
    #[serde(default)]
    pub operation_id: Option<String>,
    #[serde(default)]
    pub status: Option<String>,
    #[serde(default)]
    pub id: Option<String>,
}

/// 单条异步记忆操作状态(Hindsight operations 透传,宽容建模)。
#[derive(Debug, Serialize, Deserialize, utoipa::ToSchema)]
pub struct MemoryOperationItem {
    #[serde(default)]
    pub id: Option<String>,
    #[serde(default)]
    pub operation_id: Option<String>,
    #[serde(default)]
    pub operation_type: Option<String>,
    #[serde(default, rename = "type")]
    pub raw_type: Option<String>,
    /// 常见值:`pending` / `processing` / `running` / `completed` / `failed` / `cancelled`。
    #[serde(default)]
    pub status: Option<String>,
    #[serde(default)]
    pub error: Option<String>,
    #[serde(default)]
    pub error_message: Option<String>,
    #[serde(default)]
    pub created_at: Option<String>,
    #[serde(default)]
    pub updated_at: Option<String>,
    #[serde(default)]
    pub completed_at: Option<String>,
    #[serde(default)]
    pub retry_count: Option<u64>,
}

/// `GET /memory/{character_id}/operations` 响应信封。
#[derive(Debug, Serialize, Deserialize, utoipa::ToSchema)]
pub struct MemoryOperationListResponse {
    #[serde(default)]
    pub items: Vec<MemoryOperationItem>,
    #[serde(default)]
    pub total: Option<u64>,
    #[serde(default)]
    pub limit: Option<u32>,
    #[serde(default)]
    pub offset: Option<u32>,
}

/// `POST /memory/{character_id}/memories` 请求体(「告诉 TA 要记住的事」)。
/// 手动写入的记忆不绑定任何会话:不带 `document_id` / `conversation_id`,
/// 删除会话窗口不会清理它;归因靠 `profile:{uuid}` tag 与 metadata。
#[derive(Debug, Deserialize, utoipa::ToSchema)]
pub struct ManualMemoryRequest {
    /// 要记住的内容;trim 后非空,上限 4000 字符。
    pub content: String,
    /// 来源用户身份 id,必须是当前用户的 profile。
    pub user_profile_id: Uuid,
}

/// `POST /memory/{character_id}/memories` 响应(202)。
/// retain 是异步的;`operation_id` 可经 `GET .../operations/{resource_id}` 轮询进度。
#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct ManualMemoryResponse {
    pub operation_id: String,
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
        code: None,
    }
}

fn validate_hindsight_resource_id(resource_id: &str) -> Result<&str, ApiError> {
    if resource_id.is_empty()
        || resource_id.len() > MAX_HINDSIGHT_RESOURCE_ID_LEN
        || matches!(resource_id, "." | "..")
        || resource_id
            .chars()
            .any(|ch| ch == '/' || ch == '\\' || ch.is_control())
    {
        return Err(ApiError::unprocessable("Invalid resource_id"));
    }
    Ok(resource_id)
}

fn sanitize_hindsight_response(value: &mut Value) {
    match value {
        Value::Object(object) => {
            object.remove("bank_id");
            for key in ["items", "results"] {
                if object.get(key).is_some_and(Value::is_null) {
                    object.insert(key.to_string(), Value::Array(Vec::new()));
                }
            }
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

/// 校验 profile 属于当前用户并取回显示名(归属校验与取名合并为一次查询,
/// 语义与 `verify_profile` 一致:不属于当前用户返回 404)。
async fn owned_profile_name(
    state: &AppState,
    user_id: Uuid,
    profile_id: Uuid,
) -> Result<String, ApiError> {
    sqlx::query_scalar::<_, String>(
        "SELECT username FROM user_profiles WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(profile_id)
    .bind(user_id)
    .fetch_optional(db_pool(state)?)
    .await
    .map_err(|_| ApiError::internal("Failed to validate user profile"))?
    .ok_or_else(|| ApiError::not_found("User profile not found"))
}

fn normalize_manual_memory_content(content: &str) -> Result<String, ApiError> {
    let trimmed = content.trim();
    if trimmed.is_empty() {
        return Err(ApiError::unprocessable("content cannot be empty"));
    }
    if trimmed.chars().count() > MANUAL_MEMORY_MAX_CONTENT_CHARS {
        return Err(ApiError::unprocessable(format!(
            "content cannot exceed {MANUAL_MEMORY_MAX_CONTENT_CHARS} characters"
        )));
    }
    Ok(trimmed.to_string())
}

fn normalize_bounded_field(
    field_name: &str,
    value: &str,
    max_chars: usize,
) -> Result<String, ApiError> {
    let trimmed = value.trim();
    if trimmed.is_empty() {
        return Err(ApiError::unprocessable(format!(
            "{field_name} cannot be empty"
        )));
    }
    if trimmed.chars().count() > max_chars {
        return Err(ApiError::unprocessable(format!(
            "{field_name} cannot exceed {max_chars} characters"
        )));
    }
    Ok(trimmed.to_string())
}

fn resolve_query_endpoint(mode: &str) -> Result<&'static [&'static str], ApiError> {
    match mode {
        "recall" => Ok(&["memories", "recall"]),
        "reflect" => Ok(&["reflect"]),
        _ => Err(ApiError::unprocessable("mode must be recall or reflect")),
    }
}

fn normalize_mental_model_create(
    mut request: MentalModelCreateRequest,
) -> Result<MentalModelCreateRequest, ApiError> {
    if let Some(id) = request.id.as_deref() {
        validate_hindsight_resource_id(id)?;
    }
    request.name = normalize_bounded_field("name", &request.name, MENTAL_MODEL_MAX_NAME_CHARS)?;
    request.source_query = normalize_bounded_field(
        "source_query",
        &request.source_query,
        MENTAL_MODEL_MAX_QUERY_CHARS,
    )?;
    if let Some(max_tokens) = request.max_tokens {
        request.max_tokens = Some(max_tokens.clamp(1, MAX_QUERY_TOKENS));
    }
    Ok(request)
}

fn normalize_mental_model_update(
    mut request: MentalModelUpdateRequest,
) -> Result<MentalModelUpdateRequest, ApiError> {
    if let Some(name) = request.name.as_deref() {
        request.name = Some(normalize_bounded_field(
            "name",
            name,
            MENTAL_MODEL_MAX_NAME_CHARS,
        )?);
    }
    if let Some(source_query) = request.source_query.as_deref() {
        request.source_query = Some(normalize_bounded_field(
            "source_query",
            source_query,
            MENTAL_MODEL_MAX_QUERY_CHARS,
        )?);
    }
    if let Some(max_tokens) = request.max_tokens {
        request.max_tokens = Some(max_tokens.clamp(1, MAX_QUERY_TOKENS));
    }
    Ok(request)
}

/// 手动记忆的 Hindsight retain 请求体,形状对齐聊天回合写入
/// (`retain_hindsight_chat_turn`),但不带 `document_id` / 会话 tag:
/// 手动记忆不绑定任何会话,删除会话窗口不应清掉它。
fn manual_memory_retain_body(
    content: &str,
    profile_id: Uuid,
    profile_name: &str,
    operation_id: Uuid,
    timestamp: DateTime<Utc>,
) -> Value {
    let profile_tag = format!("profile:{profile_id}");
    json!({
        "async": true,
        "operation_id": operation_id,
        "items": [{
            "content": content,
            "timestamp": timestamp.to_rfc3339(),
            "context": format!(
                "User profile {profile_name} explicitly asked the character to remember this"
            ),
            "metadata": {
                "source": "manual",
                "profile_id": profile_id.to_string(),
                "profile_name": profile_name
            },
            "tags": [profile_tag.clone(), "source:manual"],
            "observation_scopes": [[profile_tag]]
        }]
    })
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
    if let Some(q) = query
        .q
        .as_deref()
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        output.push(("q".to_string(), q.to_string()));
    }
    for (name, value) in [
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

fn mental_models_overview_count(response: &Value) -> u64 {
    response
        .get("total")
        .and_then(Value::as_u64)
        .unwrap_or_else(|| {
            response
                .get("items")
                .and_then(Value::as_array)
                .map_or(0, |items| items.len() as u64)
        })
}

async fn fetch_overview_counts(
    state: &AppState,
    bank_id: &str,
) -> Result<MemoryOverviewCounts, ApiError> {
    let one = vec![("limit".to_string(), "1".to_string())];
    let mental_model_page = vec![
        ("limit".to_string(), "1".to_string()),
        ("detail".to_string(), "basic".to_string()),
    ];
    let memories = state
        .hindsight
        .bank_request(
            ReqwestMethod::GET,
            bank_id,
            &["memories", "list"],
            &one,
            None,
        )
        .await
        .map_err(map_hindsight_error)?;
    let documents = state
        .hindsight
        .bank_request(ReqwestMethod::GET, bank_id, &["documents"], &one, None)
        .await
        .map_err(map_hindsight_error)?;
    let mental_models = state
        .hindsight
        .bank_request(
            ReqwestMethod::GET,
            bank_id,
            &["mental-models"],
            &mental_model_page,
            None,
        )
        .await
        .map_err(map_hindsight_error)?;
    let operations = state
        .hindsight
        .bank_request(ReqwestMethod::GET, bank_id, &["operations"], &one, None)
        .await
        .map_err(map_hindsight_error)?;

    Ok(MemoryOverviewCounts {
        memories: memories.get("total").and_then(Value::as_u64).unwrap_or(0),
        documents: documents.get("total").and_then(Value::as_u64).unwrap_or(0),
        mental_models: mental_models_overview_count(&mental_models),
        operations: operations.get("total").and_then(Value::as_u64).unwrap_or(0),
    })
}

#[utoipa::path(
    get,
    path = "/api/v1/memory/{character_id}/overview",
    tag = "memory",
    params(("character_id" = Uuid, Path, description = "Character id")),
    responses(
        (status = 200, description = "Memory bank overview; status \"disabled\" (zero counts) when memory is switched off for this character", body = MemoryOverviewResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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
    let counts = fetch_overview_counts(&state, &bank_id).await?;

    Ok(Json(json!({
        "status": health.get("status").and_then(Value::as_str).unwrap_or("healthy"),
        "memory_enabled": character.memory_enabled,
        "counts": counts
    })))
}

#[utoipa::path(
    post,
    path = "/api/v1/memory/{character_id}/query",
    tag = "memory",
    params(("character_id" = Uuid, Path, description = "Character id")),
    request_body = QueryMemoryRequest,
    responses(
        (status = 200, description = "Semantic memory recall or synthesized reflection", body = MemoryQueryResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character or user profile not found", body = ErrorBody),
        (status = 409, description = "Memory is disabled for this character", body = ErrorBody),
        (status = 422, description = "Blank query or unsupported mode", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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
    let endpoint = resolve_query_endpoint(&request.mode)?;
    if let Some(profile_id) = request.profile_id {
        verify_profile(&state, user.id, profile_id).await?;
    }
    let mut body = Map::new();
    body.insert("query".to_string(), Value::String(query.to_string()));
    if let Some(max_tokens) = request.max_tokens {
        body.insert(
            "max_tokens".to_string(),
            Value::Number(max_tokens.clamp(1, MAX_QUERY_TOKENS).into()),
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
        endpoint,
        vec![],
        Some(Value::Object(body)),
    )
    .await
}

#[utoipa::path(
    get,
    path = "/api/v1/memory/{character_id}/memories",
    tag = "memory",
    params(
        ("character_id" = Uuid, Path, description = "Character id"),
        ("q" = Option<String>, Query, description = "Optional server-side text search query"),
        ("types" = Option<String>, Query, description = "Optional comma-separated fact types (world, experience, observation)"),
        ("tags" = Option<String>, Query, description = "Optional comma-separated tags (e.g. source:manual, profile:<uuid>)"),
        ("tags_match" = Option<String>, Query, description = "Optional tag matching mode forwarded upstream (e.g. any, all_strict)"),
        ("status" = Option<String>, Query, description = "Optional memory status filter forwarded upstream (e.g. valid, invalidated)"),
        ("limit" = Option<u32>, Query, description = "Page size (clamped to 1-100 upstream)"),
        ("offset" = Option<u32>, Query, description = "Page offset"),
    ),
    responses(
        (status = 200, description = "Memory units; invalidated rows may be included (filter client-side via item state)", body = MemoryListResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
        (status = 409, description = "Memory is disabled for this character", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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

#[utoipa::path(
    post,
    path = "/api/v1/memory/{character_id}/memories",
    tag = "memory",
    params(("character_id" = Uuid, Path, description = "Character id")),
    request_body = ManualMemoryRequest,
    responses(
        (status = 202, description = "Manual memory accepted for asynchronous retain; poll GET .../operations/{resource_id} with the returned operation_id for completion", body = ManualMemoryResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character or user profile not found", body = ErrorBody),
        (status = 409, description = "Memory is disabled for this character", body = ErrorBody),
        (status = 422, description = "content is blank or too long", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn create_manual_memory(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(request): Json<ManualMemoryRequest>,
) -> Result<(StatusCode, Json<ManualMemoryResponse>), ApiError> {
    let content = normalize_manual_memory_content(&request.content)?;
    let (bank_id, _) = bank_for_request(&state, user.id, character_id).await?;
    let profile_name = owned_profile_name(&state, user.id, request.user_profile_id).await?;
    let requested_operation_id = Uuid::new_v4();
    let response = state
        .hindsight
        .bank_request(
            ReqwestMethod::POST,
            &bank_id,
            &["memories"],
            &[],
            Some(manual_memory_retain_body(
                &content,
                request.user_profile_id,
                &profile_name,
                requested_operation_id,
                Utc::now(),
            )),
        )
        .await
        .map_err(map_hindsight_error)?;
    let operation_id = response
        .get("operation_id")
        .and_then(Value::as_str)
        .map(str::to_string)
        .ok_or_else(|| ApiError::internal("Hindsight retain response is missing operation_id"))?;
    Ok((
        StatusCode::ACCEPTED,
        Json(ManualMemoryResponse { operation_id }),
    ))
}

pub async fn get_memory(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["memories", resource_id],
        vec![],
        None,
    )
    .await
}

#[utoipa::path(
    patch,
    path = "/api/v1/memory/{character_id}/memories/{resource_id}",
    tag = "memory",
    params(
        ("character_id" = Uuid, Path, description = "Character id"),
        ("resource_id" = String, Path, description = "Memory unit id"),
    ),
    request_body = MemoryUpdateRequest,
    responses(
        (status = 200, description = "Memory curated upstream; body is the raw upstream payload", body = Value),
        (status = 400, description = "Cannot curate this unit (e.g. derived observation)", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
        (status = 409, description = "Memory is disabled for this character", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn update_memory(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<Value>,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::PATCH,
        &["memories", resource_id],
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
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["memories", resource_id, "history"],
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
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::DELETE,
        &["memories", resource_id, "observations"],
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
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["documents", resource_id],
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
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::PATCH,
        &["documents", resource_id],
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
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::DELETE,
        &["documents", resource_id],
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
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["documents", resource_id, "chunks"],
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
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::POST,
        &["documents", resource_id, "reprocess"],
        vec![],
        None,
    )
    .await
}

#[utoipa::path(
    get,
    path = "/api/v1/memory/{character_id}/mental-models",
    tag = "memory",
    params(
        ("character_id" = Uuid, Path, description = "Character id"),
        ("detail" = Option<String>, Query, description = "Optional detail level forwarded upstream"),
        ("limit" = Option<u32>, Query, description = "Page size (clamped to 1-100 upstream)"),
        ("offset" = Option<u32>, Query, description = "Page offset"),
    ),
    responses(
        (status = 200, description = "List of relationship mental models", body = MentalModelListResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
        (status = 409, description = "Memory is disabled for this character", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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

#[utoipa::path(
    post,
    path = "/api/v1/memory/{character_id}/mental-models",
    tag = "memory",
    params(("character_id" = Uuid, Path, description = "Character id")),
    request_body = MentalModelCreateRequest,
    responses(
        (status = 200, description = "Mental model created upstream", body = MentalModelItem),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
        (status = 409, description = "Memory is disabled for this character or id already exists", body = ErrorBody),
        (status = 422, description = "Invalid name, source_query, or resource id", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn create_mental_model(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(request): Json<MentalModelCreateRequest>,
) -> Result<Json<Value>, ApiError> {
    let normalized = normalize_mental_model_create(request)?;
    let body = serde_json::to_value(normalized)
        .map_err(|_| ApiError::internal("Failed to serialize mental model request"))?;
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
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["mental-models", resource_id],
        vec![],
        None,
    )
    .await
}

#[utoipa::path(
    patch,
    path = "/api/v1/memory/{character_id}/mental-models/{resource_id}",
    tag = "memory",
    params(
        ("character_id" = Uuid, Path, description = "Character id"),
        ("resource_id" = String, Path, description = "Mental model id"),
    ),
    request_body = MentalModelUpdateRequest,
    responses(
        (status = 200, description = "Mental model updated upstream", body = MentalModelItem),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character or mental model not found", body = ErrorBody),
        (status = 409, description = "Memory is disabled for this character", body = ErrorBody),
        (status = 422, description = "Invalid resource_id, name, or source_query", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn update_mental_model(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(request): Json<MentalModelUpdateRequest>,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    let normalized = normalize_mental_model_update(request)?;
    let body = serde_json::to_value(normalized)
        .map_err(|_| ApiError::internal("Failed to serialize mental model update"))?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::PATCH,
        &["mental-models", resource_id],
        vec![],
        Some(body),
    )
    .await
}

#[utoipa::path(
    delete,
    path = "/api/v1/memory/{character_id}/mental-models/{resource_id}",
    tag = "memory",
    params(
        ("character_id" = Uuid, Path, description = "Character id"),
        ("resource_id" = String, Path, description = "Mental model id"),
    ),
    responses(
        (status = 200, description = "Mental model deleted upstream", body = Value),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character or mental model not found", body = ErrorBody),
        (status = 409, description = "Memory is disabled for this character", body = ErrorBody),
        (status = 422, description = "Invalid resource_id", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn delete_mental_model(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::DELETE,
        &["mental-models", resource_id],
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
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        state,
        user.id,
        path.character_id,
        ReqwestMethod::POST,
        &["mental-models", resource_id, action],
        vec![],
        None,
    )
    .await
}

#[utoipa::path(
    post,
    path = "/api/v1/memory/{character_id}/mental-models/{resource_id}/refresh",
    tag = "memory",
    params(
        ("character_id" = Uuid, Path, description = "Character id"),
        ("resource_id" = String, Path, description = "Mental model id"),
    ),
    responses(
        (status = 200, description = "Mental model refresh requested upstream", body = MentalModelRefreshResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character or mental model not found", body = ErrorBody),
        (status = 409, description = "Memory is disabled for this character", body = ErrorBody),
        (status = 422, description = "Invalid resource_id", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["mental-models", resource_id, "history"],
        vec![],
        None,
    )
    .await
}

#[utoipa::path(
    get,
    path = "/api/v1/memory/{character_id}/operations",
    tag = "memory",
    params(
        ("character_id" = Uuid, Path, description = "Character id"),
        ("status" = Option<String>, Query, description = "Optional operation status filter"),
        ("type" = Option<String>, Query, description = "Optional operation type filter"),
        ("limit" = Option<u32>, Query, description = "Page size (clamped to 1-100 upstream)"),
        ("offset" = Option<u32>, Query, description = "Page offset"),
    ),
    responses(
        (status = 200, description = "Asynchronous memory operations", body = MemoryOperationListResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
        (status = 409, description = "Memory is disabled for this character", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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

#[utoipa::path(
    get,
    path = "/api/v1/memory/{character_id}/operations/{resource_id}",
    tag = "memory",
    params(
        ("character_id" = Uuid, Path, description = "Character id"),
        ("resource_id" = String, Path, description = "Operation id"),
    ),
    responses(
        (status = 200, description = "Memory operation status", body = MemoryOperationItem),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character or operation not found", body = ErrorBody),
        (status = 409, description = "Memory is disabled for this character", body = ErrorBody),
        (status = 422, description = "Invalid resource_id", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn get_operation(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["operations", resource_id],
        vec![],
        None,
    )
    .await
}

#[utoipa::path(
    post,
    path = "/api/v1/memory/{character_id}/operations/{resource_id}/retry",
    tag = "memory",
    params(
        ("character_id" = Uuid, Path, description = "Character id"),
        ("resource_id" = String, Path, description = "Operation id"),
    ),
    responses(
        (status = 200, description = "Retry requested for memory operation", body = MemoryOperationItem),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character or operation not found", body = ErrorBody),
        (status = 409, description = "Memory is disabled for this character", body = ErrorBody),
        (status = 422, description = "Invalid resource_id", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn retry_operation(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::POST,
        &["operations", resource_id, "retry"],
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
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::DELETE,
        &["operations", resource_id],
        vec![],
        None,
    )
    .await
}

#[cfg(test)]
mod tests {
    use std::sync::{Arc, Mutex};

    use async_trait::async_trait;
    use axum::{
        Json,
        extract::{Path, State},
        http::StatusCode,
    };
    use chrono::Utc;
    use serde_json::{Value, json};
    use uuid::Uuid;

    use super::{
        CharacterPath, ManualMemoryRequest, MentalModelCreateRequest, MentalModelUpdateRequest,
        QueryMemoryRequest, ResourcePath, cancel_operation, clear_memory_observations,
        create_manual_memory, delete_document, delete_mental_model, get_document, get_memory,
        get_mental_model, get_operation, manual_memory_retain_body, memory_history,
        normalize_manual_memory_content, normalize_mental_model_create,
        normalize_mental_model_update, query_memory, refresh_mental_model, resolve_query_endpoint,
        retry_operation, sanitize_hindsight_response, update_memory, update_mental_model,
        validate_hindsight_resource_id,
    };
    use crate::{
        app::AppState,
        hindsight::{HindsightError, HindsightPort},
        public_api::middleware::AuthUser,
    };

    #[test]
    fn upstream_bank_ids_are_never_exposed() {
        let mut value = json!({
            "bank_id": "secret",
            "items": [{"bank_id": "secret", "content": "hello"}]
        });
        sanitize_hindsight_response(&mut value);
        assert_eq!(value, json!({"items": [{"content": "hello"}]}));

        let mut null_envelopes = json!({
            "bank_id": "secret",
            "items": null,
            "results": null
        });
        sanitize_hindsight_response(&mut null_envelopes);
        assert_eq!(null_envelopes, json!({"items": [], "results": []}));
    }

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000004011").expect("uuid should parse"),
            email: "memory@example.com".to_string(),
            username: "memory".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    #[test]
    fn manual_memory_content_must_be_non_blank_and_bounded() {
        let blank = normalize_manual_memory_content("   \n\t ").expect_err("blank rejected");
        assert_eq!(blank.status, StatusCode::UNPROCESSABLE_ENTITY);

        let oversized =
            normalize_manual_memory_content(&"a".repeat(4001)).expect_err("oversized rejected");
        assert_eq!(oversized.status, StatusCode::UNPROCESSABLE_ENTITY);

        let normalized = normalize_manual_memory_content("  她怕打雷  ").expect("valid content");
        assert_eq!(normalized, "她怕打雷");
        assert_eq!(
            normalize_manual_memory_content(&"a".repeat(4000)).expect("boundary accepted"),
            "a".repeat(4000)
        );
    }

    #[test]
    fn manual_memory_retain_body_carries_manual_attribution_without_conversation_binding() {
        let profile_id = Uuid::parse_str("00000000-0000-0000-0000-000000004013").expect("uuid");
        let operation_id = Uuid::parse_str("00000000-0000-0000-0000-000000004014").expect("uuid");
        let timestamp = Utc::now();
        let body =
            manual_memory_retain_body("她怕打雷", profile_id, "小安", operation_id, timestamp);

        assert_eq!(body["async"], true);
        assert_eq!(body["operation_id"], operation_id.to_string());
        let item = &body["items"][0];
        assert_eq!(item["content"], "她怕打雷");
        assert_eq!(item["timestamp"], timestamp.to_rfc3339());
        assert_eq!(
            item["context"],
            "User profile 小安 explicitly asked the character to remember this"
        );
        assert_eq!(
            item["tags"],
            json!([format!("profile:{profile_id}"), "source:manual"])
        );
        assert_eq!(
            item["metadata"],
            json!({
                "source": "manual",
                "profile_id": profile_id.to_string(),
                "profile_name": "小安"
            })
        );
        assert_eq!(
            item["observation_scopes"],
            json!([[format!("profile:{profile_id}")]])
        );
        // Hindsight 0.9.1+ rejects `update_mode="append"` without a `document_id`
        // (`ValueError: update_mode='append' requires a document_id`); manual
        // memories intentionally omit `document_id` so deleting a conversation
        // never deletes them, so they must omit `update_mode` as well.
        assert!(item.get("update_mode").is_none());
        // 手动记忆不绑定任何会话:没有 document_id,也没有 conversation:* tag。
        assert!(item.get("document_id").is_none());
        assert!(
            !item["tags"]
                .as_array()
                .expect("tags array")
                .iter()
                .any(|tag| tag
                    .as_str()
                    .is_some_and(|tag| tag.starts_with("conversation:")))
        );
    }

    #[derive(Debug, Clone, PartialEq, Eq)]
    struct RecordedHindsightRequest {
        method: String,
        bank_id: String,
        path: Vec<String>,
    }

    struct ScriptedHindsight {
        requests: Arc<Mutex<Vec<RecordedHindsightRequest>>>,
    }

    impl ScriptedHindsight {
        fn recording() -> (Self, Arc<Mutex<Vec<RecordedHindsightRequest>>>) {
            let requests = Arc::new(Mutex::new(Vec::new()));
            (
                Self {
                    requests: Arc::clone(&requests),
                },
                requests,
            )
        }
    }

    #[async_trait]
    impl HindsightPort for ScriptedHindsight {
        async fn health_ready(&self) -> Result<Value, HindsightError> {
            Ok(json!({"status": "healthy"}))
        }

        async fn bank_request(
            &self,
            method: reqwest::Method,
            bank_id: &str,
            path: &[&str],
            _query: &[(String, String)],
            _body: Option<Value>,
        ) -> Result<Value, HindsightError> {
            self.requests
                .lock()
                .expect("requests lock")
                .push(RecordedHindsightRequest {
                    method: method.to_string(),
                    bank_id: bank_id.to_string(),
                    path: path.iter().map(ToString::to_string).collect(),
                });
            Ok(json!({"operation_id": Uuid::new_v4().to_string()}))
        }
    }

    fn manual_memory_request(content: &str) -> ManualMemoryRequest {
        ManualMemoryRequest {
            content: content.to_string(),
            user_profile_id: Uuid::parse_str("00000000-0000-0000-0000-000000004013").expect("uuid"),
        }
    }

    #[tokio::test]
    async fn create_manual_memory_rejects_blank_content_before_touching_state() {
        let state = AppState::test_stub();

        let error = create_manual_memory(
            Path(CharacterPath {
                character_id: Uuid::new_v4(),
            }),
            State(state),
            sample_user(),
            Json(manual_memory_request("   ")),
        )
        .await
        .expect_err("blank content must be rejected");

        assert_eq!(error.status, StatusCode::UNPROCESSABLE_ENTITY);
    }

    #[tokio::test]
    async fn create_manual_memory_verifies_ownership_before_any_hindsight_write() {
        let (stub, requests) = ScriptedHindsight::recording();
        let mut state = AppState::test_stub();
        state.hindsight = Arc::new(stub);
        // test_stub 没有 db pool:归属校验(character/profile)必然失败,
        // 关键是任何归属失败都不能产生 Hindsight 写入。
        let error = create_manual_memory(
            Path(CharacterPath {
                character_id: Uuid::new_v4(),
            }),
            State(state),
            sample_user(),
            Json(manual_memory_request("她怕打雷")),
        )
        .await
        .expect_err("ownership check must fail without a readable database");

        assert_eq!(error.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert!(
            requests.lock().expect("requests lock").is_empty(),
            "no Hindsight request may be issued when ownership cannot be verified"
        );
    }

    #[test]
    fn push_list_query_trims_and_omits_blank_search_query() {
        let mut params = Vec::new();
        super::push_list_query(
            &super::ListQuery {
                q: Some("  香菜  ".to_string()),
                limit: Some(50),
                offset: Some(0),
                ..super::ListQuery::default()
            },
            &mut params,
        );
        assert_eq!(
            params,
            vec![
                ("q".to_string(), "香菜".to_string()),
                ("limit".to_string(), "50".to_string()),
                ("offset".to_string(), "0".to_string()),
            ]
        );

        let mut blank_params = Vec::new();
        super::push_list_query(
            &super::ListQuery {
                q: Some("   ".to_string()),
                ..super::ListQuery::default()
            },
            &mut blank_params,
        );
        assert!(blank_params.is_empty());
    }

    #[test]
    fn validate_hindsight_resource_id_rejects_unsafe_segments_and_accepts_normal_ids() {
        let oversized = "a".repeat(257);
        for invalid in [
            "",
            ".",
            "..",
            "a/b",
            "a\\b",
            "mem\0id",
            "mem\nid",
            "mem\rid",
            oversized.as_str(),
        ] {
            let err = validate_hindsight_resource_id(invalid).expect_err(&format!(
                "expected invalid resource_id to fail: {invalid:?}"
            ));
            assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        }

        let max_len = "a".repeat(256);
        for valid in [
            "mem_123",
            "11111111-2222-3333-4444-555555555555",
            "conversation:00000000-0000-0000-0000-000000000001",
            "diary:2026-12-07",
            "v1.2.3",
            max_len.as_str(),
        ] {
            assert_eq!(
                validate_hindsight_resource_id(valid).expect("valid resource_id should pass"),
                valid
            );
        }
    }

    #[tokio::test]
    async fn resource_path_handlers_reject_invalid_resource_id_before_hindsight() {
        let (stub, requests) = ScriptedHindsight::recording();
        let mut state = AppState::test_stub();
        state.hindsight = Arc::new(stub);
        let character_id = Uuid::new_v4();
        let bad_path = || {
            Path(ResourcePath {
                character_id,
                resource_id: "..".to_string(),
            })
        };

        for err in [
            get_memory(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("get_memory should reject .."),
            update_memory(
                bad_path(),
                State(state.clone()),
                sample_user(),
                Json(json!({"state": "invalidated"})),
            )
            .await
            .expect_err("update_memory should reject .."),
            memory_history(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("memory_history should reject .."),
            clear_memory_observations(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("clear_memory_observations should reject .."),
            get_document(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("get_document should reject .."),
            delete_document(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("delete_document should reject .."),
            get_mental_model(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("get_mental_model should reject .."),
            refresh_mental_model(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("refresh_mental_model should reject .."),
            get_operation(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("get_operation should reject .."),
            retry_operation(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("retry_operation should reject .."),
            update_mental_model(
                bad_path(),
                State(state.clone()),
                sample_user(),
                Json(MentalModelUpdateRequest::default()),
            )
            .await
            .expect_err("update_mental_model should reject .."),
            delete_mental_model(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("delete_mental_model should reject .."),
            cancel_operation(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("cancel_operation should reject .."),
        ] {
            assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        }

        assert!(
            requests.lock().expect("requests lock").is_empty(),
            "invalid resource_id must fail before touching Hindsight"
        );
    }

    #[test]
    fn query_memory_endpoint_allows_only_recall_and_reflect() {
        assert_eq!(
            resolve_query_endpoint("recall").expect("recall valid"),
            &["memories", "recall"]
        );
        assert_eq!(
            resolve_query_endpoint("reflect").expect("reflect valid"),
            &["reflect"]
        );
        for invalid in ["", "search", "RECALL", "delete"] {
            let err = resolve_query_endpoint(invalid).expect_err("invalid mode must fail");
            assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        }
    }

    #[tokio::test]
    async fn query_memory_rejects_blank_query_and_invalid_mode_before_hindsight() {
        let (stub, requests) = ScriptedHindsight::recording();
        let mut state = AppState::test_stub();
        state.hindsight = Arc::new(stub);
        let character_id = Uuid::new_v4();

        let blank_err = query_memory(
            Path(CharacterPath { character_id }),
            State(state.clone()),
            sample_user(),
            Json(QueryMemoryRequest {
                mode: "reflect".to_string(),
                query: "   \n ".to_string(),
                profile_id: None,
                max_tokens: None,
            }),
        )
        .await
        .expect_err("blank query rejected");
        assert_eq!(blank_err.status, StatusCode::UNPROCESSABLE_ENTITY);

        let mode_err = query_memory(
            Path(CharacterPath { character_id }),
            State(state),
            sample_user(),
            Json(QueryMemoryRequest {
                mode: "unknown".to_string(),
                query: "她最近在忙什么".to_string(),
                profile_id: None,
                max_tokens: None,
            }),
        )
        .await
        .expect_err("invalid mode rejected");
        assert_eq!(mode_err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert!(requests.lock().expect("requests lock").is_empty());
    }

    #[test]
    fn mental_model_create_and_update_validate_and_clamp_inputs() {
        let blank_name = normalize_mental_model_create(MentalModelCreateRequest {
            id: None,
            name: "   ".to_string(),
            source_query: "我对 TA 来说是怎样的人".to_string(),
            tags: None,
            max_tokens: None,
            trigger: None,
        })
        .expect_err("blank name rejected");
        assert_eq!(blank_name.status, StatusCode::UNPROCESSABLE_ENTITY);

        let blank_query = normalize_mental_model_create(MentalModelCreateRequest {
            id: None,
            name: "关系画像".to_string(),
            source_query: "  ".to_string(),
            tags: None,
            max_tokens: None,
            trigger: None,
        })
        .expect_err("blank source_query rejected");
        assert_eq!(blank_query.status, StatusCode::UNPROCESSABLE_ENTITY);

        let bad_id = normalize_mental_model_create(MentalModelCreateRequest {
            id: Some("../secret".to_string()),
            name: "关系画像".to_string(),
            source_query: "我对 TA 来说是怎样的人".to_string(),
            tags: None,
            max_tokens: None,
            trigger: None,
        })
        .expect_err("unsafe id rejected");
        assert_eq!(bad_id.status, StatusCode::UNPROCESSABLE_ENTITY);

        let oversized_name = normalize_mental_model_create(MentalModelCreateRequest {
            id: None,
            name: "a".repeat(121),
            source_query: "问题".to_string(),
            tags: None,
            max_tokens: None,
            trigger: None,
        })
        .expect_err("oversized name rejected");
        assert_eq!(oversized_name.status, StatusCode::UNPROCESSABLE_ENTITY);

        let created = normalize_mental_model_create(MentalModelCreateRequest {
            id: Some("custom-model-1".to_string()),
            name: "  我对 TA 来说是怎样的人  ".to_string(),
            source_query: "  最近我们关系如何  ".to_string(),
            tags: Some(vec!["custom".to_string()]),
            max_tokens: Some(99_999),
            trigger: None,
        })
        .expect("valid create accepted");
        assert_eq!(created.name, "我对 TA 来说是怎样的人");
        assert_eq!(created.source_query, "最近我们关系如何");
        assert_eq!(created.max_tokens, Some(16_384));

        let updated = normalize_mental_model_update(MentalModelUpdateRequest {
            name: Some("  新标题  ".to_string()),
            source_query: None,
            tags: None,
            max_tokens: Some(0),
            trigger: None,
        })
        .expect("valid update accepted");
        let serialized = serde_json::to_value(updated).expect("update serializes");
        assert_eq!(serialized, json!({ "name": "新标题", "max_tokens": 1 }));
    }

    #[test]
    fn mental_models_overview_count_prefers_total_and_falls_back_to_items_len() {
        assert_eq!(
            super::mental_models_overview_count(&json!({
                "total": 42,
                "items": [{"id": "mm-1"}]
            })),
            42
        );
        assert_eq!(
            super::mental_models_overview_count(&json!({
                "total": null,
                "items": [{"id": "mm-1"}, {"id": "mm-2"}]
            })),
            2
        );
        assert_eq!(
            super::mental_models_overview_count(&json!({
                "total": "not-a-number",
                "items": [{"id": "mm-1"}]
            })),
            1
        );
        assert_eq!(super::mental_models_overview_count(&json!({})), 0);
    }

    #[tokio::test]
    async fn fetch_overview_counts_requests_basic_single_page_and_reads_totals() {
        struct RecordedOverviewCall {
            path: Vec<String>,
            query: Vec<(String, String)>,
        }

        struct OverviewStub {
            calls: Arc<Mutex<Vec<RecordedOverviewCall>>>,
        }

        #[async_trait]
        impl HindsightPort for OverviewStub {
            async fn health_ready(&self) -> Result<Value, HindsightError> {
                Ok(json!({"status": "healthy"}))
            }

            async fn bank_request(
                &self,
                _method: reqwest::Method,
                _bank_id: &str,
                path: &[&str],
                query: &[(String, String)],
                _body: Option<Value>,
            ) -> Result<Value, HindsightError> {
                self.calls
                    .lock()
                    .expect("calls lock")
                    .push(RecordedOverviewCall {
                        path: path.iter().map(ToString::to_string).collect(),
                        query: query.to_vec(),
                    });
                match path {
                    ["memories", "list"] => Ok(json!({"total": 12, "items": [{"id": "m1"}]})),
                    ["documents"] => Ok(json!({"total": 3, "items": [{"id": "d1"}]})),
                    ["mental-models"] => Ok(json!({"total": 7, "items": [{"id": "mm1"}]})),
                    ["operations"] => Ok(json!({"total": 5, "operations": [{"id": "op1"}]})),
                    other => panic!("unexpected path: {other:?}"),
                }
            }
        }

        let calls = Arc::new(Mutex::new(Vec::new()));
        let mut state = AppState::test_stub();
        state.hindsight = Arc::new(OverviewStub {
            calls: Arc::clone(&calls),
        });

        let counts = super::fetch_overview_counts(&state, "bb-test")
            .await
            .expect("overview counts should succeed");
        assert_eq!(counts.memories, 12);
        assert_eq!(counts.documents, 3);
        assert_eq!(counts.mental_models, 7);
        assert_eq!(counts.operations, 5);

        let recorded = calls.lock().expect("calls lock");
        let mm_call = recorded
            .iter()
            .find(|call| call.path == vec!["mental-models".to_string()])
            .expect("mental-models call recorded");
        assert_eq!(
            mm_call.query,
            vec![
                ("limit".to_string(), "1".to_string()),
                ("detail".to_string(), "basic".to_string()),
            ]
        );
    }
}
