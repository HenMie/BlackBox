use serde::{Deserialize, Serialize};
use uuid::Uuid;

pub const CHARACTER_CREATE_PREFLIGHT_ROUTE: &str =
    "/_internal/characters/create-boundary/preflight";
pub const CHARACTER_CREATE_PREFLIGHT_STOP_LINE: &str = "Character CREATE preflight is non-mutating internal prep only: it validates the create-field allowlist and required name boundary, but it does not insert AICharacter rows, does not fill default schemes, does not validate template/scheme bindings, does not create auto-fill config side effects, does not add a gateway POST exception, does not cut over broad /api, and does not retire Python.";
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
        create_contract: "Python keeps fill_default_scheme_ids, validate_template_bindings, validate_scheme_bindings, AICharacter insert, db.commit, db.refresh, and auto-fill config side effects after this preflight.",
        stop_line: CHARACTER_CREATE_PREFLIGHT_STOP_LINE,
    })
}

#[cfg(test)]
mod tests {
    use super::{
        CHARACTER_CREATE_ALLOWED_FIELDS, CHARACTER_CREATE_PREFLIGHT_STOP_LINE,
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
        assert!(
            CHARACTER_CREATE_PREFLIGHT_STOP_LINE.contains("does not add a gateway POST exception")
        );
        assert!(CHARACTER_CREATE_PREFLIGHT_STOP_LINE.contains("does not retire Python"));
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
        assert!(response.create_contract.contains("Python keeps"));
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
