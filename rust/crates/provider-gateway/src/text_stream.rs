use std::num::NonZeroUsize;

use bytes::Bytes;
use futures_util::{Stream, StreamExt, stream::BoxStream};
use reqwest::Client;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use sse_core::{SseDecoder, SseEvent, SseStream};

use crate::model_policy::AdapterKind;
use crate::text_runtime::{
    ResolvedTextRuntime, TextResponseMode, TextRuntimeError, TextRuntimeGenerationOptions,
    TextRuntimeImage, TextRuntimeServiceError, parse_http_error, text_generation_request,
};

pub(crate) const MAX_SSE_EVENT_BYTES: usize = 16 * 1024 * 1024;
const MAX_SSE_EVENT_LIMIT: NonZeroUsize =
    NonZeroUsize::new(MAX_SSE_EVENT_BYTES).expect("MAX_SSE_EVENT_BYTES must be non-zero");

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct TextRuntimeUsage {
    pub prompt_tokens: u32,
    pub cache_write_prompt_tokens: u32,
    pub cache_read_prompt_tokens: u32,
    pub completion_tokens: u32,
    pub total_tokens: u32,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum TextStreamEvent {
    ContentDelta(String),
    /// Emitted only when the provider supplies final usage; absence means unknown.
    Usage(TextRuntimeUsage),
    Finished {
        reason: String,
    },
}

pub struct TextRuntimeStream {
    pub resolved: ResolvedTextRuntime,
    pub events: BoxStream<'static, Result<TextStreamEvent, TextRuntimeError>>,
}

pub async fn execute_text_runtime_stream(
    client: &Client,
    resolved: ResolvedTextRuntime,
    prompt: &str,
    images: &[TextRuntimeImage],
    options: TextRuntimeGenerationOptions<'_>,
) -> Result<TextRuntimeStream, TextRuntimeServiceError> {
    let response = text_generation_request(
        client,
        &resolved,
        prompt,
        images,
        options,
        TextResponseMode::Stream,
    )?
    .send()
    .await
    .map_err(|error| {
        let error = error.without_url();
        let runtime_error = TextRuntimeError::from(error).redact(&resolved.api_key);
        eprintln!("provider stream transport failed: {runtime_error}");
        runtime_error
    })?;
    if !response.status().is_success() {
        return Err(parse_http_error(response, &resolved.api_key).await.into());
    }
    let content_type = response
        .headers()
        .get(reqwest::header::CONTENT_TYPE)
        .and_then(|value| value.to_str().ok())
        .and_then(|value| value.split(';').next());
    if !content_type.is_some_and(|value| value.trim().eq_ignore_ascii_case("text/event-stream")) {
        return Err(TextRuntimeError::StreamProtocol(
            "provider did not return text/event-stream for a streaming request".to_owned(),
        )
        .into());
    }
    let api_key = resolved.api_key.clone();
    let events = decode_text_stream(resolved.adapter_kind, response.bytes_stream())
        .map(move |event| event.map_err(|error| error.redact(&api_key)))
        .boxed();
    Ok(TextRuntimeStream { resolved, events })
}

fn decode_text_stream<S, E>(
    adapter: AdapterKind,
    body: S,
) -> BoxStream<'static, Result<TextStreamEvent, TextRuntimeError>>
where
    S: Stream<Item = Result<Bytes, E>> + Send + 'static,
    E: std::error::Error + Send + Sync + 'static,
{
    async_stream::try_stream! {
        // Bound individual SSE frames so a misbehaving upstream cannot exhaust memory.
        let mut frames = SseStream::with_decoder(SseDecoder::with_limit(MAX_SSE_EVENT_LIMIT));
        frames.attach(body);
        futures_util::pin_mut!(frames);
        let mut decoder = ProviderStreamDecoder::new(adapter);
        while let Some(frame) = frames.next().await {
            let frame = frame.map_err(|error| TextRuntimeError::StreamProtocol(error.to_string()))?;
            let SseEvent::Message(message) = frame else { continue };
            if message.data.is_empty() { continue; }
            for event in decoder.parse(&message.data)? {
                if matches!(event, TextStreamEvent::Finished { .. }) && !decoder.has_text {
                    Err(TextRuntimeError::MissingContent)?;
                }
                yield event;
            }
            if decoder.finished { return; }
        }
        // Gemini closes after a response carrying finishReason; other adapters
        // have an explicit final SSE event and must not succeed on an early EOF.
        if adapter != AdapterKind::Gemini || decoder.finish_reason.is_none() {
            Err(TextRuntimeError::UnexpectedStreamEnd)?;
        }
        for event in decoder.finish_events()? {
            if matches!(event, TextStreamEvent::Finished { .. }) && !decoder.has_text {
                Err(TextRuntimeError::MissingContent)?;
            }
            yield event;
        }
    }
    .boxed()
}

struct ProviderStreamDecoder {
    adapter: AdapterKind,
    has_text: bool,
    finished: bool,
    finish_reason: Option<String>,
    usage: Option<TextRuntimeUsage>,
    claude_started: bool,
    claude_usage: ClaudeUsage,
    claude_has_final_usage: bool,
}

impl ProviderStreamDecoder {
    fn new(adapter: AdapterKind) -> Self {
        Self {
            adapter,
            has_text: false,
            finished: false,
            finish_reason: None,
            usage: None,
            claude_started: false,
            claude_usage: ClaudeUsage::default(),
            claude_has_final_usage: false,
        }
    }

    fn parse(&mut self, data: &str) -> Result<Vec<TextStreamEvent>, TextRuntimeError> {
        if matches!(
            self.adapter,
            AdapterKind::OfficialOpenAi
                | AdapterKind::OpenAiCompat
                | AdapterKind::OpenAiCompatLiteLlm
        ) && data.trim() == "[DONE]"
        {
            return self.finish_events();
        }
        let value: Value = serde_json::from_str(data).map_err(protocol_error)?;
        if let Some(error) = value.get("error") {
            let message = error
                .get("message")
                .and_then(Value::as_str)
                .ok_or_else(|| protocol_message("upstream error is missing its message"))?;
            return Err(protocol_message(format!("upstream error: {message}")));
        }
        match self.adapter {
            AdapterKind::OfficialOpenAi
            | AdapterKind::OpenAiCompat
            | AdapterKind::OpenAiCompatLiteLlm => self.openai(value),
            AdapterKind::OpenAiResponses => self.responses(value),
            AdapterKind::Claude => self.claude(value),
            AdapterKind::Gemini => self.gemini(value),
            other => Err(TextRuntimeError::UnsupportedAdapter(other.as_str())),
        }
    }

    fn push_text(&mut self, events: &mut Vec<TextStreamEvent>, text: Option<String>) {
        if let Some(text) = text.filter(|text| !text.is_empty()) {
            self.has_text |= !text.trim().is_empty();
            events.push(TextStreamEvent::ContentDelta(text));
        }
    }

    fn openai(&mut self, value: Value) -> Result<Vec<TextStreamEvent>, TextRuntimeError> {
        let chunk: OpenAiChunk = serde_json::from_value(value).map_err(protocol_error)?;
        let mut events = Vec::new();
        for choice in chunk.choices.into_iter().filter(|choice| choice.index == 0) {
            self.push_text(&mut events, choice.delta.content);
            self.push_text(&mut events, choice.delta.refusal);
            if let Some(reason) = choice.finish_reason {
                self.finish_reason = Some(reason);
            }
        }
        if let Some(usage) = chunk.usage {
            self.usage = Some(TextRuntimeUsage {
                prompt_tokens: usage.prompt_tokens,
                cache_write_prompt_tokens: 0,
                cache_read_prompt_tokens: usage.prompt_tokens_details.cached_tokens,
                completion_tokens: usage.completion_tokens,
                total_tokens: usage.total_tokens,
            });
        }
        Ok(events)
    }
    fn responses(&mut self, value: Value) -> Result<Vec<TextStreamEvent>, TextRuntimeError> {
        let kind = value.get("type").and_then(Value::as_str).unwrap_or("");
        let mut events = Vec::new();
        if kind == "response.output_text.delta" {
            self.push_text(
                &mut events,
                value
                    .get("delta")
                    .and_then(Value::as_str)
                    .map(str::to_owned),
            );
        }
        if kind == "response.completed" {
            self.finish_reason = Some("stop".into());
            if let Some(u) = value.pointer("/response/usage") {
                self.usage = Some(TextRuntimeUsage {
                    prompt_tokens: u["input_tokens"].as_u64().unwrap_or(0) as u32,
                    cache_write_prompt_tokens: 0,
                    cache_read_prompt_tokens: 0,
                    completion_tokens: u["output_tokens"].as_u64().unwrap_or(0) as u32,
                    total_tokens: u["total_tokens"].as_u64().unwrap_or(0) as u32,
                });
            }
            events.extend(self.finish_events()?);
        }
        Ok(events)
    }

    fn claude(&mut self, value: Value) -> Result<Vec<TextStreamEvent>, TextRuntimeError> {
        let kind = value
            .get("type")
            .and_then(Value::as_str)
            .ok_or_else(|| protocol_message("Claude event is missing type"))?;
        let mut events = Vec::new();
        match kind {
            "message_start" => {
                if self.claude_started {
                    return Err(protocol_message("duplicate Claude message_start"));
                }
                self.claude_started = true;
                if let Some(usage) = value.pointer("/message/usage") {
                    self.claude_usage =
                        serde_json::from_value(usage.clone()).map_err(protocol_error)?;
                }
            }
            "content_block_start" => {
                self.require_claude_start()?;
                if value.pointer("/content_block/type").and_then(Value::as_str) == Some("text") {
                    self.push_text(&mut events, text_at(&value, "/content_block/text")?);
                }
            }
            "content_block_delta" => {
                self.require_claude_start()?;
                if value.pointer("/delta/type").and_then(Value::as_str) == Some("text_delta") {
                    self.push_text(&mut events, text_at(&value, "/delta/text")?);
                }
            }
            "message_delta" => {
                self.require_claude_start()?;
                if let Some(usage) = value.get("usage") {
                    let usage: ClaudeUsage =
                        serde_json::from_value(usage.clone()).map_err(protocol_error)?;
                    self.claude_has_final_usage |= usage.output_tokens.is_some();
                    self.claude_usage.merge(usage);
                }
                if let Some(reason) = value.pointer("/delta/stop_reason").and_then(Value::as_str) {
                    self.finish_reason = Some(
                        match reason {
                            "end_turn" | "stop_sequence" => "stop",
                            "max_tokens" => "length",
                            "refusal" => "content_filter",
                            other => {
                                return Err(protocol_message(format!(
                                    "unsupported Claude stop reason: {other}"
                                )));
                            }
                        }
                        .to_owned(),
                    );
                }
            }
            "message_stop" => {
                self.require_claude_start()?;
                if self.claude_has_final_usage {
                    self.usage = self.claude_usage.complete()?;
                }
                return self.finish_events();
            }
            // Non-text content and forward-compatible metadata are not reply text.
            "ping" | "content_block_stop" => {}
            _ => {}
        }
        Ok(events)
    }

    fn require_claude_start(&self) -> Result<(), TextRuntimeError> {
        if self.claude_started {
            Ok(())
        } else {
            Err(protocol_message(
                "Claude content arrived before message_start",
            ))
        }
    }

    fn gemini(&mut self, value: Value) -> Result<Vec<TextStreamEvent>, TextRuntimeError> {
        if let Some(reason) = value
            .pointer("/promptFeedback/blockReason")
            .and_then(Value::as_str)
        {
            return Err(protocol_message(format!(
                "Gemini blocked generation: {reason}"
            )));
        }
        let chunk: GeminiChunk = serde_json::from_value(value).map_err(protocol_error)?;
        let mut events = Vec::new();
        for candidate in chunk
            .candidates
            .into_iter()
            .filter(|candidate| candidate.index == 0)
        {
            if let Some(content) = candidate.content {
                for part in content.parts.into_iter().filter(|part| !part.thought) {
                    self.push_text(&mut events, part.text);
                }
            }
            if let Some(reason) = candidate.finish_reason {
                self.finish_reason = Some(
                    match reason.as_str() {
                        "STOP" => "stop",
                        "MAX_TOKENS" => "length",
                        "SAFETY" | "RECITATION" | "BLOCKLIST" | "PROHIBITED_CONTENT" | "SPII" => {
                            "content_filter"
                        }
                        other => {
                            return Err(protocol_message(format!(
                                "unsupported Gemini finish reason: {other}"
                            )));
                        }
                    }
                    .to_owned(),
                );
                // An earlier cumulative count is not final usage for this response.
                self.usage = None;
            }
        }
        if let Some(usage) = chunk.usage_metadata {
            self.usage = Some(TextRuntimeUsage {
                prompt_tokens: usage.prompt_token_count,
                cache_write_prompt_tokens: 0,
                cache_read_prompt_tokens: usage.cached_content_token_count,
                completion_tokens: checked_sum(
                    usage.candidates_token_count,
                    usage.thoughts_token_count,
                )?,
                total_tokens: usage.total_token_count,
            });
        }
        Ok(events)
    }

    fn finish_events(&mut self) -> Result<Vec<TextStreamEvent>, TextRuntimeError> {
        let reason = self
            .finish_reason
            .take()
            .ok_or_else(|| protocol_message("completion event has no finish reason"))?;
        if !matches!(reason.as_str(), "stop" | "length" | "content_filter") {
            return Err(protocol_message(format!(
                "unsupported text finish reason: {reason}"
            )));
        }
        self.finished = true;
        let mut events = Vec::new();
        if let Some(usage) = self.usage.take() {
            events.push(TextStreamEvent::Usage(usage));
        }
        events.push(TextStreamEvent::Finished { reason });
        Ok(events)
    }
}

fn text_at(value: &Value, pointer: &str) -> Result<Option<String>, TextRuntimeError> {
    value
        .pointer(pointer)
        .and_then(Value::as_str)
        .map(|text| Some(text.to_owned()))
        .ok_or_else(|| protocol_message(format!("text event is missing {pointer}")))
}

fn protocol_message(message: impl Into<String>) -> TextRuntimeError {
    TextRuntimeError::StreamProtocol(message.into())
}

fn protocol_error(error: serde_json::Error) -> TextRuntimeError {
    protocol_message(error.to_string())
}

fn checked_sum(left: u32, right: u32) -> Result<u32, TextRuntimeError> {
    left.checked_add(right)
        .ok_or_else(|| protocol_message("provider token usage overflow"))
}

#[derive(Deserialize)]
struct OpenAiChunk {
    choices: Vec<OpenAiChoice>,
    usage: Option<OpenAiUsage>,
}

#[derive(Deserialize)]
struct OpenAiChoice {
    index: u32,
    delta: OpenAiDelta,
    finish_reason: Option<String>,
}

#[derive(Deserialize)]
struct OpenAiDelta {
    content: Option<String>,
    refusal: Option<String>,
}

#[derive(Deserialize)]
struct OpenAiUsage {
    prompt_tokens: u32,
    completion_tokens: u32,
    total_tokens: u32,
    #[serde(default)]
    prompt_tokens_details: OpenAiCacheUsage,
}

#[derive(Default, Deserialize)]
struct OpenAiCacheUsage {
    #[serde(default)]
    cached_tokens: u32,
}

#[derive(Default, Deserialize)]
struct ClaudeUsage {
    input_tokens: Option<u32>,
    output_tokens: Option<u32>,
    cache_creation_input_tokens: Option<u32>,
    cache_read_input_tokens: Option<u32>,
}

impl ClaudeUsage {
    fn merge(&mut self, update: Self) {
        if update.input_tokens.is_some() {
            self.input_tokens = update.input_tokens;
        }
        if update.output_tokens.is_some() {
            self.output_tokens = update.output_tokens;
        }
        if update.cache_creation_input_tokens.is_some() {
            self.cache_creation_input_tokens = update.cache_creation_input_tokens;
        }
        if update.cache_read_input_tokens.is_some() {
            self.cache_read_input_tokens = update.cache_read_input_tokens;
        }
    }

    fn complete(&self) -> Result<Option<TextRuntimeUsage>, TextRuntimeError> {
        let (Some(input), Some(output)) = (self.input_tokens, self.output_tokens) else {
            return Ok(None);
        };
        let write = self.cache_creation_input_tokens.unwrap_or(0);
        let read = self.cache_read_input_tokens.unwrap_or(0);
        let prompt = checked_sum(checked_sum(input, write)?, read)?;
        Ok(Some(TextRuntimeUsage {
            prompt_tokens: prompt,
            cache_write_prompt_tokens: write,
            cache_read_prompt_tokens: read,
            completion_tokens: output,
            total_tokens: checked_sum(prompt, output)?,
        }))
    }
}

#[derive(Deserialize)]
struct GeminiChunk {
    #[serde(default)]
    candidates: Vec<GeminiCandidate>,
    #[serde(rename = "usageMetadata", alias = "usage_metadata")]
    usage_metadata: Option<GeminiUsage>,
}

#[derive(Deserialize)]
struct GeminiCandidate {
    #[serde(default)]
    index: u32,
    content: Option<GeminiContent>,
    #[serde(rename = "finishReason", alias = "finish_reason")]
    finish_reason: Option<String>,
}

#[derive(Deserialize)]
struct GeminiContent {
    parts: Vec<GeminiPart>,
}

#[derive(Deserialize)]
struct GeminiPart {
    text: Option<String>,
    #[serde(default)]
    thought: bool,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct GeminiUsage {
    prompt_token_count: u32,
    #[serde(default)]
    candidates_token_count: u32,
    #[serde(default)]
    thoughts_token_count: u32,
    total_token_count: u32,
    #[serde(default)]
    cached_content_token_count: u32,
}

#[cfg(test)]
mod tests;
