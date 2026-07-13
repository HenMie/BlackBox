use serde::{Deserialize, Serialize};
use serde_json::Value;
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const MEMORY_TABLE_FILL_AUTO_CONFIG_UPSERT_PREFLIGHT_ROUTE: &str =
    "/_internal/memory/table-fill/auto-config/upsert-boundary/preflight";
pub const MEMORY_TABLE_FILL_AUTO_CONFIG_CHARACTER_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM ai_characters WHERE id = $1 AND user_id = $2) AS owned_reference_exists";
pub const MEMORY_TABLE_FILL_AUTO_CONFIG_FILL_SCHEME_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM table_fill_schemes WHERE id = $1 AND user_id = $2) AS owned_reference_exists";
pub const MEMORY_TABLE_FILL_AUTO_CONFIG_TABLE_SCHEME_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM table_schemes WHERE id = $1 AND user_id = $2) AS owned_reference_exists";
pub const MEMORY_TABLE_FILL_AUTO_CONFIG_UPSERT_PREFLIGHT_STOP_LINE: &str = "Memory table-fill auto-config upsert preflight is non-mutating internal rollback prep only: it validates request bounds, owned character, and optional owned fill/table schemes in character -> fill scheme -> table scheme order for the legacy Python router and Rust public handler, but it does not insert or update auto_fill_configs, does not run auto_fill_if_due, does not own the gateway route by itself, does not migrate table_fill/all or auto-fill orchestration ownership, does not cut over broad /api, and does not retire Python.";

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillAutoConfigUpsertPreflightRequest {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub enabled: bool,
    #[serde(default)]
    pub scheme_id: Option<Uuid>,
    #[serde(default)]
    pub table_scheme_id: Option<Uuid>,
    pub context_depth: i32,
    pub update_frequency: i32,
    #[serde(default)]
    pub table_configs: Value,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct MemoryTableFillAutoConfigUpsertPreflightResponse {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub upsert_allowed: bool,
    pub non_mutating: bool,
    pub enabled: bool,
    pub has_scheme_id: bool,
    pub has_table_scheme_id: bool,
    pub context_depth: i32,
    pub update_frequency: i32,
    pub table_config_count: usize,
    pub bounds_contract: &'static str,
    pub upsert_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug)]
pub enum MemoryTableFillAutoConfigPreflightError {
    CharacterNotFound,
    SchemeNotFound,
    TableSchemeNotFound,
    InvalidContextDepth,
    InvalidUpdateFrequency,
    InvalidTableConfigs,
    InvalidTableConfigValue(String),
    Database(sqlx::Error),
}

impl MemoryTableFillAutoConfigPreflightError {
    pub fn public_message(&self) -> &'static str {
        match self {
            Self::CharacterNotFound => "Ai Character not found",
            Self::SchemeNotFound => "Scheme not found",
            Self::TableSchemeNotFound => "Table scheme not found",
            Self::InvalidContextDepth => "Invalid auto-fill context depth",
            Self::InvalidUpdateFrequency => "Invalid auto-fill update frequency",
            Self::InvalidTableConfigs => "Invalid auto-fill table configs",
            Self::InvalidTableConfigValue(_) => "Invalid auto-fill table config value",
            Self::Database(_) => "Failed to preflight auto-fill config",
        }
    }
}

impl std::fmt::Display for MemoryTableFillAutoConfigPreflightError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::CharacterNotFound => f.write_str("Ai Character not found"),
            Self::SchemeNotFound => f.write_str("Scheme not found"),
            Self::TableSchemeNotFound => f.write_str("Table scheme not found"),
            Self::InvalidContextDepth => f.write_str("Invalid auto-fill context depth"),
            Self::InvalidUpdateFrequency => f.write_str("Invalid auto-fill update frequency"),
            Self::InvalidTableConfigs => f.write_str("Invalid auto-fill table configs"),
            Self::InvalidTableConfigValue(key) => {
                write!(f, "Invalid auto-fill table config value for {key}")
            }
            Self::Database(err) => write!(f, "Failed to preflight auto-fill config: {err}"),
        }
    }
}

