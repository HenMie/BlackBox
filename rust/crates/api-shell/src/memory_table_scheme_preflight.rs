use serde::{Deserialize, Serialize};
use serde_json::Value;
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const MEMORY_TABLE_SCHEME_CREATE_PREFLIGHT_ROUTE: &str =
    "/_internal/memory/table-schemes/create-boundary/preflight";
pub const MEMORY_TABLE_SCHEME_UPDATE_PREFLIGHT_ROUTE: &str =
    "/_internal/memory/table-schemes/update-boundary/preflight";
pub const MEMORY_TABLE_SCHEME_DELETE_PREFLIGHT_ROUTE: &str =
    "/_internal/memory/table-schemes/delete-boundary/preflight";
pub const MEMORY_TABLE_SCHEME_DUPLICATE_PREFLIGHT_ROUTE: &str =
    "/_internal/memory/table-schemes/duplicate-boundary/preflight";
pub const MEMORY_TABLE_SCHEME_OWNED_SELECT_SQL: &str =
    "SELECT is_system FROM table_schemes WHERE id = $1 AND user_id = $2";
pub const MEMORY_TABLE_SCHEME_UPDATE_SELECT_SQL: &str = MEMORY_TABLE_SCHEME_OWNED_SELECT_SQL;
pub const MEMORY_TABLE_SCHEME_DELETE_SELECT_SQL: &str = MEMORY_TABLE_SCHEME_OWNED_SELECT_SQL;
pub const MEMORY_TABLE_SCHEME_DUPLICATE_SELECT_SQL: &str = MEMORY_TABLE_SCHEME_OWNED_SELECT_SQL;
pub const MEMORY_TABLE_SCHEME_PREFLIGHT_STOP_LINE: &str = "Memory table-scheme create/update/delete/duplicate preflight is non-mutating internal prep only: it validates table-scheme request boundaries plus owned update/delete/duplicate gates before Python table-scheme CRUD, but it does not insert, update, or delete table_schemes, does not ensure/create/demote default table schemes, does not add gateway POST/PATCH/DELETE/duplicate exceptions, does not migrate memory table-scheme write route ownership, does not cut over broad /api, and does not retire Python.";

