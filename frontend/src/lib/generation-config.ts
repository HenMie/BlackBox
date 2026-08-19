import type { ModelPreset } from "@/hooks/use-model-presets";
import type { GenerationConfig } from "@/hooks/use-providers";

const MAX_CONFIGURABLE_OUTPUT_TOKENS = 65_535;

function outputLimit(preset?: ModelPreset) {
  return Math.min(preset?.max_output_tokens ?? MAX_CONFIGURABLE_OUTPUT_TOKENS, MAX_CONFIGURABLE_OUTPUT_TOKENS);
}

export function defaultGenerationConfig(preset?: ModelPreset): GenerationConfig {
  return {
    temperature: null,
    top_p: null,
    max_tokens: outputLimit(preset),
    reasoning_effort: null,
    thinking_mode: "auto",
  };
}

export function normalizeGenerationConfigForPreset(
  config: GenerationConfig,
  preset: ModelPreset,
): GenerationConfig {
  const maxTokens = Number.isInteger(config.max_tokens)
    ? Math.min(Math.max(config.max_tokens, 1), outputLimit(preset))
    : outputLimit(preset);
  const reasoningEfforts = preset.reasoning_efforts
    ?? preset.capabilities?.reasoning_efforts
    ?? [];
  const reasoningEffortSupported = preset.capabilities?.reasoning === true
    && (config.reasoning_effort === null
      || reasoningEfforts.length === 0
      || reasoningEfforts.includes(config.reasoning_effort));

  return {
    temperature: preset.capabilities?.temperature === true ? config.temperature : null,
    top_p: preset.capabilities?.top_p === true ? config.top_p : null,
    max_tokens: maxTokens,
    reasoning_effort: reasoningEffortSupported ? config.reasoning_effort : null,
    thinking_mode: preset.capabilities?.thinking === true ? config.thinking_mode : "auto",
  };
}