impl std::error::Error for MemoryTableFillAutoConfigPreflightError {}

impl From<sqlx::Error> for MemoryTableFillAutoConfigPreflightError {
    fn from(value: sqlx::Error) -> Self {
        Self::Database(value)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum MemoryTableFillAutoConfigOwnershipKind {
    Character,
    FillScheme,
    TableScheme,
}

impl MemoryTableFillAutoConfigOwnershipKind {
    fn not_found_error(self) -> MemoryTableFillAutoConfigPreflightError {
        match self {
            Self::Character => MemoryTableFillAutoConfigPreflightError::CharacterNotFound,
            Self::FillScheme => MemoryTableFillAutoConfigPreflightError::SchemeNotFound,
            Self::TableScheme => MemoryTableFillAutoConfigPreflightError::TableSchemeNotFound,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct MemoryTableFillAutoConfigOwnershipCheck {
    kind: MemoryTableFillAutoConfigOwnershipKind,
    reference_id: Uuid,
    sql: &'static str,
}

fn memory_table_fill_auto_config_ownership_checks(
    character_id: Uuid,
    scheme_id: Option<Uuid>,
    table_scheme_id: Option<Uuid>,
) -> Vec<MemoryTableFillAutoConfigOwnershipCheck> {
    let mut checks = vec![MemoryTableFillAutoConfigOwnershipCheck {
        kind: MemoryTableFillAutoConfigOwnershipKind::Character,
        reference_id: character_id,
        sql: MEMORY_TABLE_FILL_AUTO_CONFIG_CHARACTER_SELECT_SQL,
    }];
    if let Some(scheme_id) = scheme_id {
        checks.push(MemoryTableFillAutoConfigOwnershipCheck {
            kind: MemoryTableFillAutoConfigOwnershipKind::FillScheme,
            reference_id: scheme_id,
            sql: MEMORY_TABLE_FILL_AUTO_CONFIG_FILL_SCHEME_SELECT_SQL,
        });
    }
    if let Some(table_scheme_id) = table_scheme_id {
        checks.push(MemoryTableFillAutoConfigOwnershipCheck {
            kind: MemoryTableFillAutoConfigOwnershipKind::TableScheme,
            reference_id: table_scheme_id,
            sql: MEMORY_TABLE_FILL_AUTO_CONFIG_TABLE_SCHEME_SELECT_SQL,
        });
    }
    checks
}

pub async fn validate_memory_table_fill_auto_config_ownership(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    scheme_id: Option<Uuid>,
    table_scheme_id: Option<Uuid>,
) -> Result<(), MemoryTableFillAutoConfigPreflightError> {
    for check in
        memory_table_fill_auto_config_ownership_checks(character_id, scheme_id, table_scheme_id)
    {
        let row = sqlx::query(check.sql)
            .bind(check.reference_id)
            .bind(user_id)
            .fetch_one(pool)
            .await?;
        let owned_reference_exists: bool = row.get("owned_reference_exists");
        if !owned_reference_exists {
            return Err(check.kind.not_found_error());
        }
    }
    Ok(())
}

fn validate_context_depth(value: i32) -> Result<(), MemoryTableFillAutoConfigPreflightError> {
    if !(1..=200).contains(&value) {
        return Err(MemoryTableFillAutoConfigPreflightError::InvalidContextDepth);
    }
    Ok(())
}

fn validate_update_frequency(value: i32) -> Result<(), MemoryTableFillAutoConfigPreflightError> {
    if !(1..=100).contains(&value) {
        return Err(MemoryTableFillAutoConfigPreflightError::InvalidUpdateFrequency);
    }
    Ok(())
}

fn validate_optional_bool(
    config: &serde_json::Map<String, Value>,
    field: &str,
    table_name: &str,
) -> Result<(), MemoryTableFillAutoConfigPreflightError> {
    if let Some(value) = config.get(field)
        && !value.is_boolean()
    {
        return Err(
            MemoryTableFillAutoConfigPreflightError::InvalidTableConfigValue(
                table_name.to_string(),
            ),
        );
    }
    Ok(())
}

fn validate_optional_i64_bounds(
    config: &serde_json::Map<String, Value>,
    field: &str,
    min: i64,
    max: i64,
    table_name: &str,
) -> Result<(), MemoryTableFillAutoConfigPreflightError> {
    if let Some(value) = config.get(field) {
        if value.is_null() {
            return Ok(());
        }
        let Some(number) = value.as_i64() else {
            return Err(
                MemoryTableFillAutoConfigPreflightError::InvalidTableConfigValue(
                    table_name.to_string(),
                ),
            );
        };
        if !(min..=max).contains(&number) {
            return Err(
                MemoryTableFillAutoConfigPreflightError::InvalidTableConfigValue(
                    table_name.to_string(),
                ),
            );
        }
    }
    Ok(())
}

fn table_config_count(value: &Value) -> Result<usize, MemoryTableFillAutoConfigPreflightError> {
    if value.is_null() {
        return Ok(0);
    }
    let Value::Object(configs) = value else {
        return Err(MemoryTableFillAutoConfigPreflightError::InvalidTableConfigs);
    };
    for (table_name, config) in configs {
        let Value::Object(config) = config else {
            return Err(
                MemoryTableFillAutoConfigPreflightError::InvalidTableConfigValue(
                    table_name.clone(),
                ),
            );
        };
        validate_optional_bool(config, "enabled", table_name)?;
        validate_optional_i64_bounds(config, "context_depth", 1, 200, table_name)?;
        validate_optional_i64_bounds(config, "update_frequency", 1, 100, table_name)?;
    }
    Ok(configs.len())
}

fn validate_memory_table_fill_auto_config_request(
    request: &MemoryTableFillAutoConfigUpsertPreflightRequest,
) -> Result<usize, MemoryTableFillAutoConfigPreflightError> {
    validate_context_depth(request.context_depth)?;
    validate_update_frequency(request.update_frequency)?;
    table_config_count(&request.table_configs)
}

fn materialize_memory_table_fill_auto_config_upsert_preflight_response(
    request: &MemoryTableFillAutoConfigUpsertPreflightRequest,
    table_config_count: usize,
) -> MemoryTableFillAutoConfigUpsertPreflightResponse {
    MemoryTableFillAutoConfigUpsertPreflightResponse {
        user_id: request.user_id,
        character_id: request.character_id,
        upsert_allowed: true,
        non_mutating: true,
        enabled: request.enabled,
        has_scheme_id: request.scheme_id.is_some(),
        has_table_scheme_id: request.table_scheme_id.is_some(),
        context_depth: request.context_depth,
        update_frequency: request.update_frequency,
        table_config_count,
        bounds_contract: "Matches Python AutoFillConfigUpsert bounds: context_depth 1..=200, update_frequency 1..=100, and per-table enabled/context_depth/update_frequency value shape.",
        upsert_contract: "Rust public API owns production character/fill-scheme/table-scheme ownership validation, table_configs normalization, PostgreSQL ON CONFLICT upsert into auto_fill_configs, reload, and response materialization; this preflight remains a non-mutating rollback guard.",
        stop_line: MEMORY_TABLE_FILL_AUTO_CONFIG_UPSERT_PREFLIGHT_STOP_LINE,
    }
}

pub async fn preflight_memory_table_fill_auto_config_upsert(
    pool: &PgPool,
    request: &MemoryTableFillAutoConfigUpsertPreflightRequest,
) -> Result<MemoryTableFillAutoConfigUpsertPreflightResponse, MemoryTableFillAutoConfigPreflightError>
{
    let table_config_count = validate_memory_table_fill_auto_config_request(request)?;
    validate_memory_table_fill_auto_config_ownership(
        pool,
        request.user_id,
        request.character_id,
        request.scheme_id,
        request.table_scheme_id,
    )
    .await?;
    Ok(
        materialize_memory_table_fill_auto_config_upsert_preflight_response(
            request,
            table_config_count,
        ),
    )
}

#[cfg(test)]
mod tests {
    use super::{
        MEMORY_TABLE_FILL_AUTO_CONFIG_CHARACTER_SELECT_SQL,
        MEMORY_TABLE_FILL_AUTO_CONFIG_FILL_SCHEME_SELECT_SQL,
        MEMORY_TABLE_FILL_AUTO_CONFIG_TABLE_SCHEME_SELECT_SQL,
        MEMORY_TABLE_FILL_AUTO_CONFIG_UPSERT_PREFLIGHT_STOP_LINE,
        MemoryTableFillAutoConfigOwnershipKind, MemoryTableFillAutoConfigPreflightError,
        MemoryTableFillAutoConfigUpsertPreflightRequest,
        materialize_memory_table_fill_auto_config_upsert_preflight_response,
        memory_table_fill_auto_config_ownership_checks,
        validate_memory_table_fill_auto_config_request,
    };
    use serde_json::json;
    use uuid::Uuid;

    fn request() -> MemoryTableFillAutoConfigUpsertPreflightRequest {
        MemoryTableFillAutoConfigUpsertPreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000222")
                .expect("uuid should parse"),
            enabled: true,
            scheme_id: Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000333").expect("uuid should parse"),
            ),
            table_scheme_id: None,
            context_depth: 3,
            update_frequency: 1,
            table_configs: json!({
                "chat_summaries": {"enabled": true, "context_depth": 5, "update_frequency": 2}
            }),
        }
    }

    #[test]
    fn auto_config_upsert_preflight_is_non_mutating_boundary_only() {
        let request = request();
        let table_config_count =
            validate_memory_table_fill_auto_config_request(&request).expect("valid request");
        let response = materialize_memory_table_fill_auto_config_upsert_preflight_response(
            &request,
            table_config_count,
        );

        assert!(response.upsert_allowed);
        assert!(response.non_mutating);
        assert!(response.has_scheme_id);
        assert_eq!(response.table_config_count, 1);
        assert!(response.bounds_contract.contains("context_depth 1..=200"));
        assert!(
            response
                .upsert_contract
                .contains("Rust public API owns production")
        );
        assert!(
            response
                .upsert_contract
                .contains("non-mutating rollback guard")
        );
        assert!(
            response
                .stop_line
                .contains("does not insert or update auto_fill_configs")
        );
        assert!(response.stop_line.contains("does not run auto_fill_if_due"));
        assert!(
            response
                .stop_line
                .contains("does not own the gateway route by itself")
        );
        assert!(response.stop_line.contains("does not retire Python"));
    }

    #[test]
    fn auto_config_upsert_preflight_rejects_invalid_global_bounds() {
        let mut invalid_depth = request();
        invalid_depth.context_depth = 0;
        assert!(matches!(
            validate_memory_table_fill_auto_config_request(&invalid_depth),
            Err(MemoryTableFillAutoConfigPreflightError::InvalidContextDepth)
        ));

        let mut invalid_frequency = request();
        invalid_frequency.update_frequency = 101;
        assert!(matches!(
            validate_memory_table_fill_auto_config_request(&invalid_frequency),
            Err(MemoryTableFillAutoConfigPreflightError::InvalidUpdateFrequency)
        ));
    }

    #[test]
    fn auto_config_upsert_preflight_rejects_invalid_table_config_bounds() {
        let mut invalid = request();
        invalid.table_configs = json!({"tasks": {"context_depth": 0}});

        assert!(matches!(
            validate_memory_table_fill_auto_config_request(&invalid),
            Err(MemoryTableFillAutoConfigPreflightError::InvalidTableConfigValue(table))
                if table == "tasks"
        ));
    }

    #[test]
    fn auto_config_upsert_preflight_allows_null_optional_table_bounds() {
        let mut valid = request();
        valid.table_configs = json!({
            "chat_summaries": {"enabled": true, "context_depth": null, "update_frequency": null}
        });

        assert_eq!(
            validate_memory_table_fill_auto_config_request(&valid).expect("valid preflight"),
            1
        );
    }

    #[test]
    fn auto_config_upsert_ownership_checks_are_ordered_and_optional() {
        let mut with_both_schemes = request();
        with_both_schemes.table_scheme_id = Some(
            Uuid::parse_str("00000000-0000-0000-0000-000000000444").expect("uuid should parse"),
        );

        let checks = memory_table_fill_auto_config_ownership_checks(
            with_both_schemes.character_id,
            with_both_schemes.scheme_id,
            with_both_schemes.table_scheme_id,
        );
        assert_eq!(
            checks.iter().map(|check| check.kind).collect::<Vec<_>>(),
            vec![
                MemoryTableFillAutoConfigOwnershipKind::Character,
                MemoryTableFillAutoConfigOwnershipKind::FillScheme,
                MemoryTableFillAutoConfigOwnershipKind::TableScheme,
            ]
        );

        let mut without_schemes = request();
        without_schemes.scheme_id = None;
        without_schemes.table_scheme_id = None;
        let checks = memory_table_fill_auto_config_ownership_checks(
            without_schemes.character_id,
            without_schemes.scheme_id,
            without_schemes.table_scheme_id,
        );
        assert_eq!(checks.len(), 1);
        assert_eq!(
            checks[0].kind,
            MemoryTableFillAutoConfigOwnershipKind::Character
        );
    }

    #[test]
    fn auto_config_upsert_ownership_queries_are_scoped_selects() {
        for (sql, table) in [
            (
                MEMORY_TABLE_FILL_AUTO_CONFIG_CHARACTER_SELECT_SQL,
                "ai_characters",
            ),
            (
                MEMORY_TABLE_FILL_AUTO_CONFIG_FILL_SCHEME_SELECT_SQL,
                "table_fill_schemes",
            ),
            (
                MEMORY_TABLE_FILL_AUTO_CONFIG_TABLE_SCHEME_SELECT_SQL,
                "table_schemes",
            ),
        ] {
            assert!(sql.starts_with("SELECT EXISTS"));
            assert!(sql.contains(table));
            assert!(sql.contains("id = $1"));
            assert!(sql.contains("user_id = $2"));
            assert!(!sql.contains("INSERT"));
            assert!(!sql.contains("UPDATE"));
            assert!(!sql.contains("DELETE"));
        }
    }

    #[test]
    fn auto_config_upsert_ownership_errors_keep_public_not_found_contract() {
        assert_eq!(
            MemoryTableFillAutoConfigPreflightError::CharacterNotFound.public_message(),
            "Ai Character not found"
        );
        assert_eq!(
            MemoryTableFillAutoConfigPreflightError::SchemeNotFound.public_message(),
            "Scheme not found"
        );
        assert_eq!(
            MemoryTableFillAutoConfigPreflightError::TableSchemeNotFound.public_message(),
            "Table scheme not found"
        );
    }

    #[test]
    fn auto_config_upsert_stop_line_stays_below_runtime_transfer() {
        assert!(MEMORY_TABLE_FILL_AUTO_CONFIG_UPSERT_PREFLIGHT_STOP_LINE.contains("non-mutating"));
        assert!(
            MEMORY_TABLE_FILL_AUTO_CONFIG_UPSERT_PREFLIGHT_STOP_LINE
                .contains("does not migrate table_fill/all or auto-fill orchestration ownership")
        );
        assert!(MEMORY_TABLE_FILL_AUTO_CONFIG_UPSERT_PREFLIGHT_STOP_LINE.contains("broad /api"));
    }
}
