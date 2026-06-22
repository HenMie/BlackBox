pub mod embedding;
pub mod embedding_runtime;
pub mod model_policy;
pub mod text_runtime;
pub mod validation;

pub use embedding::{EmbeddingRuntimeError, EmbeddingRuntimeResponse, embed_text_with_reqwest};
pub use embedding_runtime::{
    EmbeddingRuntimePricing, EmbeddingRuntimeRequest, EmbeddingRuntimeResolver,
    EmbeddingRuntimeServiceError, ExecutedEmbeddingRuntime, ResolvedEmbeddingRuntime,
    SqlxEmbeddingRuntimeResolver, execute_embedding_runtime, resolve_embedding_runtime_request,
};
pub use model_policy::{
    AdapterKind, ModelPolicyError, Pricing, ProviderCapability, normalize_base_url,
    resolve_adapter_kind,
};
pub use text_runtime::{
    ExecutedTextRuntime, ResolvedTextRuntime, SqlxTextRuntimeResolver, TextRuntimeImage,
    TextRuntimePricing, TextRuntimeRequest, TextRuntimeResolver, TextRuntimeResponse,
    TextRuntimeServiceError, execute_text_runtime, execute_text_runtime_with_images,
    resolve_text_runtime_request,
};
pub use validation::{
    ValidationError, ValidationProbe, official_validation_candidates,
    unsupported_provider_validation_result, validate_custom_base_url, validate_provider_api_key,
    validation_result_from_status,
};
