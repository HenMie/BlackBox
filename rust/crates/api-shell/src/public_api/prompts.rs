use axum::{Json, extract::Query};
use serde::Deserialize;

use super::middleware::AuthUser;
use crate::{PromptVariableCatalogContracts, prompt_variable_catalog_contracts};

#[derive(Debug, Deserialize, Default)]
pub struct PromptVariablesQuery {
    pub scope: Option<String>,
}

pub async fn list_variables(
    Query(query): Query<PromptVariablesQuery>,
    _user: AuthUser,
) -> Json<PromptVariableCatalogContracts> {
    // Python accepts `scope` for backwards compatibility but returns the unified
    // catalog for every scope. Keep the same no-op behavior in this unmounted
    // prep handler so it can be route-mounted only after owner-transfer gates.
    let _ = query.scope;
    Json(prompt_variable_catalog_contracts())
}

#[cfg(test)]
mod tests {
    use axum::{Json, extract::Query};
    use chrono::Utc;
    use uuid::Uuid;

    use super::{PromptVariablesQuery, list_variables};
    use crate::{prompt_variable_catalog_contracts, public_api::middleware::AuthUser};

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000003011").expect("uuid should parse"),
            email: "prompts@example.com".to_string(),
            username: "prompts".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: serde_json::json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    #[tokio::test]
    async fn prompt_variables_public_handler_prep_returns_shared_catalog() {
        let Json(response) =
            list_variables(Query(PromptVariablesQuery::default()), sample_user()).await;

        assert_eq!(response, prompt_variable_catalog_contracts());
        assert_eq!(response.namespaces[0].namespace, "system");
        assert_eq!(
            response.namespaces[4].variables[0].full_key,
            "chat.recent_messages"
        );
    }

    #[tokio::test]
    async fn prompt_variables_public_handler_prep_ignores_legacy_scope_like_python() {
        let Json(response) = list_variables(
            Query(PromptVariablesQuery {
                scope: Some("chat".to_string()),
            }),
            sample_user(),
        )
        .await;

        assert_eq!(response, prompt_variable_catalog_contracts());
        assert!(
            response
                .namespaces
                .iter()
                .flat_map(|namespace| &namespace.variables)
                .all(|variable| variable.scopes == ["chat", "diary", "moment"])
        );
    }
}
