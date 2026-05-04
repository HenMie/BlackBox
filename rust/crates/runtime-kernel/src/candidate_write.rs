use serde::{Deserialize, Serialize};
use uuid::Uuid;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CandidateWriteDomain {
    ChatMessageStream,
    TokenUsageLedger,
    MemoryWriteback,
    ExportArtifact,
    BackupArtifact,
    RestoreTrigger,
}

impl CandidateWriteDomain {
    pub const ALL: [Self; 6] = [
        Self::ChatMessageStream,
        Self::TokenUsageLedger,
        Self::MemoryWriteback,
        Self::ExportArtifact,
        Self::BackupArtifact,
        Self::RestoreTrigger,
    ];

    pub const fn as_str(self) -> &'static str {
        match self {
            Self::ChatMessageStream => "chat_message_stream",
            Self::TokenUsageLedger => "token_usage_ledger",
            Self::MemoryWriteback => "memory_writeback",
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
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryWritebackCommand {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub conversation_id: Uuid,
    pub user_profile_id: Option<Uuid>,
    pub message_ids: Vec<Uuid>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ChatStreamWritePlan {
    pub assistant_message_id: Uuid,
    pub token_usage: TokenUsageLedgerWrite,
    pub memory_writeback: Option<MemoryWritebackCommand>,
}

impl ChatStreamWritePlan {
    pub fn candidate_domains(&self) -> Vec<CandidateWriteDomain> {
        let mut domains = vec![
            CandidateWriteDomain::ChatMessageStream,
            CandidateWriteDomain::TokenUsageLedger,
        ];
        if self.memory_writeback.is_some() {
            domains.push(CandidateWriteDomain::MemoryWriteback);
        }
        domains
    }
}

#[cfg(test)]
mod tests {
    use uuid::uuid;

    use super::{
        CandidateWriteDomain, ChatStreamWritePlan, MemoryWritebackCommand, TokenUsageLedgerWrite,
    };

    fn sample_usage() -> TokenUsageLedgerWrite {
        TokenUsageLedgerWrite {
            user_id: uuid!("00000000-0000-0000-0000-000000000001"),
            conversation_id: Some(uuid!("00000000-0000-0000-0000-000000000002")),
            model_preset_id: Some(uuid!("00000000-0000-0000-0000-000000000008")),
            provider: "openai".to_string(),
            model: "gpt-5.4".to_string(),
            task_type: "main_chat".to_string(),
            prompt_tokens: 12,
            cache_write_prompt_tokens: 0,
            cache_read_prompt_tokens: 0,
            completion_tokens: 34,
            total_tokens: 46,
            estimated_cost: 0.42,
        }
    }

    #[test]
    fn candidate_domain_catalog_matches_current_repo_scope() {
        let actual = CandidateWriteDomain::ALL
            .into_iter()
            .map(CandidateWriteDomain::as_str)
            .collect::<Vec<_>>();
        assert_eq!(
            actual,
            vec![
                "chat_message_stream",
                "token_usage_ledger",
                "memory_writeback",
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
            memory_writeback: None,
        };

        assert_eq!(
            plan.candidate_domains(),
            vec![
                CandidateWriteDomain::ChatMessageStream,
                CandidateWriteDomain::TokenUsageLedger,
            ]
        );
    }

    #[test]
    fn write_plan_with_writeback_exposes_all_phase3_candidate_domains() {
        let plan = ChatStreamWritePlan {
            assistant_message_id: uuid!("00000000-0000-0000-0000-000000000003"),
            token_usage: sample_usage(),
            memory_writeback: Some(MemoryWritebackCommand {
                user_id: uuid!("00000000-0000-0000-0000-000000000001"),
                character_id: uuid!("00000000-0000-0000-0000-000000000004"),
                conversation_id: uuid!("00000000-0000-0000-0000-000000000002"),
                user_profile_id: Some(uuid!("00000000-0000-0000-0000-000000000005")),
                message_ids: vec![
                    uuid!("00000000-0000-0000-0000-000000000006"),
                    uuid!("00000000-0000-0000-0000-000000000007"),
                ],
            }),
        };

        assert_eq!(
            plan.candidate_domains(),
            vec![
                CandidateWriteDomain::ChatMessageStream,
                CandidateWriteDomain::TokenUsageLedger,
                CandidateWriteDomain::MemoryWriteback,
            ]
        );
    }
}
