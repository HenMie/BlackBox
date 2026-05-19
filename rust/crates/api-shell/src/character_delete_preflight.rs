use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const CHARACTER_DELETE_PREFLIGHT_ROUTE: &str =
    "/_internal/characters/delete-boundary/preflight";
pub const CHARACTER_DELETE_PREFLIGHT_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM ai_characters WHERE id = $1 AND user_id = $2) AS owned_character_exists";
pub const CHARACTER_DELETE_MUTATION_SQL_SHAPE: &str =
    "DELETE FROM ai_characters WHERE id = $1 AND user_id = $2";
pub const CHARACTER_DELETE_PREFLIGHT_STOP_LINE: &str = "Character DELETE preflight is non-mutating internal prep only: it validates the owned-character permission gate and records the bounded DELETE/cascade contract, but it does not execute DELETE, does not issue downstream cleanup deletes, does not add a gateway DELETE exception, does not transfer character create/update ownership, does not cut over broad /api, and does not retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CharacterDeletePreflightRequest {
    pub user_id: Uuid,
    pub character_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct CharacterDeletePreflightResponse {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub owned_character_exists: bool,
    pub delete_allowed: bool,
    pub non_mutating: bool,
    pub permission_gate_sql: &'static str,
    pub delete_sql_shape: &'static str,
    pub cascade_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug)]
pub enum CharacterDeletePreflightError {
    NotFound,
    Database(sqlx::Error),
}

impl CharacterDeletePreflightError {
    pub fn public_message(&self) -> &'static str {
        match self {
            Self::NotFound => "Ai Character not found",
            Self::Database(_) => "Failed to preflight character delete",
        }
    }
}

impl std::fmt::Display for CharacterDeletePreflightError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::NotFound => f.write_str("Ai Character not found"),
            Self::Database(err) => write!(f, "Failed to preflight character delete: {err}"),
        }
    }
}

impl std::error::Error for CharacterDeletePreflightError {}

impl From<sqlx::Error> for CharacterDeletePreflightError {
    fn from(value: sqlx::Error) -> Self {
        Self::Database(value)
    }
}

fn materialize_character_delete_preflight_response(
    request: &CharacterDeletePreflightRequest,
) -> CharacterDeletePreflightResponse {
    CharacterDeletePreflightResponse {
        user_id: request.user_id,
        character_id: request.character_id,
        owned_character_exists: true,
        delete_allowed: true,
        non_mutating: true,
        permission_gate_sql: CHARACTER_DELETE_PREFLIGHT_SELECT_SQL,
        delete_sql_shape: CHARACTER_DELETE_MUTATION_SQL_SHAPE,
        cascade_contract: "DB-level ondelete=CASCADE remains the downstream cleanup contract; the helper must not issue prompt/conversation/memory/social/calendar/vector/autofill deletes itself.",
        stop_line: CHARACTER_DELETE_PREFLIGHT_STOP_LINE,
    }
}

pub async fn preflight_character_delete(
    pool: &PgPool,
    request: &CharacterDeletePreflightRequest,
) -> Result<CharacterDeletePreflightResponse, CharacterDeletePreflightError> {
    let row = sqlx::query(CHARACTER_DELETE_PREFLIGHT_SELECT_SQL)
        .bind(request.character_id)
        .bind(request.user_id)
        .fetch_one(pool)
        .await?;
    let owned_character_exists: bool = row.get("owned_character_exists");
    if !owned_character_exists {
        return Err(CharacterDeletePreflightError::NotFound);
    }
    Ok(materialize_character_delete_preflight_response(request))
}

#[cfg(test)]
mod tests {
    use super::{
        CHARACTER_DELETE_MUTATION_SQL_SHAPE, CHARACTER_DELETE_PREFLIGHT_SELECT_SQL,
        CHARACTER_DELETE_PREFLIGHT_STOP_LINE, CharacterDeletePreflightRequest,
        materialize_character_delete_preflight_response,
    };
    use uuid::Uuid;

    #[test]
    fn character_conversation_delete_preflight_uses_non_mutating_owned_select() {
        assert!(CHARACTER_DELETE_PREFLIGHT_SELECT_SQL.starts_with("SELECT EXISTS"));
        assert!(CHARACTER_DELETE_PREFLIGHT_SELECT_SQL.contains("ai_characters"));
        assert!(CHARACTER_DELETE_PREFLIGHT_SELECT_SQL.contains("id = $1"));
        assert!(CHARACTER_DELETE_PREFLIGHT_SELECT_SQL.contains("user_id = $2"));
        assert!(!CHARACTER_DELETE_PREFLIGHT_SELECT_SQL.contains("DELETE FROM"));
        assert!(CHARACTER_DELETE_MUTATION_SQL_SHAPE.starts_with("DELETE FROM"));
        assert!(CHARACTER_DELETE_MUTATION_SQL_SHAPE.contains("ai_characters"));
        assert!(CHARACTER_DELETE_MUTATION_SQL_SHAPE.contains("id = $1"));
        assert!(CHARACTER_DELETE_MUTATION_SQL_SHAPE.contains("user_id = $2"));
    }

    #[test]
    fn character_conversation_delete_preflight_response_keeps_stop_line_below_cutover() {
        let request = CharacterDeletePreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000222")
                .expect("uuid should parse"),
        };
        let response = materialize_character_delete_preflight_response(&request);

        assert!(response.owned_character_exists);
        assert!(response.delete_allowed);
        assert!(response.non_mutating);
        assert_eq!(
            response.permission_gate_sql,
            CHARACTER_DELETE_PREFLIGHT_SELECT_SQL
        );
        assert_eq!(
            response.delete_sql_shape,
            CHARACTER_DELETE_MUTATION_SQL_SHAPE
        );
        assert!(
            response
                .cascade_contract
                .contains("DB-level ondelete=CASCADE")
        );
        assert!(
            response
                .stop_line
                .contains("non-mutating internal prep only")
        );
        assert!(response.stop_line.contains("does not execute DELETE"));
        assert!(
            response
                .stop_line
                .contains("does not add a gateway DELETE exception")
        );
        assert!(CHARACTER_DELETE_PREFLIGHT_STOP_LINE.contains("does not retire Python"));
    }
}
