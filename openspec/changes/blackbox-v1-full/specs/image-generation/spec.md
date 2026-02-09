## ADDED Requirements

### Requirement: Tag mode image generation (NovelAI)
The system SHALL detect `image###(...)###` tags in AI responses. For NovelAI: parse structured tags (Scene Composition, Character Prompts, UC). Replace with [generating_image:job_id] placeholder. Async call NovelAI Image API (`POST https://image.novelai.net/ai/generate-image`) → receive ZIP → extract PNG → store → notify frontend.

Default model: `nai-diffusion-4-5-full` (v4.5 Full). Available models include `nai-diffusion-4-5-curated`, `nai-diffusion-4-full`, `nai-diffusion-4-curated-preview`, and inpainting variants.

For v4/v4.5 models, the request MUST include:
- `v4_prompt` with `caption.base_caption` (main prompt) and `caption.char_captions` (per-character prompts with position coordinates)
- `v4_negative_prompt` with matching structure for negative prompts
- `characterPrompts` array with `{center: {x, y}, prompt, uc}` per character
- `use_coords` and `use_order` flags

Authentication: `Authorization: Bearer <persistent_api_token>`.
Response: ZIP archive (`application/x-zip-compressed` or `binary/octet-stream`) containing PNG image(s).

Additional Image API endpoints:
- Streaming: `POST https://image.novelai.net/ai/generate-image-stream` (SSE)
- Tag suggestions: `GET https://image.novelai.net/ai/generate-image/suggest-tags?model=&prompt=`
- Vibe encoding: `POST https://image.novelai.net/ai/encode-vibe`
- Director Tools: `POST https://image.novelai.net/ai/augment-image`

#### Scenario: NovelAI tag parsing and generation
- **WHEN** AI response contains `image###(Scene Composition: park; Character 1 Prompt: girl, smile; Character 1 UC: bad anatomy)###`
- **THEN** system parses tags, creates async job, replaces tag with placeholder, calls NovelAI Image API with v4_prompt structure, stores result

### Requirement: Tag mode image generation (Nano Banana)
For Nano Banana (Gemini): parse natural language description from `image###(...)###`. Call Gemini image generation API.

#### Scenario: Nano Banana generation
- **WHEN** AI response contains `image###(A warm sunset with two friends)###`
- **THEN** system extracts description, calls Gemini image API, stores result

### Requirement: External mode image generation
For standalone image generation (moments, etc.): LLM generates prompt → async image generation → image stored independently.

#### Scenario: External mode for moments
- **WHEN** moments generation triggers image creation
- **THEN** LLM generates image prompt, async job creates image, attached to moment

### Requirement: Image job lifecycle
Image generation jobs MUST follow state machine: pending → running → completed|failed. Max 3 retry attempts.

#### Scenario: Job completion notification
- **WHEN** image job completes successfully
- **THEN** SSE event image_job is sent with {job_id, status=completed, url}

#### Scenario: Job failure after retries
- **WHEN** image job fails 3 times
- **THEN** job status set to failed, placeholder replaced with error indicator
