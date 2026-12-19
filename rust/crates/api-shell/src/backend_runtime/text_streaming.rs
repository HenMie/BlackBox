use blackbox_provider_gateway::{
    ResolvedTextRuntime, TextRuntimeUsage, TextStreamEvent, execute_text_runtime_stream,
};
use futures_util::{StreamExt, stream::BoxStream};

use super::*;

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BackendTextStreamModel {
    pub model_preset_id: Uuid,
    pub provider: String,
    pub model: String,
    pub base_url: Option<String>,
}

pub struct BackendTextStream {
    pub model: BackendTextStreamModel,
    pub events: BoxStream<'static, Result<BackendTextStreamEvent, BackendRuntimeError>>,
}

#[derive(Debug, Clone, PartialEq)]
pub enum BackendTextStreamEvent {
    ContentDelta(String),
    /// Prepared usage is persisted with the run's final state, never on replay.
    Usage(TokenUsageLedgerWrite),
    Finished {
        reason: String,
    },
}

impl LiveRuntimeTextGateway {
    pub(super) async fn resolve_text_request(
        &self,
        request: &BackendTextGenerateRequest,
    ) -> Result<ResolvedTextRuntime, BackendRuntimeError> {
        let runtime_request = match request.model_preset_id {
            Some(preset_id) => {
                self.resolver
                    .resolve_for_preset(request.user_id, &request.task_type, preset_id)
                    .await
            }
            None => {
                self.resolver
                    .resolve_for_user_task(request.user_id, &request.task_type)
                    .await
            }
        }
        .map_err(BackendRuntimeError::TextRuntime)?;
        resolve_text_runtime_request(
            runtime_request,
            &self.encryption_key_b64,
            self.openai_compat_litellm_enabled,
        )
        .map_err(BackendRuntimeError::TextRuntime)
    }

    pub(super) async fn open_text_stream(
        &self,
        request: &BackendTextGenerateRequest,
    ) -> Result<BackendTextStream, BackendRuntimeError> {
        let resolved = self.resolve_text_request(request).await?;
        let streamed = execute_text_runtime_stream(
            &self.client,
            resolved,
            &request.prompt,
            &[],
            TextRuntimeGenerationOptions {
                max_tokens: request.max_tokens,
                temperature: request.temperature,
                top_p: request.top_p,
                presence_penalty: request.presence_penalty,
                frequency_penalty: request.frequency_penalty,
                seed: request.seed,
                top_k: request.top_k,
                reasoning_budget: request.reasoning_budget,
                reasoning_enabled: request.reasoning_enabled,
                response_format: request.response_format.as_ref(),
                parallel_tool_calls: request.parallel_tool_calls,
                interleaved_field: None,
                reasoning_effort: request.reasoning_effort.as_deref(),
                thinking_mode: &request.thinking_mode,
            },
        )
        .await
        .map_err(BackendRuntimeError::TextRuntime)?;
        let model = BackendTextStreamModel {
            model_preset_id: streamed.resolved.pricing.model_preset_id,
            provider: streamed.resolved.provider,
            model: streamed.resolved.model,
            base_url: streamed.resolved.base_url,
        };
        let request = request.clone();
        let usage_model = model.clone();
        let pricing = streamed.resolved.pricing.pricing;
        let mut saw_content = false;
        let events = streamed
            .events
            .map(move |event| {
                Ok(
                    match event.map_err(|error| BackendRuntimeError::TextRuntime(error.into()))? {
                        TextStreamEvent::ContentDelta(text) => {
                            if !saw_content {
                                saw_content = true;
                                eprintln!(
                                    "chat stream {:?}: first provider text at {}",
                                    request.conversation_id,
                                    Utc::now()
                                );
                            }
                            BackendTextStreamEvent::ContentDelta(text)
                        }
                        TextStreamEvent::Usage(usage) => BackendTextStreamEvent::Usage(
                            usage_write(&request, &usage_model, &pricing, usage),
                        ),
                        TextStreamEvent::Finished { reason } => {
                            BackendTextStreamEvent::Finished { reason }
                        }
                    },
                )
            })
            .boxed();
        Ok(BackendTextStream { model, events })
    }
}

pub(crate) fn usage_write(
    request: &BackendTextGenerateRequest,
    model: &BackendTextStreamModel,
    pricing: &Pricing,
    usage: TextRuntimeUsage,
) -> TokenUsageLedgerWrite {
    TokenUsageLedgerWrite {
        user_id: request.user_id,
        conversation_id: request.conversation_id,
        model_preset_id: Some(model.model_preset_id),
        provider: model.provider.clone(),
        model: model.model.clone(),
        task_type: request.task_type.clone(),
        estimated_cost: calculate_estimated_cost(
            usage.prompt_tokens,
            usage.cache_write_prompt_tokens,
            usage.cache_read_prompt_tokens,
            usage.completion_tokens,
            pricing,
        ),
        effective_config: serde_json::json!({
            "max_output_tokens": request.max_tokens,
            "temperature": request.temperature,
            "top_p": request.top_p,
            "top_k": request.top_k,
            "presence_penalty": request.presence_penalty,
            "frequency_penalty": request.frequency_penalty,
            "seed": request.seed,
            "reasoning_effort": request.reasoning_effort,
            "reasoning_budget": request.reasoning_budget,
            "reasoning_enabled": request.reasoning_enabled,
            "response_format": request.response_format,
            "parallel_tool_calls": request.parallel_tool_calls,
            "thinking_mode": request.thinking_mode,
            "provider": model.provider,
            "model": model.model,
        }),
        prompt_tokens: usage.prompt_tokens,
        cache_write_prompt_tokens: usage.cache_write_prompt_tokens,
        cache_read_prompt_tokens: usage.cache_read_prompt_tokens,
        completion_tokens: usage.completion_tokens,
        total_tokens: usage.total_tokens,
    }
}
