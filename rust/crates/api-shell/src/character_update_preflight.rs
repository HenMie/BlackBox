use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const CHARACTER_UPDATE_PREFLIGHT_ROUTE: &str =
    "/_internal/characters/update-boundary/preflight";
pub const CHARACTER_UPDATE_PREFLIGHT_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM ai_characters WHERE id = $1 AND user_id = $2) AS owned_character_exists";
pub const CHARACTER_UPDATE_PREFLIGHT_STOP_LINE: &str = "Character UPDATE preflight is non-mutating internal prep only: it validates the owned-character permission gate and sparse update-field allowlist, but it does not execute UPDATE, does not validate template/scheme bindings, does not run memory-write side effects, does not add a gateway PATCH exception beyond /memory-toggles, does not cut over broad /api, and does not retire Python.";
pub const CHARACTER_UPDATE_ALLOWED_FIELDS: [&str; 14] = [
    "name",
    "avatar_url",
    "prompt_template_id",
    "diary_template_id",
    "moment_template_id",
    "chat_scheme_id",
    "diary_scheme_id",
    "moment_scheme_id",
    "diary_enabled",
    "diary_auto_rule",
    "moment_enabled",
    "moment_auto_rule",
    "festivals_enabled",
    "memory_recall_config",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CharacterUpdatePreflightRequest {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub update_fields: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct CharacterUpdatePreflightResponse {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub owned_character_exists: bool,
    pub update_allowed: bool,
    pub non_mutating: bool,
    pub update_fields: Vec<String>,
    pub allowed_update_fields: Vec<&'static str>,
    pub permission_gate_sql: &'static str,
    pub update_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug)]
pub enum CharacterUpdatePreflightError {
    NotFound,
    InvalidField(String),
    Database(sqlx::Error),
}

impl CharacterUpdatePreflightError {
    pub fn public_message(&self) -> &'static str {
        match self {
            Self::NotFound => "Ai Character not found",
            Self::InvalidField(_) => "Invalid character update field",
            Self::Database(_) => "Failed to preflight character update",
        }
    }
}

impl std::fmt::Display for CharacterUpdatePreflightError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::NotFound => f.write_str("Ai Character not found"),
            Self::InvalidField(field) => write!(f, "Invalid character update field: {field}"),
            Self::Database(err) => write!(f, "Failed to preflight character update: {err}"),
        }
    }
}

impl std::error::Error for CharacterUpdatePreflightError {}

impl From<sqlx::Error> for CharacterUpdatePreflightError {
    fn from(value: sqlx::Error) -> Self {
        Self::Database(value)
    }
}

fn validate_update_fields(fields: &[String]) -> Result<(), CharacterUpdatePreflightError> {
    for field in fields {
        if !CHARACTER_UPDATE_ALLOWED_FIELDS.contains(&field.as_str()) {
            return Err(CharacterUpdatePreflightError::InvalidField(field.clone()));
        }
    }
    Ok(())
}

fn materialize_character_update_preflight_response(
    request: &CharacterUpdatePreflightRequest,
) -> Result<CharacterUpdatePreflightResponse, CharacterUpdatePreflightError> {
    validate_update_fields(&request.update_fields)?;
    Ok(CharacterUpdatePreflightResponse {
        user_id: request.user_id,
        character_id: request.character_id,
        owned_character_exists: true,
        update_allowed: true,
        non_mutating: true,
        update_fields: request.update_fields.clone(),
        allowed_update_fields: CHARACTER_UPDATE_ALLOWED_FIELDS.to_vec(),
        permission_gate_sql: CHARACTER_UPDATE_PREFLIGHT_SELECT_SQL,
        update_contract: "Python keeps validate_template_bindings, validate_scheme_bindings, setattr, db.commit, db.refresh, and response materialization after this preflight.",
        stop_line: CHARACTER_UPDATE_PREFLIGHT_STOP_LINE,
    })
}

