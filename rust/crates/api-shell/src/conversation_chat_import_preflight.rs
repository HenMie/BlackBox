use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) AS owned_conversation_exists";
pub const CONVERSATION_CHAT_IMPORT_MAX_SIZE_BYTES: i64 = 50 * 1024 * 1024;
pub const CONVERSATION_CHAT_IMPORT_ALLOWED_FORMATS: [&str; 2] = ["sillytavern", "lobehub"];
pub const CONVERSATION_CHAT_IMPORT_PREFLIGHT_STOP_LINE: &str = "Conversation chat-import preflight is non-mutating validation used by the Rust public import handler: it validates owned conversation, allowed import format, filename extension, and file size boundary, but it does not parse uploaded content, does not call parse_sillytavern or parse_lobehub, does not call merge_into_conversation, does not insert or update chat messages, does not rebuild parent chains, and does not commit or refresh.";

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
        import_contract: "The import handler owns multipart streaming, format parsing, message merge, parent repair, transaction commit, and response materialization.",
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
