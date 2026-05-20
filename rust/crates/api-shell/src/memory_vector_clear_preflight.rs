use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const MEMORY_VECTOR_CLEAR_PREFLIGHT_ROUTE: &str =
    "/_internal/memory/vectors/clear-boundary/preflight";
pub const MEMORY_VECTOR_CLEAR_PREFLIGHT_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM ai_characters WHERE id = $1 AND user_id = $2) AS owned_character_exists";
pub const MEMORY_VECTOR_CLEAR_PREFLIGHT_STOP_LINE: &str = "Memory vector clear preflight is non-mutating internal rollback/direct-service prep only: it validates the owned-character permission gate for legacy Python clear_character_vectors callers, but production gateway DELETE ownership is tracked by the Rust public clear_vectors handler and route-owner contracts; the preflight itself does not delete chat_memory_vectors, does not clear structured table embeddings, does not reset embedding_model/embedding_dim locks, does not write memory audit logs, does not cut over broad /api, and does not retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryVectorClearPreflightRequest {
    pub user_id: Uuid,
    pub character_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MemoryVectorClearPreflightResponse {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub owned_character_exists: bool,
    pub clear_allowed: bool,
    pub non_mutating: bool,
    pub permission_gate_sql: &'static str,
    pub clear_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug)]
pub enum MemoryVectorClearPreflightError {
    NotFound,
    Database(sqlx::Error),
}

impl MemoryVectorClearPreflightError {
    pub fn public_message(&self) -> &'static str {
        match self {
            Self::NotFound => "Ai Character not found",
            Self::Database(_) => "Failed to preflight memory vector clear",
        }
    }
}

impl std::fmt::Display for MemoryVectorClearPreflightError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::NotFound => f.write_str("Ai Character not found"),
            Self::Database(err) => write!(f, "Failed to preflight memory vector clear: {err}"),
        }
    }
}

impl std::error::Error for MemoryVectorClearPreflightError {}

impl From<sqlx::Error> for MemoryVectorClearPreflightError {
    fn from(value: sqlx::Error) -> Self {
        Self::Database(value)
    }
}

fn materialize_memory_vector_clear_preflight_response(
    request: &MemoryVectorClearPreflightRequest,
) -> MemoryVectorClearPreflightResponse {
    MemoryVectorClearPreflightResponse {
        user_id: request.user_id,
        character_id: request.character_id,
        owned_character_exists: true,
        clear_allowed: true,
        non_mutating: true,
        permission_gate_sql: MEMORY_VECTOR_CLEAR_PREFLIGHT_SELECT_SQL,
        clear_contract: "Python remains rollback/direct-service owner of clear_character_vectors deletes, structured embedding clears, embedding lock reset, db.commit, audit log write, and no-content response materialization when this preflight is called directly; production gateway DELETE ownership is Rust public clear_vectors.",
        stop_line: MEMORY_VECTOR_CLEAR_PREFLIGHT_STOP_LINE,
    }
}

pub async fn preflight_memory_vector_clear(
    pool: &PgPool,
    request: &MemoryVectorClearPreflightRequest,
) -> Result<MemoryVectorClearPreflightResponse, MemoryVectorClearPreflightError> {
    let row = sqlx::query(MEMORY_VECTOR_CLEAR_PREFLIGHT_SELECT_SQL)
        .bind(request.character_id)
        .bind(request.user_id)
        .fetch_one(pool)
        .await?;
    let owned_character_exists: bool = row.get("owned_character_exists");
    if !owned_character_exists {
        return Err(MemoryVectorClearPreflightError::NotFound);
    }
    Ok(materialize_memory_vector_clear_preflight_response(request))
}

#[cfg(test)]
mod tests {
    use super::{
        MEMORY_VECTOR_CLEAR_PREFLIGHT_SELECT_SQL, MEMORY_VECTOR_CLEAR_PREFLIGHT_STOP_LINE,
        MemoryVectorClearPreflightRequest, materialize_memory_vector_clear_preflight_response,
    };
    use uuid::Uuid;

    #[test]
    fn memory_vector_clear_preflight_uses_non_mutating_owned_character_select() {
        assert!(MEMORY_VECTOR_CLEAR_PREFLIGHT_SELECT_SQL.starts_with("SELECT EXISTS"));
        assert!(MEMORY_VECTOR_CLEAR_PREFLIGHT_SELECT_SQL.contains("ai_characters"));
        assert!(MEMORY_VECTOR_CLEAR_PREFLIGHT_SELECT_SQL.contains("id = $1"));
        assert!(MEMORY_VECTOR_CLEAR_PREFLIGHT_SELECT_SQL.contains("user_id = $2"));
        assert!(!MEMORY_VECTOR_CLEAR_PREFLIGHT_SELECT_SQL.contains("DELETE FROM"));
        assert!(!MEMORY_VECTOR_CLEAR_PREFLIGHT_SELECT_SQL.contains("UPDATE "));
        assert!(
            MEMORY_VECTOR_CLEAR_PREFLIGHT_STOP_LINE.contains("does not delete chat_memory_vectors")
        );
        assert!(
            MEMORY_VECTOR_CLEAR_PREFLIGHT_STOP_LINE
                .contains("does not clear structured table embeddings")
        );
        assert!(
            MEMORY_VECTOR_CLEAR_PREFLIGHT_STOP_LINE
                .contains("does not reset embedding_model/embedding_dim locks")
        );
        assert!(
            MEMORY_VECTOR_CLEAR_PREFLIGHT_STOP_LINE.contains("does not write memory audit logs")
        );
        assert!(
            MEMORY_VECTOR_CLEAR_PREFLIGHT_STOP_LINE
                .contains("production gateway DELETE ownership is tracked")
        );
    }

    #[test]
    fn memory_vector_clear_preflight_response_keeps_python_clear_owner() {
        let request = MemoryVectorClearPreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000222")
                .expect("uuid should parse"),
        };
        let response = materialize_memory_vector_clear_preflight_response(&request);

        assert!(response.owned_character_exists);
        assert!(response.clear_allowed);
        assert!(response.non_mutating);
        assert_eq!(
            response.permission_gate_sql,
            MEMORY_VECTOR_CLEAR_PREFLIGHT_SELECT_SQL
        );
        assert!(
            response
                .clear_contract
                .contains("Python remains rollback/direct-service owner")
        );
        assert!(
            response
                .clear_contract
                .contains("production gateway DELETE ownership is Rust public clear_vectors")
        );
        assert!(
            response
                .stop_line
                .contains("non-mutating internal rollback/direct-service prep only")
        );
    }
}
