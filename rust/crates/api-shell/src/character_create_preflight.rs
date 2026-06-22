use serde::{Deserialize, Serialize};
use uuid::Uuid;

pub const CHARACTER_CREATE_PREFLIGHT_ROUTE: &str =
    "/_internal/characters/create-boundary/preflight";
pub const CHARACTER_CREATE_PREFLIGHT_STOP_LINE: &str = "Character CREATE preflight is non-mutating internal prep only: it validates the create-field allowlist and required name boundary before Rust public create, but it does not insert AICharacter rows by itself, does not cut over memory-write side effects beyond character row/default auto-fill config setup, does not cut over broad /api, and does not retire Python.";
pub const CHARACTER_CREATE_ALLOWED_FIELDS: [&str; 16] = [
    "name",
    "avatar_url",
    "embedding_model",
    "embedding_dim",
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
pub const CHARACTER_CREATE_REQUIRED_FIELDS: [&str; 1] = ["name"];
pub const CHARACTER_CREATE_PYTHON_SIDE_EFFECTS_REMAINING: [&str; 7] = [
    "ensure_default_prompt_templates(db, user.id)",
    "ensure_default_prompt_schemes(pool, user.id)",
    "fill_default_scheme_ids(db, user.id, create_data)",
    "validate_template_bindings(db, user.id, create_data)",
    "validate_scheme_bindings(db, user.id, create_data)",
    "AICharacter insert plus db.commit() and db.refresh(character)",
    "ensure_default_fill_scheme, ensure_default_scheme, and upsert_auto_fill_config after create",
];
pub const CHARACTER_CREATE_RUST_PREFLIGHT_SCOPE: [&str; 4] = [
    "non-mutating create-field allowlist",
    "required name boundary",
    "candidate diary_auto_rule/moment_auto_rule default payload only",
    "candidate memory_recall_config normalization only",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CharacterCreatePreflightRequest {
    pub user_id: Uuid,
    pub create_fields: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct CharacterCreatePreflightResponse {
    pub user_id: Uuid,
    pub create_allowed: bool,
    pub non_mutating: bool,
    pub create_fields: Vec<String>,
    pub allowed_create_fields: Vec<&'static str>,
    pub required_fields: Vec<&'static str>,
    pub rust_preflight_scope: Vec<&'static str>,
    pub python_side_effects_remaining: Vec<&'static str>,
    pub create_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug)]
pub enum CharacterCreatePreflightError {
    MissingRequiredField(String),
    InvalidField(String),
}

impl CharacterCreatePreflightError {
    pub fn public_message(&self) -> &'static str {
        match self {
            Self::MissingRequiredField(_) => "Missing required character create field",
            Self::InvalidField(_) => "Invalid character create field",
        }
    }
}

impl std::fmt::Display for CharacterCreatePreflightError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::MissingRequiredField(field) => {
                write!(f, "Missing required character create field: {field}")
            }
            Self::InvalidField(field) => write!(f, "Invalid character create field: {field}"),
        }
    }
}

impl std::error::Error for CharacterCreatePreflightError {}

fn validate_create_fields(fields: &[String]) -> Result<(), CharacterCreatePreflightError> {
    for required_field in CHARACTER_CREATE_REQUIRED_FIELDS {
        if !fields.iter().any(|field| field == required_field) {
            return Err(CharacterCreatePreflightError::MissingRequiredField(
                required_field.to_string(),
            ));
        }
    }
    for field in fields {
        if !CHARACTER_CREATE_ALLOWED_FIELDS.contains(&field.as_str()) {
            return Err(CharacterCreatePreflightError::InvalidField(field.clone()));
        }
    }
    Ok(())
}

pub fn preflight_character_create(
    request: &CharacterCreatePreflightRequest,
) -> Result<CharacterCreatePreflightResponse, CharacterCreatePreflightError> {
    validate_create_fields(&request.create_fields)?;
    Ok(CharacterCreatePreflightResponse {
        user_id: request.user_id,
        create_allowed: true,
        non_mutating: true,
        create_fields: request.create_fields.clone(),
        allowed_create_fields: CHARACTER_CREATE_ALLOWED_FIELDS.to_vec(),
        required_fields: CHARACTER_CREATE_REQUIRED_FIELDS.to_vec(),
        rust_preflight_scope: CHARACTER_CREATE_RUST_PREFLIGHT_SCOPE.to_vec(),
        python_side_effects_remaining: CHARACTER_CREATE_PYTHON_SIDE_EFFECTS_REMAINING.to_vec(),
        create_contract: "Rust public create keeps default prompt templates/schemes, fill_default_scheme_ids, validate_template_bindings, validate_scheme_bindings, AICharacter insert, response materialization, and best-effort auto-fill config setup after this preflight.",
        stop_line: CHARACTER_CREATE_PREFLIGHT_STOP_LINE,
    })
}

