use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const CONVERSATION_CHAT_IMPORT_PREFLIGHT_ROUTE: &str =
    "/_internal/conversations/chat-import-boundary/preflight";
pub const CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) AS owned_conversation_exists";
pub const CONVERSATION_CHAT_IMPORT_MAX_SIZE_BYTES: i64 = 50 * 1024 * 1024;
pub const CONVERSATION_CHAT_IMPORT_ALLOWED_FORMATS: [&str; 2] = ["sillytavern", "lobehub"];
pub const CONVERSATION_CHAT_IMPORT_PREFLIGHT_STOP_LINE: &str = "Conversation chat-import preflight is non-mutating validation shared by the Rust public import handler and Python compatibility/reference path: it validates owned conversation, allowed import format, filename extension, and file size boundary, but it does not parse uploaded content, does not call parse_sillytavern or parse_lobehub, does not call merge_into_conversation, does not insert or update Message rows, does not rebuild parent chains or regen sibling parents, does not commit or refresh, does not transfer SSE/message send/regeneration ownership, does not cut over broad /api, and does not retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationChatImportPreflightRequest {
    pub user_id: Uuid,
    pub conversation_id: Uuid,
    pub import_format: String,
    pub filename: String,
    pub file_size_bytes: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ConversationChatImportPreflightResponse {
    pub user_id: Uuid,
    pub conversation_id: Uuid,
    pub import_format: String,
    pub filename: String,
    pub file_size_bytes: i64,
    pub max_import_size_bytes: i64,
    pub owned_conversation_exists: bool,
    pub import_allowed: bool,
    pub non_mutating: bool,
    pub allowed_formats: Vec<&'static str>,
    pub permission_gate_sql: &'static str,
    pub import_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug)]
pub enum ConversationChatImportPreflightError {
    ConversationNotFound,
    InvalidFormat(String),
    InvalidFilename {
        import_format: String,
        expected_extension: &'static str,
    },
    FileTooLarge,
    InvalidFileSize,
    Database(sqlx::Error),
}

impl ConversationChatImportPreflightError {
    pub fn public_message(&self) -> &'static str {
        match self {
            Self::ConversationNotFound => "Conversation not found",
            Self::InvalidFormat(_) => "Unsupported import format",
            Self::InvalidFilename { import_format, .. } if import_format == "sillytavern" => {
                "SillyTavern import requires a .jsonl file"
            }
            Self::InvalidFilename { import_format, .. } if import_format == "lobehub" => {
                "LobeHub import requires a .json file"
            }
            Self::InvalidFilename { .. } => "Invalid import filename",
            Self::FileTooLarge => "File too large. Maximum size is 50 MB",
            Self::InvalidFileSize => "Invalid import file size",
            Self::Database(_) => "Failed to preflight conversation chat import",
        }
    }
}

impl std::fmt::Display for ConversationChatImportPreflightError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::ConversationNotFound => f.write_str("Conversation not found"),
            Self::InvalidFormat(format) => write!(f, "Unsupported import format: {format}"),
            Self::InvalidFilename {
                import_format,
                expected_extension,
            } => write!(
                f,
                "Invalid {import_format} import filename: expected {expected_extension}"
            ),
            Self::FileTooLarge => f.write_str("File too large. Maximum size is 50 MB"),
            Self::InvalidFileSize => f.write_str("Invalid import file size"),
            Self::Database(err) => {
                write!(f, "Failed to preflight conversation chat import: {err}")
            }
        }
    }
}

impl std::error::Error for ConversationChatImportPreflightError {}

impl From<sqlx::Error> for ConversationChatImportPreflightError {
    fn from(value: sqlx::Error) -> Self {
        Self::Database(value)
    }
}

fn normalized_import_format(request: &ConversationChatImportPreflightRequest) -> String {
    request.import_format.trim().to_ascii_lowercase()
}

fn expected_extension(import_format: &str) -> Option<&'static str> {
    match import_format {
        "sillytavern" => Some(".jsonl"),
        "lobehub" => Some(".json"),
        _ => None,
    }
}

fn validate_chat_import_boundary(
    request: &ConversationChatImportPreflightRequest,
) -> Result<String, ConversationChatImportPreflightError> {
    if request.file_size_bytes < 0 {
        return Err(ConversationChatImportPreflightError::InvalidFileSize);
    }
    if request.file_size_bytes > CONVERSATION_CHAT_IMPORT_MAX_SIZE_BYTES {
        return Err(ConversationChatImportPreflightError::FileTooLarge);
    }

    let import_format = normalized_import_format(request);
    let extension = expected_extension(&import_format).ok_or_else(|| {
        ConversationChatImportPreflightError::InvalidFormat(import_format.clone())
    })?;
    if !request
        .filename
        .trim()
        .to_ascii_lowercase()
        .ends_with(extension)
    {
        return Err(ConversationChatImportPreflightError::InvalidFilename {
            import_format,
            expected_extension: extension,
        });
    }
    Ok(import_format)
}

