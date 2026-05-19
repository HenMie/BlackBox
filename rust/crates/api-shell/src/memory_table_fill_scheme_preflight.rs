use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const MEMORY_TABLE_FILL_SCHEME_CREATE_PREFLIGHT_ROUTE: &str =
    "/_internal/memory/table-fill/schemes/create-boundary/preflight";
pub const MEMORY_TABLE_FILL_SCHEME_UPDATE_PREFLIGHT_ROUTE: &str =
    "/_internal/memory/table-fill/schemes/update-boundary/preflight";
pub const MEMORY_TABLE_FILL_SCHEME_BLOCK_CREATE_PREFLIGHT_ROUTE: &str =
    "/_internal/memory/table-fill/schemes/blocks/create-boundary/preflight";
pub const MEMORY_TABLE_FILL_SCHEME_BLOCK_UPDATE_PREFLIGHT_ROUTE: &str =
    "/_internal/memory/table-fill/schemes/blocks/update-boundary/preflight";
pub const MEMORY_TABLE_FILL_SCHEME_BLOCK_DELETE_PREFLIGHT_ROUTE: &str =
    "/_internal/memory/table-fill/schemes/blocks/delete-boundary/preflight";
pub const MEMORY_TABLE_FILL_SCHEME_BLOCK_REORDER_PREFLIGHT_ROUTE: &str =
    "/_internal/memory/table-fill/schemes/blocks/reorder-boundary/preflight";
pub const MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL: &str =
    "SELECT is_default FROM table_fill_schemes WHERE id = $1 AND user_id = $2";
pub const MEMORY_TABLE_FILL_SCHEME_BLOCK_SELECT_SQL: &str = "SELECT s.is_default FROM table_fill_scheme_blocks b JOIN table_fill_schemes s ON s.id = b.scheme_id WHERE b.id = $1 AND s.user_id = $2";
pub const MEMORY_TABLE_FILL_SCHEME_PREFLIGHT_STOP_LINE: &str = "Memory table-fill scheme preflight is non-mutating internal prep only: it validates table-fill scheme create/update field boundaries and the owned non-default update gate before Python scheme CRUD, but it does not insert or update table_fill_schemes, does not insert/update/delete table_fill_scheme_blocks, does not create or patch default schemes, does not add gateway POST/PATCH/DELETE exceptions, does not migrate table_fill/all runtime ownership, does not cut over broad /api, and does not retire Python.";
pub const MEMORY_TABLE_FILL_SCHEME_BLOCK_PREFLIGHT_STOP_LINE: &str = "Memory table-fill scheme block preflight is non-mutating internal prep only: it validates table-fill block create/update/delete/reorder field boundaries and the owned non-default scheme gate before Python block CRUD, but it does not insert/update/delete table_fill_scheme_blocks, does not mutate block order_no, does not create or patch default schemes, does not add gateway block POST/PATCH/DELETE/reorder exceptions, does not migrate table_fill/all runtime ownership, does not cut over broad /api, and does not retire Python.";