pub async fn preflight_character_update(
    pool: &PgPool,
    request: &CharacterUpdatePreflightRequest,
) -> Result<CharacterUpdatePreflightResponse, CharacterUpdatePreflightError> {
    validate_update_fields(&request.update_fields)?;
    let row = sqlx::query(CHARACTER_UPDATE_PREFLIGHT_SELECT_SQL)
        .bind(request.character_id)
        .bind(request.user_id)
        .fetch_one(pool)
        .await?;
    let owned_character_exists: bool = row.get("owned_character_exists");
    if !owned_character_exists {
        return Err(CharacterUpdatePreflightError::NotFound);
    }
    materialize_character_update_preflight_response(request)
}

#[cfg(test)]
mod tests {
    use super::{
        CHARACTER_UPDATE_ALLOWED_FIELDS, CHARACTER_UPDATE_PREFLIGHT_SELECT_SQL,
        CHARACTER_UPDATE_PREFLIGHT_STOP_LINE, CharacterUpdatePreflightError,
        CharacterUpdatePreflightRequest, materialize_character_update_preflight_response,
    };
    use uuid::Uuid;

    #[test]
    fn character_write_update_preflight_uses_non_mutating_owned_select_and_field_allowlist() {
        assert!(CHARACTER_UPDATE_PREFLIGHT_SELECT_SQL.starts_with("SELECT EXISTS"));
        assert!(CHARACTER_UPDATE_PREFLIGHT_SELECT_SQL.contains("ai_characters"));
        assert!(CHARACTER_UPDATE_PREFLIGHT_SELECT_SQL.contains("id = $1"));
        assert!(CHARACTER_UPDATE_PREFLIGHT_SELECT_SQL.contains("user_id = $2"));
        assert!(!CHARACTER_UPDATE_PREFLIGHT_SELECT_SQL.contains("UPDATE "));
        assert!(CHARACTER_UPDATE_ALLOWED_FIELDS.contains(&"memory_recall_config"));
        assert!(CHARACTER_UPDATE_ALLOWED_FIELDS.contains(&"prompt_template_id"));
        assert!(!CHARACTER_UPDATE_ALLOWED_FIELDS.contains(&"embedding_model"));
        assert!(
            CHARACTER_UPDATE_PREFLIGHT_STOP_LINE
                .contains("does not add a gateway PATCH exception beyond /memory-toggles")
        );
        assert!(CHARACTER_UPDATE_PREFLIGHT_STOP_LINE.contains("does not retire Python"));
    }

    #[test]
    fn character_write_update_preflight_response_keeps_stop_line_below_cutover() {
        let request = CharacterUpdatePreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000222")
                .expect("uuid should parse"),
            update_fields: vec!["name".to_string(), "memory_recall_config".to_string()],
        };
        let response =
            materialize_character_update_preflight_response(&request).expect("preflight response");

        assert!(response.owned_character_exists);
        assert!(response.update_allowed);
        assert!(response.non_mutating);
        assert_eq!(response.update_fields, request.update_fields);
        assert_eq!(
            response.permission_gate_sql,
            CHARACTER_UPDATE_PREFLIGHT_SELECT_SQL
        );
        assert!(response.update_contract.contains("Python keeps"));
        assert!(
            response
                .stop_line
                .contains("non-mutating internal prep only")
        );
        assert!(response.stop_line.contains("does not execute UPDATE"));
    }

    #[test]
    fn character_write_update_preflight_rejects_fields_outside_character_update() {
        let request = CharacterUpdatePreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000222")
                .expect("uuid should parse"),
            update_fields: vec!["embedding_model".to_string()],
        };
        let err = materialize_character_update_preflight_response(&request)
            .expect_err("embedding_model should stay create-only");
        assert!(matches!(
            err,
            CharacterUpdatePreflightError::InvalidField(field) if field == "embedding_model"
        ));
    }
}
