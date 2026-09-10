use serde::{Deserialize, Serialize};
use uuid::Uuid;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum BackendRuntimeDomain {
    ChatMessageStream,
    TokenUsageLedger,
    ExportArtifact,
    BackupArtifact,
    RestoreTrigger,
}

impl BackendRuntimeDomain {
    pub const ALL: [Self; 5] = [
        Self::ChatMessageStream,
        Self::TokenUsageLedger,
        Self::ExportArtifact,
        Self::BackupArtifact,
        Self::RestoreTrigger,
    ];

    pub const fn as_str(self) -> &'static str {
        match self {
            Self::ChatMessageStream => "chat_message_stream",
            Self::TokenUsageLedger => "token_usage_ledger",
            Self::ExportArtifact => "export_artifact",
            Self::BackupArtifact => "backup_artifact",
            Self::RestoreTrigger => "restore_trigger",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct TokenUsageLedgerWrite {
    pub user_id: Uuid,
    pub conversation_id: Option<Uuid>,
    pub model_preset_id: Option<Uuid>,
    pub provider: String,
    pub model: String,
    pub task_type: String,
    pub prompt_tokens: u32,
    pub cache_write_prompt_tokens: u32,
    pub cache_read_prompt_tokens: u32,
    pub completion_tokens: u32,
    pub total_tokens: u32,
    pub estimated_cost: f64,
    pub effective_config: serde_json::Value,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ChatStreamWritePlan {
    pub assistant_message_id: Uuid,
    pub token_usage: TokenUsageLedgerWrite,
}

impl ChatStreamWritePlan {
    pub fn backend_domains(&self) -> Vec<BackendRuntimeDomain> {
        vec![
            BackendRuntimeDomain::ChatMessageStream,
            BackendRuntimeDomain::TokenUsageLedger,
        ]
    }
}

#[cfg(test)]
mod tests {
    use uuid::uuid;

    use super::{BackendRuntimeDomain, ChatStreamWritePlan, TokenUsageLedgerWrite};

    fn sample_usage() -> TokenUsageLedgerWrite {
        TokenUsageLedgerWrite {
            user_id: uuid!("00000000-0000-0000-0000-000000000001"),
            conversation_id: Some(uuid!("00000000-0000-0000-0000-000000000002")),
            model_preset_id: Some(uuid!("00000000-0000-0000-0000-000000000008")),
            provider: "openai".to_string(),
            model: "gpt-5.6-terra".to_string(),
            task_type: "main_chat".to_string(),
            prompt_tokens: 12,
            cache_write_prompt_tokens: 0,
            cache_read_prompt_tokens: 0,
            completion_tokens: 34,
            total_tokens: 46,
            estimated_cost: 0.42,
            effective_config: serde_json::json!({}),
        }
    }

    #[test]
    fn backend_domain_catalog_matches_current_repo_scope() {
        let actual = BackendRuntimeDomain::ALL
            .into_iter()
            .map(BackendRuntimeDomain::as_str)
            .collect::<Vec<_>>();
        assert_eq!(
            actual,
            vec![
                "chat_message_stream",
                "token_usage_ledger",
                "export_artifact",
                "backup_artifact",
                "restore_trigger",
            ]
        );
    }

    #[test]
    fn write_plan_without_writeback_stays_narrow() {
        let plan = ChatStreamWritePlan {
            assistant_message_id: uuid!("00000000-0000-0000-0000-000000000003"),
            token_usage: sample_usage(),
        };

        assert_eq!(
            plan.backend_domains(),
            vec![
                BackendRuntimeDomain::ChatMessageStream,
                BackendRuntimeDomain::TokenUsageLedger,
            ]
        );
    }
}