#[cfg(test)]
mod tests {
    use super::{
        CHARACTER_CREATE_ALLOWED_FIELDS, CHARACTER_CREATE_PREFLIGHT_STOP_LINE,
        CHARACTER_CREATE_PYTHON_SIDE_EFFECTS_REMAINING, CHARACTER_CREATE_RUST_PREFLIGHT_SCOPE,
        CharacterCreatePreflightError, CharacterCreatePreflightRequest, preflight_character_create,
    };
    use uuid::Uuid;

    #[test]
    fn character_write_create_preflight_uses_non_mutating_create_field_allowlist() {
        assert!(CHARACTER_CREATE_ALLOWED_FIELDS.contains(&"name"));
        assert!(CHARACTER_CREATE_ALLOWED_FIELDS.contains(&"embedding_model"));
        assert!(CHARACTER_CREATE_ALLOWED_FIELDS.contains(&"embedding_dim"));
        assert!(CHARACTER_CREATE_ALLOWED_FIELDS.contains(&"memory_recall_config"));
        assert!(!CHARACTER_CREATE_ALLOWED_FIELDS.contains(&"is_default"));
        assert!(CHARACTER_CREATE_PREFLIGHT_STOP_LINE.contains("does not insert AICharacter rows"));
        assert!(CHARACTER_CREATE_PREFLIGHT_STOP_LINE.contains("before Rust public create"));
        assert!(CHARACTER_CREATE_PREFLIGHT_STOP_LINE.contains("does not retire Python"));
        assert!(
            CHARACTER_CREATE_PYTHON_SIDE_EFFECTS_REMAINING
                .contains(&"ensure_default_prompt_templates(db, user.id)")
        );
        assert!(
            CHARACTER_CREATE_PYTHON_SIDE_EFFECTS_REMAINING
                .contains(&"fill_default_scheme_ids(db, user.id, create_data)")
        );
        assert!(CHARACTER_CREATE_RUST_PREFLIGHT_SCOPE.contains(&"required name boundary"));
    }

    #[test]
    fn character_write_create_preflight_response_keeps_stop_line_below_cutover() {
        let request = CharacterCreatePreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            create_fields: vec![
                "name".to_string(),
                "embedding_model".to_string(),
                "memory_recall_config".to_string(),
            ],
        };
        let response = preflight_character_create(&request).expect("preflight response");

        assert!(response.create_allowed);
        assert!(response.non_mutating);
        assert_eq!(response.create_fields, request.create_fields);
        assert_eq!(response.required_fields, vec!["name"]);
        assert!(
            response
                .rust_preflight_scope
                .contains(&"non-mutating create-field allowlist")
        );
        assert!(
            response
                .python_side_effects_remaining
                .contains(&"ensure_default_prompt_schemes(pool, user.id)")
        );
        assert!(
            response
                .python_side_effects_remaining
                .contains(&"AICharacter insert plus db.commit() and db.refresh(character)")
        );
        assert!(
            response
                .create_contract
                .contains("Rust public create keeps")
        );
        assert!(
            response
                .stop_line
                .contains("non-mutating internal prep only")
        );
    }

    #[test]
    fn character_write_create_preflight_rejects_fields_outside_character_create() {
        let request = CharacterCreatePreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            create_fields: vec!["name".to_string(), "is_default".to_string()],
        };
        let err =
            preflight_character_create(&request).expect_err("is_default should stay internal");
        assert!(matches!(
            err,
            CharacterCreatePreflightError::InvalidField(field) if field == "is_default"
        ));
    }

    #[test]
    fn character_write_create_preflight_requires_name_boundary() {
        let request = CharacterCreatePreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            create_fields: vec!["memory_recall_config".to_string()],
        };
        let err = preflight_character_create(&request).expect_err("name should be required");
        assert!(matches!(
            err,
            CharacterCreatePreflightError::MissingRequiredField(field) if field == "name"
        ));
    }
}
