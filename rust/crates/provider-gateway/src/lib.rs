pub mod model_policy;
pub mod text_runtime;
pub mod text_stream;
pub mod validation;

pub use model_policy::{
    AdapterKind, ModelPolicyError, Pricing, normalize_base_url, resolve_adapter_kind,
    resolve_configured_adapter_kind,
};
pub use text_runtime::{
    ExecutedTextRuntime, ResolvedTextRuntime, SqlxTextRuntimeResolver,
    TextRuntimeGenerationOptions, TextRuntimeImage, TextRuntimePricing, TextRuntimeRequest,
    TextRuntimeResolver, TextRuntimeResponse, TextRuntimeServiceError,
    execute_text_runtime_with_images, execute_text_runtime_with_thinking_mode,
    resolve_text_runtime_request,
};
pub use text_stream::{
    TextRuntimeStream, TextRuntimeUsage, TextStreamEvent, execute_text_runtime_stream,
};
pub use validation::{
    DiscoveredProviderModel, ModelDiscoveryError, ValidationError, ValidationProbe,
    discover_provider_models, discovery_candidates, official_validation_candidates,
    parse_discovered_models_payload, unsupported_provider_validation_result,
    validate_custom_base_url, validate_provider_api_key, validation_result_from_status,
};
