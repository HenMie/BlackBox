use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PromptDefaultTemplateContract {
    pub scope: String,
    pub name: String,
    pub temperature: String,
    pub top_p: String,
    pub max_tokens: i32,
    pub block_count: i32,
    pub block_titles: Vec<String>,
    pub blocks_hash: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PromptDefaultSchemeContract {
    pub scope: String,
    pub name: String,
    pub template_scope: String,
    pub template_name: String,
    pub template_blocks_hash: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PromptDefaultScaffoldingContracts {
    pub templates: Vec<PromptDefaultTemplateContract>,
    pub schemes: Vec<PromptDefaultSchemeContract>,
}

pub fn prompt_default_scaffolding_contracts() -> PromptDefaultScaffoldingContracts {
    PromptDefaultScaffoldingContracts {
        templates: vec![
            PromptDefaultTemplateContract {
                scope: "chat".to_string(),
                name: "默认对话模板".to_string(),
                temperature: "0.85".to_string(),
                top_p: "0.95".to_string(),
                max_tokens: 65535,
                block_count: 5,
                block_titles: vec![
                    "核心人格与关系定位".to_string(),
                    "情感陪伴准则".to_string(),
                    "记忆与上下文".to_string(),
                    "回复风格".to_string(),
                    "当前输入".to_string(),
                ],
                blocks_hash: "b81b04877e6f4291535a01c7689059bd8c8541d9479a075f3ac65bf63020c9de"
                    .to_string(),
            },
            PromptDefaultTemplateContract {
                scope: "diary".to_string(),
                name: "默认日记模板".to_string(),
                temperature: "0.9".to_string(),
                top_p: "0.95".to_string(),
                max_tokens: 65535,
                block_count: 4,
                block_titles: vec![
                    "日记写作人格".to_string(),
                    "日记内容规范".to_string(),
                    "记忆注入".to_string(),
                    "格式与风格".to_string(),
                ],
                blocks_hash: "54c7a9cf93da11a4798b0b0aac4f022c0359417956973b13b9c75d47a3d3d03d"
                    .to_string(),
            },
            PromptDefaultTemplateContract {
                scope: "moment".to_string(),
                name: "默认动态模板".to_string(),
                temperature: "0.9".to_string(),
                top_p: "0.95".to_string(),
                max_tokens: 65535,
                block_count: 4,
                block_titles: vec![
                    "动态发布人格".to_string(),
                    "动态内容规范".to_string(),
                    "记忆注入".to_string(),
                    "格式与互动".to_string(),
                ],
                blocks_hash: "aecd57a5032361093a0caf804935ac6b9c31e23c0ff282702ee3838329994e43"
                    .to_string(),
            },
        ],
        schemes: vec![
            PromptDefaultSchemeContract {
                scope: "chat".to_string(),
                name: "默认对话方案".to_string(),
                template_scope: "chat".to_string(),
                template_name: "默认对话模板".to_string(),
                template_blocks_hash:
                    "b81b04877e6f4291535a01c7689059bd8c8541d9479a075f3ac65bf63020c9de"
                        .to_string(),
            },
            PromptDefaultSchemeContract {
                scope: "diary".to_string(),
                name: "默认日记方案".to_string(),
                template_scope: "diary".to_string(),
                template_name: "默认日记模板".to_string(),
                template_blocks_hash:
                    "54c7a9cf93da11a4798b0b0aac4f022c0359417956973b13b9c75d47a3d3d03d"
                        .to_string(),
            },
            PromptDefaultSchemeContract {
                scope: "moment".to_string(),
                name: "默认动态方案".to_string(),
                template_scope: "moment".to_string(),
                template_name: "默认动态模板".to_string(),
                template_blocks_hash:
                    "aecd57a5032361093a0caf804935ac6b9c31e23c0ff282702ee3838329994e43"
                        .to_string(),
            },
        ],
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use super::PromptDefaultScaffoldingContracts;
    use crate::prompt_default_scaffolding::prompt_default_scaffolding_contracts;

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn prompt_default_scaffolding_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("prompt_default_scaffolding_contracts.json"))
            .expect("fixture should exist");
        let contracts: PromptDefaultScaffoldingContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(prompt_default_scaffolding_contracts(), contracts);
    }
}