const ALLOWED_BLOCK_ROLES: [&str; 3] = ["system", "user", "assistant"];

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillSchemeBlockPreflightRequest {
    pub role: String,
    pub title: String,
    pub content: String,
    pub enabled: bool,
    pub order_no: i32,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillSchemeCreatePreflightRequest {
    pub user_id: Uuid,
    pub name: String,
    pub prompt_text: String,
    pub temperature: f64,
    #[serde(default)]
    pub block_count: usize,
    #[serde(default)]
    pub blocks: Vec<MemoryTableFillSchemeBlockPreflightRequest>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillSchemeUpdatePreflightRequest {
    pub user_id: Uuid,
    pub scheme_id: Uuid,
    #[serde(default)]
    pub update_fields: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillSchemeBlockCreatePreflightRequest {
    pub user_id: Uuid,
    pub scheme_id: Uuid,
    pub role: String,
    pub title: String,
    pub content: String,
    pub enabled: bool,
    pub order_no: i32,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillSchemeBlockUpdatePreflightRequest {
    pub user_id: Uuid,
    pub block_id: Uuid,
    #[serde(default)]
    pub update_fields: Vec<String>,
    #[serde(default)]
    pub role: Option<String>,
    #[serde(default)]
    pub title: Option<String>,
    #[serde(default)]
    pub content: Option<String>,
    #[serde(default)]
    pub enabled: Option<bool>,
    #[serde(default)]
    pub order_no: Option<i32>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableFillSchemeBlockDeletePreflightRequest {
    pub user_id: Uuid,
    pub block_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableFillSchemeBlockReorderPreflightRequest {
    pub user_id: Uuid,
    pub scheme_id: Uuid,
    #[serde(default)]
    pub block_ids: Vec<Uuid>,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct MemoryTableFillSchemeCreatePreflightResponse {
    pub user_id: Uuid,
    pub create_allowed: bool,
    pub non_mutating: bool,
    pub name: String,
    pub prompt_text_len: usize,
    pub temperature: f64,
    pub block_count: usize,
    pub allowed_block_roles: Vec<&'static str>,
    pub create_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct MemoryTableFillSchemeUpdatePreflightResponse {
    pub user_id: Uuid,
    pub scheme_id: Uuid,
    pub owned_scheme_exists: bool,
    pub is_default: bool,
    pub update_allowed: bool,
    pub non_mutating: bool,
    pub update_fields: Vec<String>,
    pub permission_gate_sql: &'static str,
    pub update_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct MemoryTableFillSchemeBlockCreatePreflightResponse {
    pub user_id: Uuid,
    pub scheme_id: Uuid,
    pub owned_scheme_exists: bool,
    pub is_default: bool,
    pub create_allowed: bool,
    pub non_mutating: bool,
    pub role: String,
    pub title_len: usize,
    pub content_len: usize,
    pub enabled: bool,
    pub order_no: i32,
    pub allowed_block_roles: Vec<&'static str>,
    pub permission_gate_sql: &'static str,
    pub create_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct MemoryTableFillSchemeBlockUpdatePreflightResponse {
    pub user_id: Uuid,
    pub block_id: Uuid,
    pub owned_block_exists: bool,
    pub is_default: bool,
    pub update_allowed: bool,
    pub non_mutating: bool,
    pub update_fields: Vec<String>,
    pub permission_gate_sql: &'static str,
    pub update_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MemoryTableFillSchemeBlockDeletePreflightResponse {
    pub user_id: Uuid,
    pub block_id: Uuid,
    pub owned_block_exists: bool,
    pub is_default: bool,
    pub delete_allowed: bool,
    pub non_mutating: bool,
    pub permission_gate_sql: &'static str,
    pub delete_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MemoryTableFillSchemeBlockReorderPreflightResponse {
    pub user_id: Uuid,
    pub scheme_id: Uuid,
    pub owned_scheme_exists: bool,
    pub is_default: bool,
    pub reorder_allowed: bool,
    pub non_mutating: bool,
    pub block_count: usize,
    pub block_ids: Vec<Uuid>,
    pub permission_gate_sql: &'static str,
    pub reorder_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug)]
pub enum MemoryTableFillSchemePreflightError {
    MissingName,
    InvalidName,
    InvalidTemperature,
    InvalidField(String),
    InvalidBlockRole(String),
    InvalidBlockTitle,
    SchemeNotFound,
    BlockNotFound,
    DefaultSchemeImmutable,
    Database(sqlx::Error),
}

impl MemoryTableFillSchemePreflightError {
    pub fn public_message(&self) -> &'static str {
        match self {
            Self::MissingName | Self::InvalidName => "Invalid table-fill scheme name",
            Self::InvalidTemperature => "Invalid table-fill scheme temperature",
            Self::InvalidField(_) => "Invalid table-fill scheme update field",
            Self::InvalidBlockRole(_) => "Invalid table-fill scheme block role",
            Self::InvalidBlockTitle => "Invalid table-fill scheme block title",
            Self::SchemeNotFound => "Scheme not found",
            Self::BlockNotFound => "Block not found",
            Self::DefaultSchemeImmutable => "Cannot modify default scheme",
            Self::Database(_) => "Failed to preflight table-fill scheme",
        }
    }
}

impl std::fmt::Display for MemoryTableFillSchemePreflightError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::MissingName => f.write_str("Missing table-fill scheme name"),
            Self::InvalidName => f.write_str("Invalid table-fill scheme name"),
            Self::InvalidTemperature => f.write_str("Invalid table-fill scheme temperature"),
            Self::InvalidField(field) => {
                write!(f, "Invalid table-fill scheme update field: {field}")
            }
            Self::InvalidBlockRole(role) => {
                write!(f, "Invalid table-fill scheme block role: {role}")
            }
            Self::InvalidBlockTitle => f.write_str("Invalid table-fill scheme block title"),
            Self::SchemeNotFound => f.write_str("Scheme not found"),
            Self::BlockNotFound => f.write_str("Block not found"),
            Self::DefaultSchemeImmutable => f.write_str("Cannot modify default scheme"),
            Self::Database(err) => write!(f, "Failed to preflight table-fill scheme: {err}"),
        }
    }
}

impl std::error::Error for MemoryTableFillSchemePreflightError {}

impl From<sqlx::Error> for MemoryTableFillSchemePreflightError {
    fn from(value: sqlx::Error) -> Self {
        Self::Database(value)
    }
}

fn validate_scheme_name(name: &str) -> Result<(), MemoryTableFillSchemePreflightError> {
    let name = name.trim();
    if name.is_empty() {
        return Err(MemoryTableFillSchemePreflightError::MissingName);
    }
    if name.chars().count() > 100 {
        return Err(MemoryTableFillSchemePreflightError::InvalidName);
    }
    Ok(())
}

fn validate_temperature(temperature: f64) -> Result<(), MemoryTableFillSchemePreflightError> {
    if !temperature.is_finite() || !(0.0..=2.0).contains(&temperature) {
        return Err(MemoryTableFillSchemePreflightError::InvalidTemperature);
    }
    Ok(())
}

fn validate_blocks(
    blocks: &[MemoryTableFillSchemeBlockPreflightRequest],
) -> Result<(), MemoryTableFillSchemePreflightError> {
    for block in blocks {
        validate_block_role(&block.role)?;
        validate_block_title(&block.title)?;
    }
    Ok(())
}

fn validate_block_role(role: &str) -> Result<(), MemoryTableFillSchemePreflightError> {
    if !ALLOWED_BLOCK_ROLES.contains(&role) {
        return Err(MemoryTableFillSchemePreflightError::InvalidBlockRole(
            role.to_string(),
        ));
    }
    Ok(())
}

fn validate_block_title(title: &str) -> Result<(), MemoryTableFillSchemePreflightError> {
    let title = title.trim();
    if title.is_empty() || title.chars().count() > 100 {
        return Err(MemoryTableFillSchemePreflightError::InvalidBlockTitle);
    }
    Ok(())
}

fn validate_create_request(
    request: &MemoryTableFillSchemeCreatePreflightRequest,
) -> Result<(), MemoryTableFillSchemePreflightError> {
    validate_scheme_name(&request.name)?;
    validate_temperature(request.temperature)?;
    validate_blocks(&request.blocks)?;
    Ok(())
}

fn validate_update_fields(fields: &[String]) -> Result<(), MemoryTableFillSchemePreflightError> {
    for field in fields {
        match field.as_str() {
            "name" | "prompt_text" | "temperature" => {}
            _ => {
                return Err(MemoryTableFillSchemePreflightError::InvalidField(
                    field.clone(),
                ));
            }
        }
    }
    Ok(())
}

fn validate_block_update_fields(
    request: &MemoryTableFillSchemeBlockUpdatePreflightRequest,
) -> Result<(), MemoryTableFillSchemePreflightError> {
    for field in &request.update_fields {
        match field.as_str() {
            "role" => {
                if let Some(role) = &request.role {
                    validate_block_role(role)?;
                }
            }
            "title" => {
                if let Some(title) = &request.title {
                    validate_block_title(title)?;
                }
            }
            "content" | "enabled" | "order_no" => {}
            _ => {
                return Err(MemoryTableFillSchemePreflightError::InvalidField(
                    field.clone(),
                ));
            }
        }
    }
    Ok(())
}

pub fn preflight_memory_table_fill_scheme_create(
    request: &MemoryTableFillSchemeCreatePreflightRequest,
) -> Result<MemoryTableFillSchemeCreatePreflightResponse, MemoryTableFillSchemePreflightError> {
    validate_create_request(request)?;
    let block_count = if request.blocks.is_empty() {
        request.block_count
    } else {
        request.blocks.len()
    };
    Ok(MemoryTableFillSchemeCreatePreflightResponse {
        user_id: request.user_id,
        create_allowed: true,
        non_mutating: true,
        name: request.name.clone(),
        prompt_text_len: request.prompt_text.len(),
        temperature: request.temperature,
        block_count,
        allowed_block_roles: ALLOWED_BLOCK_ROLES.to_vec(),
        create_contract: "Python remains owner of TableFillScheme insert, default-block fallback creation, optional block inserts, db.flush/commit/refresh, and response materialization after this preflight.",
        stop_line: MEMORY_TABLE_FILL_SCHEME_PREFLIGHT_STOP_LINE,
    })
}

pub async fn preflight_memory_table_fill_scheme_update(
    pool: &PgPool,
    request: &MemoryTableFillSchemeUpdatePreflightRequest,
) -> Result<MemoryTableFillSchemeUpdatePreflightResponse, MemoryTableFillSchemePreflightError> {
    validate_update_fields(&request.update_fields)?;
    let row = sqlx::query(MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL)
        .bind(request.scheme_id)
        .bind(request.user_id)
        .fetch_optional(pool)
        .await?;
    let Some(row) = row else {
        return Err(MemoryTableFillSchemePreflightError::SchemeNotFound);
    };
    let is_default: bool = row.get("is_default");
    if is_default
        && request
            .update_fields
            .iter()
            .any(|field| field != "temperature")
    {
        return Err(MemoryTableFillSchemePreflightError::DefaultSchemeImmutable);
    }
    Ok(MemoryTableFillSchemeUpdatePreflightResponse {
        user_id: request.user_id,
        scheme_id: request.scheme_id,
        owned_scheme_exists: true,
        is_default,
        update_allowed: true,
        non_mutating: true,
        update_fields: request.update_fields.clone(),
        permission_gate_sql: MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL,
        update_contract: "Python remains owner of default-scheme immutability enforcement, setattr, db.commit, db.refresh, and response materialization after this preflight.",
        stop_line: MEMORY_TABLE_FILL_SCHEME_PREFLIGHT_STOP_LINE,
    })
}

pub async fn preflight_memory_table_fill_scheme_block_create(
    pool: &PgPool,
    request: &MemoryTableFillSchemeBlockCreatePreflightRequest,
) -> Result<MemoryTableFillSchemeBlockCreatePreflightResponse, MemoryTableFillSchemePreflightError>
{
    validate_block_role(&request.role)?;
    validate_block_title(&request.title)?;
    let row = sqlx::query(MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL)
        .bind(request.scheme_id)
        .bind(request.user_id)
        .fetch_optional(pool)
        .await?;
    let Some(row) = row else {
        return Err(MemoryTableFillSchemePreflightError::SchemeNotFound);
    };
    let is_default: bool = row.get("is_default");
    if is_default {
        return Err(MemoryTableFillSchemePreflightError::DefaultSchemeImmutable);
    }
    Ok(MemoryTableFillSchemeBlockCreatePreflightResponse {
        user_id: request.user_id,
        scheme_id: request.scheme_id,
        owned_scheme_exists: true,
        is_default,
        create_allowed: true,
        non_mutating: true,
        role: request.role.clone(),
        title_len: request.title.len(),
        content_len: request.content.len(),
        enabled: request.enabled,
        order_no: request.order_no,
        allowed_block_roles: ALLOWED_BLOCK_ROLES.to_vec(),
        permission_gate_sql: MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL,
        create_contract: "Python remains owner of TableFillSchemeBlock insert, db.add, db.commit, db.refresh, and response materialization after this preflight.",
        stop_line: MEMORY_TABLE_FILL_SCHEME_BLOCK_PREFLIGHT_STOP_LINE,
    })
}

pub async fn preflight_memory_table_fill_scheme_block_update(
    pool: &PgPool,
    request: &MemoryTableFillSchemeBlockUpdatePreflightRequest,
) -> Result<MemoryTableFillSchemeBlockUpdatePreflightResponse, MemoryTableFillSchemePreflightError>
{
    validate_block_update_fields(request)?;
    let row = sqlx::query(MEMORY_TABLE_FILL_SCHEME_BLOCK_SELECT_SQL)
        .bind(request.block_id)
        .bind(request.user_id)
        .fetch_optional(pool)
        .await?;
    let Some(row) = row else {
        return Err(MemoryTableFillSchemePreflightError::BlockNotFound);
    };
    let is_default: bool = row.get("is_default");
    if is_default {
        return Err(MemoryTableFillSchemePreflightError::DefaultSchemeImmutable);
    }
    Ok(MemoryTableFillSchemeBlockUpdatePreflightResponse {
        user_id: request.user_id,
        block_id: request.block_id,
        owned_block_exists: true,
        is_default,
        update_allowed: true,
        non_mutating: true,
        update_fields: request.update_fields.clone(),
        permission_gate_sql: MEMORY_TABLE_FILL_SCHEME_BLOCK_SELECT_SQL,
        update_contract: "Python remains owner of TableFillSchemeBlock setattr, db.commit, db.refresh, and response materialization after this preflight.",
        stop_line: MEMORY_TABLE_FILL_SCHEME_BLOCK_PREFLIGHT_STOP_LINE,
    })
}

pub async fn preflight_memory_table_fill_scheme_block_delete(
    pool: &PgPool,
    request: &MemoryTableFillSchemeBlockDeletePreflightRequest,
) -> Result<MemoryTableFillSchemeBlockDeletePreflightResponse, MemoryTableFillSchemePreflightError>
{
    let row = sqlx::query(MEMORY_TABLE_FILL_SCHEME_BLOCK_SELECT_SQL)
        .bind(request.block_id)
        .bind(request.user_id)
        .fetch_optional(pool)
        .await?;
    let Some(row) = row else {
        return Err(MemoryTableFillSchemePreflightError::BlockNotFound);
    };
    let is_default: bool = row.get("is_default");
    if is_default {
        return Err(MemoryTableFillSchemePreflightError::DefaultSchemeImmutable);
    }
    Ok(MemoryTableFillSchemeBlockDeletePreflightResponse {
        user_id: request.user_id,
        block_id: request.block_id,
        owned_block_exists: true,
        is_default,
        delete_allowed: true,
        non_mutating: true,
        permission_gate_sql: MEMORY_TABLE_FILL_SCHEME_BLOCK_SELECT_SQL,
        delete_contract: "Python remains owner of TableFillSchemeBlock delete, db.delete, db.commit, and no-content response materialization after this preflight.",
        stop_line: MEMORY_TABLE_FILL_SCHEME_BLOCK_PREFLIGHT_STOP_LINE,
    })
}

pub async fn preflight_memory_table_fill_scheme_block_reorder(
    pool: &PgPool,
    request: &MemoryTableFillSchemeBlockReorderPreflightRequest,
) -> Result<MemoryTableFillSchemeBlockReorderPreflightResponse, MemoryTableFillSchemePreflightError>
{
    let row = sqlx::query(MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL)
        .bind(request.scheme_id)
        .bind(request.user_id)
        .fetch_optional(pool)
        .await?;
    let Some(row) = row else {
        return Err(MemoryTableFillSchemePreflightError::SchemeNotFound);
    };
    let is_default: bool = row.get("is_default");
    if is_default {
        return Err(MemoryTableFillSchemePreflightError::DefaultSchemeImmutable);
    }
    Ok(MemoryTableFillSchemeBlockReorderPreflightResponse {
        user_id: request.user_id,
        scheme_id: request.scheme_id,
        owned_scheme_exists: true,
        is_default,
        reorder_allowed: true,
        non_mutating: true,
        block_count: request.block_ids.len(),
        block_ids: request.block_ids.clone(),
        permission_gate_sql: MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL,
        reorder_contract: "Python remains owner of block inventory matching, order_no mutation, db.commit, and reorder response materialization after this preflight.",
        stop_line: MEMORY_TABLE_FILL_SCHEME_BLOCK_PREFLIGHT_STOP_LINE,
    })
}

#[cfg(test)]
mod tests {
    use super::{
        MEMORY_TABLE_FILL_SCHEME_BLOCK_PREFLIGHT_STOP_LINE,
        MEMORY_TABLE_FILL_SCHEME_BLOCK_SELECT_SQL, MEMORY_TABLE_FILL_SCHEME_PREFLIGHT_STOP_LINE,
        MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL, MemoryTableFillSchemeBlockPreflightRequest,
        MemoryTableFillSchemeBlockUpdatePreflightRequest,
        MemoryTableFillSchemeCreatePreflightRequest, MemoryTableFillSchemePreflightError,
        MemoryTableFillSchemeUpdatePreflightRequest, preflight_memory_table_fill_scheme_create,
        validate_block_update_fields, validate_update_fields,
    };
    use uuid::Uuid;

    fn user_id() -> Uuid {
        Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse")
    }

    #[test]
    fn memory_table_fill_scheme_create_preflight_is_non_mutating_boundary_only() {
        let request = MemoryTableFillSchemeCreatePreflightRequest {
            user_id: user_id(),
            name: "Daily memory".to_string(),
            prompt_text: "prompt".to_string(),
            temperature: 0.7,
            block_count: 1,
            blocks: vec![MemoryTableFillSchemeBlockPreflightRequest {
                role: "system".to_string(),
                title: "Main Prompt".to_string(),
                content: "prompt".to_string(),
                enabled: true,
                order_no: 0,
            }],
        };

        let response =
            preflight_memory_table_fill_scheme_create(&request).expect("preflight should pass");

        assert!(response.create_allowed);
        assert!(response.non_mutating);
        assert_eq!(response.name, "Daily memory");
        assert_eq!(response.block_count, 1);
        assert!(
            response
                .create_contract
                .contains("Python remains owner of TableFillScheme insert")
        );
        assert!(
            response
                .stop_line
                .contains("does not insert or update table_fill_schemes")
        );
        assert!(
            MEMORY_TABLE_FILL_SCHEME_PREFLIGHT_STOP_LINE
                .contains("does not add gateway POST/PATCH/DELETE exceptions")
        );
    }

    #[test]
    fn memory_table_fill_scheme_create_preflight_rejects_invalid_block_role() {
        let request = MemoryTableFillSchemeCreatePreflightRequest {
            user_id: user_id(),
            name: "Daily memory".to_string(),
            prompt_text: "prompt".to_string(),
            temperature: 0.7,
            block_count: 1,
            blocks: vec![MemoryTableFillSchemeBlockPreflightRequest {
                role: "developer".to_string(),
                title: "Main Prompt".to_string(),
                content: "prompt".to_string(),
                enabled: true,
                order_no: 0,
            }],
        };

        let err = preflight_memory_table_fill_scheme_create(&request)
            .expect_err("invalid block role should fail");

        assert!(matches!(
            err,
            MemoryTableFillSchemePreflightError::InvalidBlockRole(role) if role == "developer"
        ));
    }

    #[test]
    fn memory_table_fill_scheme_update_preflight_uses_non_mutating_owned_select() {
        assert!(MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL.starts_with("SELECT"));
        assert!(MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL.contains("table_fill_schemes"));
        assert!(MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL.contains("id = $1"));
        assert!(MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL.contains("user_id = $2"));
        assert!(!MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL.contains("UPDATE "));
        assert!(!MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL.contains("DELETE FROM"));

        let request = MemoryTableFillSchemeUpdatePreflightRequest {
            user_id: user_id(),
            scheme_id: Uuid::parse_str("00000000-0000-0000-0000-000000000222")
                .expect("uuid should parse"),
            update_fields: vec!["name".to_string(), "temperature".to_string()],
        };

        validate_update_fields(&request.update_fields).expect("valid update fields");
    }

    #[test]
    fn memory_table_fill_scheme_update_preflight_rejects_fields_outside_public_update() {
        let err = validate_update_fields(&["is_default".to_string()])
            .expect_err("is_default should stay internal");
        assert!(matches!(
            err,
            MemoryTableFillSchemePreflightError::InvalidField(field) if field == "is_default"
        ));
    }

    #[test]
    fn memory_table_fill_scheme_block_preflight_uses_non_mutating_boundary_selects() {
        assert!(MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL.starts_with("SELECT"));
        assert!(MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL.contains("table_fill_schemes"));
        assert!(MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL.contains("id = $1"));
        assert!(MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL.contains("user_id = $2"));
        assert!(MEMORY_TABLE_FILL_SCHEME_BLOCK_SELECT_SQL.starts_with("SELECT"));
        assert!(MEMORY_TABLE_FILL_SCHEME_BLOCK_SELECT_SQL.contains("table_fill_scheme_blocks b"));
        assert!(MEMORY_TABLE_FILL_SCHEME_BLOCK_SELECT_SQL.contains("JOIN table_fill_schemes s"));
        assert!(MEMORY_TABLE_FILL_SCHEME_BLOCK_SELECT_SQL.contains("b.id = $1"));
        assert!(MEMORY_TABLE_FILL_SCHEME_BLOCK_SELECT_SQL.contains("s.user_id = $2"));

        for sql in [
            MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL,
            MEMORY_TABLE_FILL_SCHEME_BLOCK_SELECT_SQL,
        ] {
            assert!(!sql.contains("INSERT"));
            assert!(!sql.contains("UPDATE "));
            assert!(!sql.contains("DELETE FROM"));
        }
        assert!(
            MEMORY_TABLE_FILL_SCHEME_BLOCK_PREFLIGHT_STOP_LINE
                .contains("non-mutating internal prep only")
        );
        assert!(
            MEMORY_TABLE_FILL_SCHEME_BLOCK_PREFLIGHT_STOP_LINE
                .contains("does not insert/update/delete table_fill_scheme_blocks")
        );
        assert!(
            MEMORY_TABLE_FILL_SCHEME_BLOCK_PREFLIGHT_STOP_LINE
                .contains("does not add gateway block POST/PATCH/DELETE/reorder exceptions")
        );
        assert!(
            MEMORY_TABLE_FILL_SCHEME_BLOCK_PREFLIGHT_STOP_LINE
                .contains("does not migrate table_fill/all runtime ownership")
        );
        assert!(
            MEMORY_TABLE_FILL_SCHEME_BLOCK_PREFLIGHT_STOP_LINE.contains("does not retire Python")
        );
    }

    #[test]
    fn memory_table_fill_scheme_block_update_preflight_validates_field_allowlist() {
        let request = MemoryTableFillSchemeBlockUpdatePreflightRequest {
            user_id: user_id(),
            block_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            update_fields: vec![
                "role".to_string(),
                "title".to_string(),
                "content".to_string(),
                "enabled".to_string(),
                "order_no".to_string(),
            ],
            role: Some("assistant".to_string()),
            title: Some("Memory prompt".to_string()),
            content: Some("content".to_string()),
            enabled: Some(true),
            order_no: Some(1),
        };

        validate_block_update_fields(&request).expect("valid block update fields");
    }

    #[test]
    fn memory_table_fill_scheme_block_update_preflight_rejects_unknown_fields() {
        let request = MemoryTableFillSchemeBlockUpdatePreflightRequest {
            user_id: user_id(),
            block_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            update_fields: vec!["scheme_id".to_string()],
            role: None,
            title: None,
            content: None,
            enabled: None,
            order_no: None,
        };

        let err = validate_block_update_fields(&request)
            .expect_err("scheme_id should stay outside block update preflight");
        assert!(matches!(
            err,
            MemoryTableFillSchemePreflightError::InvalidField(field) if field == "scheme_id"
        ));
    }

    #[test]
    fn memory_table_fill_scheme_block_update_preflight_rejects_invalid_role() {
        let request = MemoryTableFillSchemeBlockUpdatePreflightRequest {
            user_id: user_id(),
            block_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            update_fields: vec!["role".to_string()],
            role: Some("developer".to_string()),
            title: None,
            content: None,
            enabled: None,
            order_no: None,
        };

        let err = validate_block_update_fields(&request)
            .expect_err("developer should stay outside table-fill block roles");
        assert!(matches!(
            err,
            MemoryTableFillSchemePreflightError::InvalidBlockRole(role) if role == "developer"
        ));
    }
}
