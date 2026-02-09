## ADDED Requirements

### Requirement: Multi-provider LLM adapters
The system SHALL implement adapters for OpenAI, Gemini, Claude, and NovelAI. Each adapter MUST implement: generate(), stream(), embed() (where applicable), vision(), normalizeUsage().

NovelAI adapter is image-generation-only and MUST target the independent Image API at `https://image.novelai.net` (not `api.novelai.net`). It SHALL implement generateImage() with:
- Base URL: `https://image.novelai.net`
- Auth: `Authorization: Bearer <persistent_api_token>`
- Default model: `nai-diffusion-4-5-full` (with `nai-diffusion-4-5-curated`, `nai-diffusion-4-full`, `nai-diffusion-4-curated-preview` as alternatives)
- v4/v4.5 prompt structure: `v4_prompt` + `v4_negative_prompt` + `characterPrompts` with coordinate-based positioning
- Response handling: ZIP decompression to extract PNG images

#### Scenario: OpenAI adapter streaming
- **WHEN** chat request is routed to OpenAI adapter
- **THEN** adapter calls OpenAI API with correct format and returns SSE-compatible stream

#### Scenario: Provider failover
- **WHEN** configured provider returns 5xx error
- **THEN** system returns error to user with provider-specific error message (no automatic failover in V1)

### Requirement: Per-task model routing
Users SHALL configure which provider+model handles each task type: main_chat, embedding, memory_analysis, image_generation, vision.

#### Scenario: Task routing
- **WHEN** a chat message is sent
- **THEN** system reads user_model_profiles for task_type=main_chat and routes to configured provider

### Requirement: Provider credential management
Users SHALL store encrypted API keys per provider. The system MUST encrypt keys at rest using AES-256-GCM.

#### Scenario: Add credential
- **WHEN** user adds an OpenAI API key
- **THEN** key is encrypted and stored, never returned in plaintext via API

#### Scenario: Test credential
- **WHEN** user requests credential validation
- **THEN** system makes a lightweight API call to verify the key works