fn materialize_conversation_chat_import_preflight_response(
    request: &ConversationChatImportPreflightRequest,
) -> Result<ConversationChatImportPreflightResponse, ConversationChatImportPreflightError> {
    let import_format = validate_chat_import_boundary(request)?;
    Ok(ConversationChatImportPreflightResponse {
        user_id: request.user_id,
        conversation_id: request.conversation_id,
        import_format,
        filename: request.filename.clone(),
        file_size_bytes: request.file_size_bytes,
        max_import_size_bytes: CONVERSATION_CHAT_IMPORT_MAX_SIZE_BYTES,
        owned_conversation_exists: true,
        import_allowed: true,
        non_mutating: true,
        allowed_formats: CONVERSATION_CHAT_IMPORT_ALLOWED_FORMATS.to_vec(),
        permission_gate_sql: CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL,
        import_contract: "Rust public import handler owns UploadFile multipart streaming, parse_sillytavern/parse_lobehub-compatible parsing, merge_into_conversation-compatible Message insert/update, parent-chain and regen-sibling parent repair, transaction commit, and ChatImportResponse materialization after this preflight; Python chat_import route code is compatibility/reference only; no mounted rollback target remains; SSE/message send/regeneration are Rust-owned only for the gateway-routed exceptions.",
        stop_line: CONVERSATION_CHAT_IMPORT_PREFLIGHT_STOP_LINE,
    })
}

pub async fn preflight_conversation_chat_import(
    pool: &PgPool,
    request: &ConversationChatImportPreflightRequest,
) -> Result<ConversationChatImportPreflightResponse, ConversationChatImportPreflightError> {
    validate_chat_import_boundary(request)?;
    let row = sqlx::query(CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL)
        .bind(request.conversation_id)
        .bind(request.user_id)
        .fetch_one(pool)
        .await?;
    let owned_conversation_exists: bool = row.get("owned_conversation_exists");
    if !owned_conversation_exists {
        return Err(ConversationChatImportPreflightError::ConversationNotFound);
    }
    materialize_conversation_chat_import_preflight_response(request)
}

#[cfg(test)]
mod tests {
    use super::{
        CONVERSATION_CHAT_IMPORT_ALLOWED_FORMATS, CONVERSATION_CHAT_IMPORT_MAX_SIZE_BYTES,
        CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL,
        CONVERSATION_CHAT_IMPORT_PREFLIGHT_STOP_LINE, ConversationChatImportPreflightError,
        ConversationChatImportPreflightRequest,
        materialize_conversation_chat_import_preflight_response,
    };
    use uuid::Uuid;

    fn request(import_format: &str, filename: &str) -> ConversationChatImportPreflightRequest {
        ConversationChatImportPreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            conversation_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            import_format: import_format.to_string(),
            filename: filename.to_string(),
            file_size_bytes: 1024,
        }
    }

    #[test]
    fn conversation_chat_import_preflight_uses_non_mutating_boundary_select() {
        assert!(CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL.starts_with("SELECT EXISTS"));
        assert!(CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL.contains("conversations"));
        assert!(CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL.contains("id = $1"));
        assert!(CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL.contains("user_id = $2"));
        assert!(!CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL.contains("INSERT"));
        assert!(!CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL.contains("UPDATE "));
        assert!(!CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL.contains("DELETE FROM"));
        assert_eq!(
            CONVERSATION_CHAT_IMPORT_ALLOWED_FORMATS,
            ["sillytavern", "lobehub"]
        );
        assert!(
            CONVERSATION_CHAT_IMPORT_PREFLIGHT_STOP_LINE
                .contains("does not call merge_into_conversation")
        );
        assert!(
            CONVERSATION_CHAT_IMPORT_PREFLIGHT_STOP_LINE
                .contains("does not transfer SSE/message send/regeneration ownership")
        );
        assert!(CONVERSATION_CHAT_IMPORT_PREFLIGHT_STOP_LINE.contains("does not retire Python"));
    }

    #[test]
    fn conversation_chat_import_preflight_response_keeps_stop_line_below_cutover() {
        let request = request("sillytavern", "chat.JSONL");
        let response = materialize_conversation_chat_import_preflight_response(&request)
            .expect("preflight response");

        assert!(response.owned_conversation_exists);
        assert!(response.import_allowed);
        assert!(response.non_mutating);
        assert_eq!(response.import_format, "sillytavern");
        assert_eq!(
            response.permission_gate_sql,
            CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL
        );
        assert_eq!(
            response.max_import_size_bytes,
            CONVERSATION_CHAT_IMPORT_MAX_SIZE_BYTES
        );
        assert!(
            response
                .import_contract
                .contains("Rust public import handler owns")
        );
        assert!(
            response
                .stop_line
                .contains("non-mutating validation shared")
        );
        assert!(
            response
                .stop_line
                .contains("does not parse uploaded content")
        );
        assert!(
            response
                .stop_line
                .contains("does not insert or update Message rows")
        );
        assert!(response.stop_line.contains("does not cut over broad /api"));
    }

    #[test]
    fn conversation_chat_import_preflight_rejects_wrong_extension() {
        let request = request("lobehub", "chat.jsonl");
        let err = materialize_conversation_chat_import_preflight_response(&request)
            .expect_err("lobehub should require json extension");
        assert!(matches!(
            err,
            ConversationChatImportPreflightError::InvalidFilename {
                import_format,
                expected_extension: ".json"
            } if import_format == "lobehub"
        ));
    }

    #[test]
    fn conversation_chat_import_preflight_rejects_unknown_format() {
        let request = request("unknown", "chat.json");
        let err = materialize_conversation_chat_import_preflight_response(&request)
            .expect_err("unknown format should stay rejected");
        assert!(matches!(
            err,
            ConversationChatImportPreflightError::InvalidFormat(format) if format == "unknown"
        ));
    }

    #[test]
    fn conversation_chat_import_preflight_rejects_oversized_file() {
        let mut request = request("sillytavern", "chat.jsonl");
        request.file_size_bytes = CONVERSATION_CHAT_IMPORT_MAX_SIZE_BYTES + 1;
        let err = materialize_conversation_chat_import_preflight_response(&request)
            .expect_err("oversized imports should stay rejected");
        assert!(matches!(
            err,
            ConversationChatImportPreflightError::FileTooLarge
        ));
    }
}
