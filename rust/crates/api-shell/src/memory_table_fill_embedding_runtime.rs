use async_trait::async_trait;
use blackbox_runtime_kernel::TokenUsageLedgerWrite;
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use thiserror::Error;
use uuid::Uuid;

use crate::memory_table_fill_apply_plan::memory_table_fill_embedding_text;

pub const MEMORY_TABLE_FILL_EMBEDDING_RUNTIME_STOP_LINE: &str = "Memory table-fill embedding runtime is Phase D replacement foundation only: it orchestrates repository-neutral embedding side effects for vectorized table-fill insert/update rows, including provider embedding calls through a gateway trait, embedding dimension lock, token_usage_ledger write, and embedding column update commands, but it does not register an Axum route, execute SQLx queries, use the live provider resolver, replace Python create_record/user_update_record embedding hooks, migrate table_fill/all memory rebuild runtime ownership, or retire Python.";

#[derive(Debug, Error, Clone, PartialEq, Eq)]
pub enum MemoryTableFillEmbeddingRuntimeError {
    #[error("embedding gateway error: {0}")]
    Gateway(String),
    #[error("repository error: {0}")]
    Repository(String),
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillEmbeddingRuntimeRequest {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub conversation_id: Option<Uuid>,
    #[serde(default)]
    pub candidates: Vec<MemoryTableFillEmbeddingCandidate>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillEmbeddingCandidate {
    pub index: usize,
    pub op: String,
    pub table: String,
    pub record_id: Option<Uuid>,
    #[serde(default)]
    pub typed_fields: Map<String, Value>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableFillEmbeddingGatewayRequest {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub conversation_id: Option<Uuid>,
    pub table: String,
    pub record_id: Uuid,
    pub text: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillEmbeddingGatewayResponse {
    pub provider: String,
    pub model: String,
    pub model_preset_id: Option<Uuid>,
    pub vector: Vec<f32>,
    pub prompt_tokens: u32,
    pub cache_write_prompt_tokens: u32,
    pub cache_read_prompt_tokens: u32,
    pub completion_tokens: u32,
    pub total_tokens: u32,
    pub estimated_cost: f64,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillEmbeddingWriteCommand {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub table: String,
    pub record_id: Uuid,
    pub embedding: Vec<f32>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableFillEmbeddingInstructionResult {
    pub index: usize,
    pub table: String,
    pub record_id: Option<Uuid>,
    pub status: String,
    pub embedding_dim: Option<usize>,
    pub token_usage_recorded: bool,
    pub embedding_written: bool,
    pub error: Option<String>,
    #[serde(default)]
    pub warnings: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableFillEmbeddingRuntimeResponse {
    pub results: Vec<MemoryTableFillEmbeddingInstructionResult>,
    pub runtime_owner: String,
    pub stop_line: String,
}

#[async_trait]
pub trait MemoryTableFillEmbeddingGateway: Send + Sync {
    async fn embed_text(
        &self,
        request: &MemoryTableFillEmbeddingGatewayRequest,
    ) -> Result<MemoryTableFillEmbeddingGatewayResponse, MemoryTableFillEmbeddingRuntimeError>;
}

#[async_trait]
pub trait MemoryTableFillEmbeddingRepository: Send + Sync {
    async fn validate_and_lock_embedding_dim(
        &self,
        character_id: Uuid,
        embedding_dim: usize,
        embedding_model: &str,
    ) -> Result<(), MemoryTableFillEmbeddingRuntimeError>;

    async fn write_token_usage(
        &self,
        usage: &TokenUsageLedgerWrite,
    ) -> Result<(), MemoryTableFillEmbeddingRuntimeError>;

    async fn write_record_embedding(
        &self,
        command: MemoryTableFillEmbeddingWriteCommand,
    ) -> Result<(), MemoryTableFillEmbeddingRuntimeError>;
}

pub async fn apply_memory_table_fill_embedding_side_effects<R, G>(
    repository: &R,
    gateway: &G,
    request: &MemoryTableFillEmbeddingRuntimeRequest,
) -> MemoryTableFillEmbeddingRuntimeResponse
where
    R: MemoryTableFillEmbeddingRepository,
    G: MemoryTableFillEmbeddingGateway + ?Sized,
{
    let mut results = Vec::with_capacity(request.candidates.len());

    for candidate in &request.candidates {
        results.push(
            apply_memory_table_fill_embedding_candidate(repository, gateway, request, candidate)
                .await,
        );
    }

    MemoryTableFillEmbeddingRuntimeResponse {
        results,
        runtime_owner:
            "rust repository-neutral embedding side-effect service; Python production owner remains"
                .to_string(),
        stop_line: MEMORY_TABLE_FILL_EMBEDDING_RUNTIME_STOP_LINE.to_string(),
    }
}

async fn apply_memory_table_fill_embedding_candidate<R, G>(
    repository: &R,
    gateway: &G,
    request: &MemoryTableFillEmbeddingRuntimeRequest,
    candidate: &MemoryTableFillEmbeddingCandidate,
) -> MemoryTableFillEmbeddingInstructionResult
where
    R: MemoryTableFillEmbeddingRepository,
    G: MemoryTableFillEmbeddingGateway + ?Sized,
{
    if !is_vectorized_table(&candidate.table) {
        return skipped(candidate, "table is not vectorized");
    }

    if !matches!(candidate.op.as_str(), "insert" | "update") {
        return skipped(candidate, "embedding is only required for insert/update");
    }

    let Some(record_id) = candidate.record_id else {
        return embedding_error(
            candidate,
            None,
            "record_id required for embedding update",
            vec![],
        );
    };

    let Some(text) = memory_table_fill_embedding_text(&candidate.table, &candidate.typed_fields)
    else {
        return skipped(candidate, "embedding text is empty");
    };

    let execution = match gateway
        .embed_text(&MemoryTableFillEmbeddingGatewayRequest {
            user_id: request.user_id,
            character_id: request.character_id,
            conversation_id: request.conversation_id,
            table: candidate.table.clone(),
            record_id,
            text,
        })
        .await
    {
        Ok(execution) => execution,
        Err(error) => {
            return embedding_error(candidate, Some(record_id), &error.to_string(), vec![]);
        }
    };

    let embedding_dim = execution.vector.len();
    if embedding_dim == 0 {
        return embedding_error(
            candidate,
            Some(record_id),
            "embedding response vector cannot be empty",
            vec![],
        );
    }

    if let Err(error) = repository
        .validate_and_lock_embedding_dim(request.character_id, embedding_dim, &execution.model)
        .await
    {
        return embedding_error(candidate, Some(record_id), &error.to_string(), vec![]);
    }

    let mut warnings = Vec::new();
    let usage = TokenUsageLedgerWrite {
        user_id: request.user_id,
        conversation_id: request.conversation_id,
        model_preset_id: execution.model_preset_id,
        provider: execution.provider.clone(),
        model: execution.model.clone(),
        task_type: "embedding".to_string(),
        prompt_tokens: execution.prompt_tokens,
        cache_write_prompt_tokens: execution.cache_write_prompt_tokens,
        cache_read_prompt_tokens: execution.cache_read_prompt_tokens,
        completion_tokens: execution.completion_tokens,
        total_tokens: execution.total_tokens,
        estimated_cost: execution.estimated_cost,
    };
    let token_usage_recorded = match repository.write_token_usage(&usage).await {
        Ok(()) => true,
        Err(error) => {
            warnings.push(format!("token usage recording failed: {error}"));
            false
        }
    };

    if let Err(error) = repository
        .write_record_embedding(MemoryTableFillEmbeddingWriteCommand {
            user_id: request.user_id,
            character_id: request.character_id,
            table: candidate.table.clone(),
            record_id,
            embedding: execution.vector,
        })
        .await
    {
        return embedding_error(candidate, Some(record_id), &error.to_string(), warnings);
    }

    MemoryTableFillEmbeddingInstructionResult {
        index: candidate.index,
        table: candidate.table.clone(),
        record_id: Some(record_id),
        status: "embedded".to_string(),
        embedding_dim: Some(embedding_dim),
        token_usage_recorded,
        embedding_written: true,
        error: None,
        warnings,
    }
}

fn skipped(
    candidate: &MemoryTableFillEmbeddingCandidate,
    reason: &str,
) -> MemoryTableFillEmbeddingInstructionResult {
    MemoryTableFillEmbeddingInstructionResult {
        index: candidate.index,
        table: candidate.table.clone(),
        record_id: candidate.record_id,
        status: "skipped".to_string(),
        embedding_dim: None,
        token_usage_recorded: false,
        embedding_written: false,
        error: Some(reason.to_string()),
        warnings: vec![],
    }
}

fn embedding_error(
    candidate: &MemoryTableFillEmbeddingCandidate,
    record_id: Option<Uuid>,
    error: &str,
    warnings: Vec<String>,
) -> MemoryTableFillEmbeddingInstructionResult {
    MemoryTableFillEmbeddingInstructionResult {
        index: candidate.index,
        table: candidate.table.clone(),
        record_id,
        status: "embedding_error".to_string(),
        embedding_dim: None,
        token_usage_recorded: false,
        embedding_written: false,
        error: Some(error.to_string()),
        warnings,
    }
}

fn is_vectorized_table(table: &str) -> bool {
    matches!(table, "characters" | "events" | "tasks")
}

#[cfg(test)]
mod tests {
    use super::{
        MEMORY_TABLE_FILL_EMBEDDING_RUNTIME_STOP_LINE, MemoryTableFillEmbeddingCandidate,
        MemoryTableFillEmbeddingGateway, MemoryTableFillEmbeddingGatewayRequest,
        MemoryTableFillEmbeddingGatewayResponse, MemoryTableFillEmbeddingRepository,
        MemoryTableFillEmbeddingRuntimeError, MemoryTableFillEmbeddingRuntimeRequest,
        MemoryTableFillEmbeddingWriteCommand, apply_memory_table_fill_embedding_side_effects,
    };
    use async_trait::async_trait;
    use blackbox_runtime_kernel::TokenUsageLedgerWrite;
    use serde_json::{Map, Value, json};
    use std::sync::{Arc, Mutex};
    use uuid::Uuid;

    #[derive(Clone)]
    struct StubGateway {
        calls: Arc<Mutex<Vec<String>>>,
        response:
            Result<MemoryTableFillEmbeddingGatewayResponse, MemoryTableFillEmbeddingRuntimeError>,
    }

    #[async_trait]
    impl MemoryTableFillEmbeddingGateway for StubGateway {
        async fn embed_text(
            &self,
            request: &MemoryTableFillEmbeddingGatewayRequest,
        ) -> Result<MemoryTableFillEmbeddingGatewayResponse, MemoryTableFillEmbeddingRuntimeError>
        {
            self.calls
                .lock()
                .unwrap()
                .push(format!("embed:{}:{}", request.table, request.text));
            self.response.clone()
        }
    }

    #[derive(Clone, Default)]
    struct StubRepository {
        calls: Arc<Mutex<Vec<String>>>,
        fail_token_usage: bool,
    }

    #[async_trait]
    impl MemoryTableFillEmbeddingRepository for StubRepository {
        async fn validate_and_lock_embedding_dim(
            &self,
            _character_id: Uuid,
            embedding_dim: usize,
            embedding_model: &str,
        ) -> Result<(), MemoryTableFillEmbeddingRuntimeError> {
            self.calls
                .lock()
                .unwrap()
                .push(format!("embedding_lock:{embedding_model}:{embedding_dim}"));
            Ok(())
        }

        async fn write_token_usage(
            &self,
            usage: &TokenUsageLedgerWrite,
        ) -> Result<(), MemoryTableFillEmbeddingRuntimeError> {
            self.calls.lock().unwrap().push(format!(
                "token_usage:{}:{}",
                usage.task_type, usage.total_tokens
            ));
            if self.fail_token_usage {
                return Err(MemoryTableFillEmbeddingRuntimeError::Repository(
                    "ledger unavailable".to_string(),
                ));
            }
            Ok(())
        }

        async fn write_record_embedding(
            &self,
            command: MemoryTableFillEmbeddingWriteCommand,
        ) -> Result<(), MemoryTableFillEmbeddingRuntimeError> {
            self.calls.lock().unwrap().push(format!(
                "embedding_write:{}:{}",
                command.table,
                command.embedding.len()
            ));
            Ok(())
        }
    }

    fn object(value: Value) -> Map<String, Value> {
        value.as_object().expect("fixture should be object").clone()
    }

    fn request(
        candidates: Vec<MemoryTableFillEmbeddingCandidate>,
    ) -> MemoryTableFillEmbeddingRuntimeRequest {
        MemoryTableFillEmbeddingRuntimeRequest {
            user_id: Uuid::from_u128(1),
            character_id: Uuid::from_u128(2),
            conversation_id: Some(Uuid::from_u128(3)),
            candidates,
        }
    }

    fn gateway(calls: Arc<Mutex<Vec<String>>>) -> StubGateway {
        StubGateway {
            calls,
            response: Ok(MemoryTableFillEmbeddingGatewayResponse {
                provider: "openai".to_string(),
                model: "text-embedding-3-small".to_string(),
                model_preset_id: Some(Uuid::from_u128(9)),
                vector: vec![0.1, 0.2, 0.3],
                prompt_tokens: 8,
                cache_write_prompt_tokens: 0,
                cache_read_prompt_tokens: 1,
                completion_tokens: 0,
                total_tokens: 8,
                estimated_cost: 0.00001,
            }),
        }
    }

    #[tokio::test]
    async fn embedding_runtime_calls_provider_locks_dim_records_usage_and_writes_column() {
        let gateway_calls = Arc::new(Mutex::new(Vec::new()));
        let repo = StubRepository::default();
        let response = apply_memory_table_fill_embedding_side_effects(
            &repo,
            &gateway(gateway_calls.clone()),
            &request(vec![MemoryTableFillEmbeddingCandidate {
                index: 0,
                op: "insert".to_string(),
                table: "tasks".to_string(),
                record_id: Some(Uuid::from_u128(10)),
                typed_fields: object(json!({"title": "Call Alice", "status": "pending"})),
            }]),
        )
        .await;

        assert_eq!(response.results[0].status, "embedded");
        assert_eq!(response.results[0].embedding_dim, Some(3));
        assert!(response.results[0].token_usage_recorded);
        assert!(response.results[0].embedding_written);
        assert_eq!(
            *gateway_calls.lock().unwrap(),
            vec!["embed:tasks:Call Alice pending".to_string()]
        );
        assert_eq!(
            *repo.calls.lock().unwrap(),
            vec![
                "embedding_lock:text-embedding-3-small:3".to_string(),
                "token_usage:embedding:8".to_string(),
                "embedding_write:tasks:3".to_string(),
            ]
        );
    }

    #[tokio::test]
    async fn embedding_runtime_skips_non_vectorized_delete_and_empty_text_without_provider_calls() {
        let gateway_calls = Arc::new(Mutex::new(Vec::new()));
        let repo = StubRepository::default();
        let response = apply_memory_table_fill_embedding_side_effects(
            &repo,
            &gateway(gateway_calls.clone()),
            &request(vec![
                MemoryTableFillEmbeddingCandidate {
                    index: 0,
                    op: "insert".to_string(),
                    table: "custom_notes".to_string(),
                    record_id: Some(Uuid::from_u128(11)),
                    typed_fields: Map::new(),
                },
                MemoryTableFillEmbeddingCandidate {
                    index: 1,
                    op: "delete".to_string(),
                    table: "tasks".to_string(),
                    record_id: Some(Uuid::from_u128(12)),
                    typed_fields: object(json!({"title": "Call Alice"})),
                },
                MemoryTableFillEmbeddingCandidate {
                    index: 2,
                    op: "update".to_string(),
                    table: "events".to_string(),
                    record_id: Some(Uuid::from_u128(13)),
                    typed_fields: object(json!({"title": "   ", "description": ""})),
                },
            ]),
        )
        .await;

        assert_eq!(
            response
                .results
                .iter()
                .map(|result| result.status.as_str())
                .collect::<Vec<_>>(),
            vec!["skipped", "skipped", "skipped"]
        );
        assert!(gateway_calls.lock().unwrap().is_empty());
        assert!(repo.calls.lock().unwrap().is_empty());
    }

    #[tokio::test]
    async fn embedding_runtime_keeps_provider_errors_non_fatal_to_apply_result() {
        let calls = Arc::new(Mutex::new(Vec::new()));
        let gateway = StubGateway {
            calls: calls.clone(),
            response: Err(MemoryTableFillEmbeddingRuntimeError::Gateway(
                "provider timeout".to_string(),
            )),
        };
        let repo = StubRepository::default();
        let response = apply_memory_table_fill_embedding_side_effects(
            &repo,
            &gateway,
            &request(vec![MemoryTableFillEmbeddingCandidate {
                index: 0,
                op: "update".to_string(),
                table: "characters".to_string(),
                record_id: Some(Uuid::from_u128(14)),
                typed_fields: object(json!({"name": "Ava", "description": "warm"})),
            }]),
        )
        .await;

        assert_eq!(response.results[0].status, "embedding_error");
        assert!(
            response.results[0]
                .error
                .as_ref()
                .expect("error should be present")
                .contains("provider timeout")
        );
        assert_eq!(
            *calls.lock().unwrap(),
            vec!["embed:characters:Ava warm".to_string()]
        );
        assert!(repo.calls.lock().unwrap().is_empty());
    }

    #[tokio::test]
    async fn embedding_runtime_usage_failure_warns_but_still_writes_embedding_column() {
        let gateway_calls = Arc::new(Mutex::new(Vec::new()));
        let repo = StubRepository {
            calls: Arc::new(Mutex::new(Vec::new())),
            fail_token_usage: true,
        };
        let response = apply_memory_table_fill_embedding_side_effects(
            &repo,
            &gateway(gateway_calls),
            &request(vec![MemoryTableFillEmbeddingCandidate {
                index: 0,
                op: "insert".to_string(),
                table: "tasks".to_string(),
                record_id: Some(Uuid::from_u128(15)),
                typed_fields: object(json!({"title": "Call Alice"})),
            }]),
        )
        .await;

        assert_eq!(response.results[0].status, "embedded");
        assert!(!response.results[0].token_usage_recorded);
        assert!(response.results[0].embedding_written);
        assert!(response.results[0].warnings[0].contains("ledger unavailable"));
        assert_eq!(
            *repo.calls.lock().unwrap(),
            vec![
                "embedding_lock:text-embedding-3-small:3".to_string(),
                "token_usage:embedding:8".to_string(),
                "embedding_write:tasks:3".to_string(),
            ]
        );
    }

    #[test]
    fn stop_line_keeps_embedding_runtime_foundation_non_claims_explicit() {
        assert!(
            MEMORY_TABLE_FILL_EMBEDDING_RUNTIME_STOP_LINE
                .contains("Phase D replacement foundation only")
        );
        assert!(MEMORY_TABLE_FILL_EMBEDDING_RUNTIME_STOP_LINE.contains("gateway trait"));
        assert!(MEMORY_TABLE_FILL_EMBEDDING_RUNTIME_STOP_LINE.contains("token_usage_ledger"));
        assert!(
            MEMORY_TABLE_FILL_EMBEDDING_RUNTIME_STOP_LINE
                .contains("does not register an Axum route")
        );
        assert!(
            MEMORY_TABLE_FILL_EMBEDDING_RUNTIME_STOP_LINE
                .contains("replace Python create_record/user_update_record embedding hooks")
        );
        assert!(MEMORY_TABLE_FILL_EMBEDDING_RUNTIME_STOP_LINE.contains("retire Python"));
    }
}
