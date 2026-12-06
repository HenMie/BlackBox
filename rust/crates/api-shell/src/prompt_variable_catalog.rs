use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, utoipa::ToSchema)]
pub struct PromptVariableParameterContract {
    pub name: String,
    pub r#type: String,
    pub default: String,
    pub description_key: String,
    pub min_value: Option<i32>,
    pub max_value: Option<i32>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, utoipa::ToSchema)]
pub struct PromptVariableContract {
    pub key: String,
    pub full_key: String,
    pub description_key: String,
    pub scopes: Vec<String>,
    pub parameters: Option<Vec<PromptVariableParameterContract>>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, utoipa::ToSchema)]
pub struct PromptVariableNamespaceContract {
    pub namespace: String,
    pub description_key: String,
    pub variables: Vec<PromptVariableContract>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, utoipa::ToSchema)]
pub struct PromptVariableCatalogContracts {
    pub namespaces: Vec<PromptVariableNamespaceContract>,
}

pub fn prompt_variable_catalog_contracts() -> PromptVariableCatalogContracts {
    let unified_scopes = vec![
        "chat".to_string(),
        "diary".to_string(),
        "moment".to_string(),
    ];

    PromptVariableCatalogContracts {
        namespaces: vec![
            PromptVariableNamespaceContract {
                namespace: "system".to_string(),
                description_key: "variables.ns.system".to_string(),
                variables: vec![
                    PromptVariableContract {
                        key: "date".to_string(),
                        full_key: "system.date".to_string(),
                        description_key: "variables.system.date".to_string(),
                        scopes: unified_scopes.clone(),
                        parameters: None,
                    },
                    PromptVariableContract {
                        key: "time".to_string(),
                        full_key: "system.time".to_string(),
                        description_key: "variables.system.time".to_string(),
                        scopes: unified_scopes.clone(),
                        parameters: None,
                    },
                    PromptVariableContract {
                        key: "timezone".to_string(),
                        full_key: "system.timezone".to_string(),
                        description_key: "variables.system.timezone".to_string(),
                        scopes: unified_scopes.clone(),
                        parameters: None,
                    },
                    PromptVariableContract {
                        key: "character_name".to_string(),
                        full_key: "system.character_name".to_string(),
                        description_key: "variables.system.characterName".to_string(),
                        scopes: unified_scopes.clone(),
                        parameters: None,
                    },
                ],
            },
            PromptVariableNamespaceContract {
                namespace: "user".to_string(),
                description_key: "variables.ns.user".to_string(),
                variables: vec![
                    PromptVariableContract {
                        key: "username".to_string(),
                        full_key: "user.username".to_string(),
                        description_key: "variables.user.username".to_string(),
                        scopes: unified_scopes.clone(),
                        parameters: None,
                    },
                    PromptVariableContract {
                        key: "persona".to_string(),
                        full_key: "user.persona".to_string(),
                        description_key: "variables.user.persona".to_string(),
                        scopes: unified_scopes.clone(),
                        parameters: None,
                    },
                    PromptVariableContract {
                        key: "signature".to_string(),
                        full_key: "user.signature".to_string(),
                        description_key: "variables.user.signature".to_string(),
                        scopes: unified_scopes.clone(),
                        parameters: None,
                    },
                    PromptVariableContract {
                        key: "birthday".to_string(),
                        full_key: "user.birthday".to_string(),
                        description_key: "variables.user.birthday".to_string(),
                        scopes: unified_scopes.clone(),
                        parameters: None,
                    },
                ],
            },
            PromptVariableNamespaceContract {
                namespace: "api".to_string(),
                description_key: "variables.ns.api".to_string(),
                variables: vec![
                    PromptVariableContract {
                        key: "model".to_string(),
                        full_key: "api.model".to_string(),
                        description_key: "variables.api.model".to_string(),
                        scopes: unified_scopes.clone(),
                        parameters: None,
                    },
                    PromptVariableContract {
                        key: "provider".to_string(),
                        full_key: "api.provider".to_string(),
                        description_key: "variables.api.provider".to_string(),
                        scopes: unified_scopes.clone(),
                        parameters: None,
                    },
                ],
            },
            PromptVariableNamespaceContract {
                namespace: "memory".to_string(),
                description_key: "variables.ns.memory".to_string(),
                variables: vec![
                    PromptVariableContract {
                        key: "structured_hits".to_string(),
                        full_key: "memory.structured_hits".to_string(),
                        description_key: "variables.memory.structuredHits".to_string(),
                        scopes: unified_scopes.clone(),
                        parameters: None,
                    },
                    PromptVariableContract {
                        key: "chat_hits".to_string(),
                        full_key: "memory.chat_hits".to_string(),
                        description_key: "variables.memory.chatHits".to_string(),
                        scopes: unified_scopes.clone(),
                        parameters: None,
                    },
                ],
            },
            PromptVariableNamespaceContract {
                namespace: "chat".to_string(),
                description_key: "variables.ns.chat".to_string(),
                variables: vec![
                    PromptVariableContract {
                        key: "recent_messages".to_string(),
                        full_key: "chat.recent_messages".to_string(),
                        description_key: "variables.chat.recentMessages".to_string(),
                        scopes: unified_scopes.clone(),
                        parameters: Some(vec![PromptVariableParameterContract {
                            name: "count".to_string(),
                            r#type: "int".to_string(),
                            default: "10".to_string(),
                            description_key: "variables.params.count".to_string(),
                            min_value: Some(1),
                            max_value: Some(100),
                        }]),
                    },
                    PromptVariableContract {
                        key: "current_input".to_string(),
                        full_key: "chat.current_input".to_string(),
                        description_key: "variables.chat.currentInput".to_string(),
                        scopes: unified_scopes.clone(),
                        parameters: None,
                    },
                    PromptVariableContract {
                        key: "recent_summary".to_string(),
                        full_key: "chat.recent_summary".to_string(),
                        description_key: "variables.chat.recentSummary".to_string(),
                        scopes: unified_scopes.clone(),
                        parameters: None,
                    },
                ],
            },
            PromptVariableNamespaceContract {
                namespace: "calendar".to_string(),
                description_key: "variables.ns.calendar".to_string(),
                variables: vec![
                    PromptVariableContract {
                        key: "today_anniversaries".to_string(),
                        full_key: "calendar.today_anniversaries".to_string(),
                        description_key: "variables.calendar.todayAnniversaries".to_string(),
                        scopes: unified_scopes.clone(),
                        parameters: None,
                    },
                    PromptVariableContract {
                        key: "upcoming_anniversaries".to_string(),
                        full_key: "calendar.upcoming_anniversaries".to_string(),
                        description_key: "variables.calendar.upcomingAnniversaries".to_string(),
                        scopes: unified_scopes,
                        parameters: None,
                    },
                ],
            },
        ],
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use super::PromptVariableCatalogContracts;
    use crate::prompt_variable_catalog::prompt_variable_catalog_contracts;

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../fixtures")
            .join(file_name)
    }

    #[test]
    fn prompt_variable_catalog_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("prompt_variable_catalog_contracts.json"))
            .expect("fixture should exist");
        let contracts: PromptVariableCatalogContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(prompt_variable_catalog_contracts(), contracts);
    }
}