const ALLOWED_UI_TYPES: [&str; 8] = [
    "text", "textarea", "date", "time", "datetime", "select", "number", "boolean",
];

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableSchemeCreatePreflightRequest {
    pub user_id: Uuid,
    pub name: String,
    #[serde(default)]
    pub description: Option<String>,
    #[serde(default)]
    pub tables: Value,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableSchemeUpdatePreflightRequest {
    pub user_id: Uuid,
    pub scheme_id: Uuid,
    #[serde(default)]
    pub update_fields: Vec<String>,
    #[serde(default)]
    pub name: Option<String>,
    #[serde(default)]
    pub description: Option<String>,
    #[serde(default)]
    pub tables: Option<Value>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableSchemeDeletePreflightRequest {
    pub user_id: Uuid,
    pub scheme_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableSchemeDuplicatePreflightRequest {
    pub user_id: Uuid,
    pub scheme_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct MemoryTableSchemeCreatePreflightResponse {
    pub user_id: Uuid,
    pub create_allowed: bool,
    pub non_mutating: bool,
    pub name: String,
    pub has_description: bool,
    pub table_count: usize,
    pub create_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct MemoryTableSchemeUpdatePreflightResponse {
    pub user_id: Uuid,
    pub scheme_id: Uuid,
    pub owned_scheme_exists: bool,
    pub is_system: bool,
    pub update_allowed: bool,
    pub non_mutating: bool,
    pub update_fields: Vec<String>,
    pub table_count: Option<usize>,
    pub permission_gate_sql: &'static str,
    pub update_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MemoryTableSchemeDeletePreflightResponse {
    pub user_id: Uuid,
    pub scheme_id: Uuid,
    pub owned_scheme_exists: bool,
    pub is_system: bool,
    pub delete_allowed: bool,
    pub non_mutating: bool,
    pub permission_gate_sql: &'static str,
    pub delete_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MemoryTableSchemeDuplicatePreflightResponse {
    pub user_id: Uuid,
    pub scheme_id: Uuid,
    pub owned_scheme_exists: bool,
    pub source_is_system: bool,
    pub duplicate_allowed: bool,
    pub non_mutating: bool,
    pub permission_gate_sql: &'static str,
    pub duplicate_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug)]
pub enum MemoryTableSchemePreflightError {
    MissingName,
    InvalidName,
    InvalidField(String),
    InvalidTables,
    InvalidTableDefinition(String),
    InvalidColumnDefinition(String),
    InvalidRules(String),
    SchemeNotFound,
    SystemSchemeImmutable,
    SystemSchemeDeleteImmutable,
    Database(sqlx::Error),
}

impl MemoryTableSchemePreflightError {
    pub fn public_message(&self) -> &'static str {
        match self {
            Self::MissingName | Self::InvalidName => "Invalid table scheme name",
            Self::InvalidField(_) => "Invalid table scheme update field",
            Self::InvalidTables => "Invalid table scheme tables",
            Self::InvalidTableDefinition(_) => "Invalid table scheme table definition",
            Self::InvalidColumnDefinition(_) => "Invalid table scheme column definition",
            Self::InvalidRules(_) => "Invalid table scheme rules",
            Self::SchemeNotFound => "Table scheme not found",
            Self::SystemSchemeImmutable => "Cannot edit system table scheme",
            Self::SystemSchemeDeleteImmutable => "Cannot delete system table scheme",
            Self::Database(_) => "Failed to preflight table scheme",
        }
    }
}

impl std::fmt::Display for MemoryTableSchemePreflightError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::MissingName => f.write_str("Missing table scheme name"),
            Self::InvalidName => f.write_str("Invalid table scheme name"),
            Self::InvalidField(field) => write!(f, "Invalid table scheme update field: {field}"),
            Self::InvalidTables => f.write_str("Invalid table scheme tables"),
            Self::InvalidTableDefinition(table) => {
                write!(f, "Invalid table scheme table definition for {table}")
            }
            Self::InvalidColumnDefinition(table) => {
                write!(f, "Invalid table scheme column definition for {table}")
            }
            Self::InvalidRules(table) => write!(f, "Invalid table scheme rules for {table}"),
            Self::SchemeNotFound => f.write_str("Table scheme not found"),
            Self::SystemSchemeImmutable => f.write_str("Cannot edit system table scheme"),
            Self::SystemSchemeDeleteImmutable => f.write_str("Cannot delete system table scheme"),
            Self::Database(err) => write!(f, "Failed to preflight table scheme: {err}"),
        }
    }
}

impl std::error::Error for MemoryTableSchemePreflightError {}

impl From<sqlx::Error> for MemoryTableSchemePreflightError {
    fn from(value: sqlx::Error) -> Self {
        Self::Database(value)
    }
}

fn validate_scheme_name(name: &str) -> Result<(), MemoryTableSchemePreflightError> {
    let name = name.trim();
    if name.is_empty() {
        return Err(MemoryTableSchemePreflightError::MissingName);
    }
    if name.chars().count() > 100 {
        return Err(MemoryTableSchemePreflightError::InvalidName);
    }
    Ok(())
}

fn validate_optional_string(
    object: &serde_json::Map<String, Value>,
    field: &str,
    table_name: &str,
) -> Result<(), MemoryTableSchemePreflightError> {
    if let Some(value) = object.get(field)
        && !value.is_null()
        && !value.is_string()
    {
        return Err(MemoryTableSchemePreflightError::InvalidTableDefinition(
            table_name.to_string(),
        ));
    }
    Ok(())
}

fn validate_required_string_len(
    object: &serde_json::Map<String, Value>,
    field: &str,
    max_len: usize,
    table_name: &str,
) -> Result<(), MemoryTableSchemePreflightError> {
    let Some(value) = object.get(field).and_then(Value::as_str) else {
        return Err(MemoryTableSchemePreflightError::InvalidTableDefinition(
            table_name.to_string(),
        ));
    };
    let len = value.trim().chars().count();
    if len == 0 || len > max_len {
        return Err(MemoryTableSchemePreflightError::InvalidTableDefinition(
            table_name.to_string(),
        ));
    }
    Ok(())
}

fn validate_string_array(
    object: &serde_json::Map<String, Value>,
    field: &str,
    table_name: &str,
) -> Result<(), MemoryTableSchemePreflightError> {
    if let Some(value) = object.get(field) {
        let Value::Array(items) = value else {
            return Err(MemoryTableSchemePreflightError::InvalidColumnDefinition(
                table_name.to_string(),
            ));
        };
        if items.iter().any(|item| !item.is_string()) {
            return Err(MemoryTableSchemePreflightError::InvalidColumnDefinition(
                table_name.to_string(),
            ));
        }
    }
    Ok(())
}

fn validate_column(
    column: &Value,
    table_name: &str,
) -> Result<(), MemoryTableSchemePreflightError> {
    let Value::Object(column) = column else {
        return Err(MemoryTableSchemePreflightError::InvalidColumnDefinition(
            table_name.to_string(),
        ));
    };
    for field in ["key", "name"] {
        let Some(value) = column.get(field).and_then(Value::as_str) else {
            return Err(MemoryTableSchemePreflightError::InvalidColumnDefinition(
                table_name.to_string(),
            ));
        };
        let len = value.trim().chars().count();
        if len == 0 || len > 100 {
            return Err(MemoryTableSchemePreflightError::InvalidColumnDefinition(
                table_name.to_string(),
            ));
        }
    }
    validate_string_array(column, "examples", table_name)?;
    validate_string_array(column, "ui_options", table_name)?;
    for field in ["description", "typed_field", "ui_placeholder"] {
        if let Some(value) = column.get(field)
            && !value.is_null()
            && !value.is_string()
        {
            return Err(MemoryTableSchemePreflightError::InvalidColumnDefinition(
                table_name.to_string(),
            ));
        }
    }
    if let Some(value) = column.get("ui_type") {
        let Some(ui_type) = value
            .as_str()
            .or_else(|| if value.is_null() { Some("") } else { None })
        else {
            return Err(MemoryTableSchemePreflightError::InvalidColumnDefinition(
                table_name.to_string(),
            ));
        };
        if !ui_type.is_empty() && !ALLOWED_UI_TYPES.contains(&ui_type) {
            return Err(MemoryTableSchemePreflightError::InvalidColumnDefinition(
                table_name.to_string(),
            ));
        }
    }
    Ok(())
}

fn validate_rules(value: &Value, table_name: &str) -> Result<(), MemoryTableSchemePreflightError> {
    let Value::Object(rules) = value else {
        return Err(MemoryTableSchemePreflightError::InvalidRules(
            table_name.to_string(),
        ));
    };
    for field in ["init", "insert", "update", "delete"] {
        if let Some(value) = rules.get(field)
            && !value.is_string()
        {
            return Err(MemoryTableSchemePreflightError::InvalidRules(
                table_name.to_string(),
            ));
        }
    }
    Ok(())
}

fn table_count(tables: &Value) -> Result<usize, MemoryTableSchemePreflightError> {
    if tables.is_null() {
        return Ok(0);
    }
    let Value::Object(tables) = tables else {
        return Err(MemoryTableSchemePreflightError::InvalidTables);
    };
    for (table_name, table) in tables {
        let Value::Object(table) = table else {
            return Err(MemoryTableSchemePreflightError::InvalidTableDefinition(
                table_name.clone(),
            ));
        };
        validate_required_string_len(table, "display_name", 100, table_name)?;
        validate_optional_string(table, "description", table_name)?;
        if let Some(value) = table.get("single_row")
            && !value.is_boolean()
        {
            return Err(MemoryTableSchemePreflightError::InvalidTableDefinition(
                table_name.clone(),
            ));
        }
        if let Some(value) = table.get("columns") {
            let Value::Array(columns) = value else {
                return Err(MemoryTableSchemePreflightError::InvalidTableDefinition(
                    table_name.clone(),
                ));
            };
            for column in columns {
                validate_column(column, table_name)?;
            }
        }
        if let Some(value) = table.get("rules") {
            validate_rules(value, table_name)?;
        }
        validate_optional_string(table, "checks", table_name)?;
    }
    Ok(tables.len())
}

fn validate_update_fields(fields: &[String]) -> Result<(), MemoryTableSchemePreflightError> {
    for field in fields {
        match field.as_str() {
            "name" | "description" | "tables" => {}
            _ => return Err(MemoryTableSchemePreflightError::InvalidField(field.clone())),
        }
    }
    Ok(())
}

pub fn preflight_memory_table_scheme_create(
    request: &MemoryTableSchemeCreatePreflightRequest,
) -> Result<MemoryTableSchemeCreatePreflightResponse, MemoryTableSchemePreflightError> {
    validate_scheme_name(&request.name)?;
    let table_count = table_count(&request.tables)?;
    Ok(MemoryTableSchemeCreatePreflightResponse {
        user_id: request.user_id,
        create_allowed: true,
        non_mutating: true,
        name: request.name.clone(),
        has_description: request
            .description
            .as_deref()
            .is_some_and(|value| !value.is_empty()),
        table_count,
        create_contract: "Python remains owner of TableScheme insert, is_system=false assignment, db.add/commit/refresh, default scheme ensure/demotion elsewhere, and response materialization after this preflight.",
        stop_line: MEMORY_TABLE_SCHEME_PREFLIGHT_STOP_LINE,
    })
}

async fn fetch_owned_scheme_system_flag(
    pool: &PgPool,
    scheme_id: Uuid,
    user_id: Uuid,
) -> Result<bool, MemoryTableSchemePreflightError> {
    let row = sqlx::query(MEMORY_TABLE_SCHEME_OWNED_SELECT_SQL)
        .bind(scheme_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await?;
    let Some(row) = row else {
        return Err(MemoryTableSchemePreflightError::SchemeNotFound);
    };
    Ok(row.get("is_system"))
}

pub async fn preflight_memory_table_scheme_update(
    pool: &PgPool,
    request: &MemoryTableSchemeUpdatePreflightRequest,
) -> Result<MemoryTableSchemeUpdatePreflightResponse, MemoryTableSchemePreflightError> {
    validate_update_fields(&request.update_fields)?;
    if request.update_fields.iter().any(|field| field == "name") {
        if let Some(name) = &request.name {
            validate_scheme_name(name)?;
        }
    }
    let table_count = if request.update_fields.iter().any(|field| field == "tables") {
        Some(table_count(
            request.tables.as_ref().unwrap_or(&Value::Null),
        )?)
    } else {
        None
    };
    let is_system =
        fetch_owned_scheme_system_flag(pool, request.scheme_id, request.user_id).await?;
    if is_system {
        return Err(MemoryTableSchemePreflightError::SystemSchemeImmutable);
    }
    Ok(MemoryTableSchemeUpdatePreflightResponse {
        user_id: request.user_id,
        scheme_id: request.scheme_id,
        owned_scheme_exists: true,
        is_system,
        update_allowed: true,
        non_mutating: true,
        update_fields: request.update_fields.clone(),
        table_count,
        permission_gate_sql: MEMORY_TABLE_SCHEME_UPDATE_SELECT_SQL,
        update_contract: "Python remains owner of TableScheme setattr, db.commit, db.refresh, and response materialization after this preflight.",
        stop_line: MEMORY_TABLE_SCHEME_PREFLIGHT_STOP_LINE,
    })
}

pub async fn preflight_memory_table_scheme_delete(
    pool: &PgPool,
    request: &MemoryTableSchemeDeletePreflightRequest,
) -> Result<MemoryTableSchemeDeletePreflightResponse, MemoryTableSchemePreflightError> {
    let is_system =
        fetch_owned_scheme_system_flag(pool, request.scheme_id, request.user_id).await?;
    if is_system {
        return Err(MemoryTableSchemePreflightError::SystemSchemeDeleteImmutable);
    }
    Ok(MemoryTableSchemeDeletePreflightResponse {
        user_id: request.user_id,
        scheme_id: request.scheme_id,
        owned_scheme_exists: true,
        is_system,
        delete_allowed: true,
        non_mutating: true,
        permission_gate_sql: MEMORY_TABLE_SCHEME_DELETE_SELECT_SQL,
        delete_contract: "Python remains owner of TableScheme delete, db.delete, db.commit, and no-content response materialization after this preflight.",
        stop_line: MEMORY_TABLE_SCHEME_PREFLIGHT_STOP_LINE,
    })
}

pub async fn preflight_memory_table_scheme_duplicate(
    pool: &PgPool,
    request: &MemoryTableSchemeDuplicatePreflightRequest,
) -> Result<MemoryTableSchemeDuplicatePreflightResponse, MemoryTableSchemePreflightError> {
    let source_is_system =
        fetch_owned_scheme_system_flag(pool, request.scheme_id, request.user_id).await?;
    Ok(MemoryTableSchemeDuplicatePreflightResponse {
        user_id: request.user_id,
        scheme_id: request.scheme_id,
        owned_scheme_exists: true,
        source_is_system,
        duplicate_allowed: true,
        non_mutating: true,
        permission_gate_sql: MEMORY_TABLE_SCHEME_DUPLICATE_SELECT_SQL,
        duplicate_contract: "Python remains owner of TableScheme source copy, non-system duplicate insert, db.add/commit/refresh, and response materialization after this preflight.",
        stop_line: MEMORY_TABLE_SCHEME_PREFLIGHT_STOP_LINE,
    })
}

#[cfg(test)]
mod tests {
    use super::{
        MEMORY_TABLE_SCHEME_DELETE_SELECT_SQL, MEMORY_TABLE_SCHEME_DUPLICATE_SELECT_SQL,
        MEMORY_TABLE_SCHEME_PREFLIGHT_STOP_LINE, MEMORY_TABLE_SCHEME_UPDATE_SELECT_SQL,
        MemoryTableSchemeCreatePreflightRequest, MemoryTableSchemePreflightError,
        preflight_memory_table_scheme_create, table_count, validate_update_fields,
    };
    use serde_json::json;
    use uuid::Uuid;

    fn user_id() -> Uuid {
        Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse")
    }

    fn valid_tables() -> serde_json::Value {
        json!({
            "tasks": {
                "display_name": "Tasks",
                "description": "task memory",
                "single_row": false,
                "columns": [
                    {
                        "key": "title",
                        "name": "Title",
                        "description": "title",
                        "examples": ["A"],
                        "typed_field": null,
                        "ui_type": "text",
                        "ui_options": [],
                        "ui_placeholder": null
                    }
                ],
                "rules": {"init": "", "insert": "", "update": "", "delete": ""},
                "checks": ""
            }
        })
    }

    #[test]
    fn table_scheme_create_preflight_is_non_mutating_boundary_only() {
        let request = MemoryTableSchemeCreatePreflightRequest {
            user_id: user_id(),
            name: "Custom scheme".to_string(),
            description: Some("description".to_string()),
            tables: valid_tables(),
        };

        let response = preflight_memory_table_scheme_create(&request).expect("valid preflight");

        assert!(response.create_allowed);
        assert!(response.non_mutating);
        assert_eq!(response.table_count, 1);
        assert!(
            response
                .create_contract
                .contains("Python remains owner of TableScheme insert")
        );
        assert!(
            response
                .stop_line
                .contains("does not insert, update, or delete table_schemes")
        );
        assert!(
            response
                .stop_line
                .contains("does not ensure/create/demote default table schemes")
        );
        assert!(
            response
                .stop_line
                .contains("does not add gateway POST/PATCH/DELETE/duplicate exceptions")
        );
        assert!(response.stop_line.contains("does not retire Python"));
    }

    #[test]
    fn table_scheme_create_preflight_rejects_invalid_name_and_tables() {
        let invalid_name = MemoryTableSchemeCreatePreflightRequest {
            user_id: user_id(),
            name: "".to_string(),
            description: None,
            tables: valid_tables(),
        };
        assert!(matches!(
            preflight_memory_table_scheme_create(&invalid_name),
            Err(MemoryTableSchemePreflightError::MissingName)
        ));

        let invalid_tables = MemoryTableSchemeCreatePreflightRequest {
            user_id: user_id(),
            name: "Custom scheme".to_string(),
            description: None,
            tables: json!({"tasks": {"display_name": ""}}),
        };
        assert!(matches!(
            preflight_memory_table_scheme_create(&invalid_tables),
            Err(MemoryTableSchemePreflightError::InvalidTableDefinition(table)) if table == "tasks"
        ));
    }

    #[test]
    fn table_scheme_update_preflight_uses_non_mutating_owned_select_and_field_allowlist() {
        for sql in [
            MEMORY_TABLE_SCHEME_UPDATE_SELECT_SQL,
            MEMORY_TABLE_SCHEME_DELETE_SELECT_SQL,
            MEMORY_TABLE_SCHEME_DUPLICATE_SELECT_SQL,
        ] {
            assert!(sql.starts_with("SELECT"));
            assert!(sql.contains("table_schemes"));
            assert!(sql.contains("id = $1"));
            assert!(sql.contains("user_id = $2"));
            assert!(!sql.contains("UPDATE "));
            assert!(!sql.contains("DELETE FROM"));
        }
        validate_update_fields(&[
            "name".to_string(),
            "description".to_string(),
            "tables".to_string(),
        ])
        .expect("valid fields");
        let err = validate_update_fields(&["is_system".to_string()])
            .expect_err("is_system should stay outside public update");
        assert!(matches!(
            err,
            MemoryTableSchemePreflightError::InvalidField(field) if field == "is_system"
        ));
    }

    #[test]
    fn table_scheme_preflight_stop_line_stays_below_route_owner_transfer() {
        assert!(MEMORY_TABLE_SCHEME_PREFLIGHT_STOP_LINE.contains("non-mutating"));
        assert!(
            MEMORY_TABLE_SCHEME_PREFLIGHT_STOP_LINE
                .contains("does not insert, update, or delete table_schemes")
        );
        assert!(MEMORY_TABLE_SCHEME_PREFLIGHT_STOP_LINE.contains("DELETE/duplicate exceptions"));
        assert!(
            MEMORY_TABLE_SCHEME_PREFLIGHT_STOP_LINE
                .contains("does not migrate memory table-scheme write route ownership")
        );
        assert!(MEMORY_TABLE_SCHEME_PREFLIGHT_STOP_LINE.contains("broad /api"));
    }

    #[test]
    fn table_scheme_table_count_accepts_empty_and_rejects_non_object() {
        assert_eq!(table_count(&json!({})).expect("empty object"), 0);
        assert!(matches!(
            table_count(&json!([])),
            Err(MemoryTableSchemePreflightError::InvalidTables)
        ));
    }
}
