use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const MEMORY_TABLE_FILL_SCHEME_CREATE_PREFLIGHT_ROUTE: &str =
    "/_internal/memory/table-fill/schemes/create-boundary/preflight";
pub const MEMORY_TABLE_FILL_SCHEME_UPDATE_PREFLIGHT_ROUTE: &str =
    "/_internal/memory/table-fill/schemes/update-boundary/preflight";
pub const MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL: &str =
    "SELECT is_default FROM table_fill_schemes WHERE id = $1 AND user_id = $2";
pub const MEMORY_TABLE_FILL_SCHEME_PREFLIGHT_STOP_LINE: &str = "Memory table-fill scheme preflight is non-mutating internal prep only: it validates table-fill scheme create/update field boundaries and the owned non-default update gate before Python scheme CRUD, but it does not insert or update table_fill_schemes, does not insert/update/delete table_fill_scheme_blocks, does not create or patch default schemes, does not add gateway POST/PATCH/DELETE exceptions, does not migrate table_fill/all runtime ownership, does not cut over broad /api, and does not retire Python.";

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

#[derive(Debug)]
pub enum MemoryTableFillSchemePreflightError {
    MissingName,
    InvalidName,
    InvalidTemperature,
    InvalidField(String),
    InvalidBlockRole(String),
    InvalidBlockTitle,
    SchemeNotFound,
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
        if !ALLOWED_BLOCK_ROLES.contains(&block.role.as_str()) {
            return Err(MemoryTableFillSchemePreflightError::InvalidBlockRole(
                block.role.clone(),
            ));
        }
        let title = block.title.trim();
        if title.is_empty() || title.chars().count() > 100 {
            return Err(MemoryTableFillSchemePreflightError::InvalidBlockTitle);
        }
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

#[cfg(test)]
mod tests {
    use super::{
        MEMORY_TABLE_FILL_SCHEME_PREFLIGHT_STOP_LINE, MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL,
        MemoryTableFillSchemeBlockPreflightRequest, MemoryTableFillSchemeCreatePreflightRequest,
        MemoryTableFillSchemePreflightError, MemoryTableFillSchemeUpdatePreflightRequest,
        preflight_memory_table_fill_scheme_create, validate_update_fields,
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
}
