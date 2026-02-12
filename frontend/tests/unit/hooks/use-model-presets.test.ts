import { describe, expect, it } from "vitest";

import {
  filterPresetsByType,
  normalizePresetType,
  type ModelPreset,
} from "@/hooks/use-model-presets";

const basePreset: ModelPreset = {
  id: "preset-1",
  name: "Preset",
  provider: "openai",
  base_url: null,
  key_hint: null,
  model_name: "gpt-4o-mini",
  preset_type: "text",
  is_valid: true,
  created_at: "2026-02-12T00:00:00Z",
  updated_at: "2026-02-12T00:00:00Z",
};

describe("normalizePresetType", () => {
  it("normalizes legacy alias values", () => {
    expect(normalizePresetType("image")).toBe("image_generation");
    expect(normalizePresetType("IMAGE-GEN")).toBe("image_generation");
    expect(normalizePresetType("embed")).toBe("embedding");
  });

  it("infers image_generation from provider/model hints", () => {
    expect(normalizePresetType("text", "novelai", "nai-diffusion-4-5-full")).toBe("image_generation");
    expect(normalizePresetType("text", "openai", "dall-e-3")).toBe("image_generation");
  });

  it("infers embedding from model hints", () => {
    expect(normalizePresetType("text", "openai", "text-embedding-3-small")).toBe("embedding");
    expect(normalizePresetType("text", "openai", "Qwen3-Embedding-8B")).toBe("embedding");
  });

  it("falls back to text for unknown values", () => {
    expect(normalizePresetType("unknown_type")).toBe("text");
  });
});

describe("filterPresetsByType", () => {
  it("filters using normalized preset type", () => {
    const presets: ModelPreset[] = [
      {
        ...basePreset,
        id: "a",
        provider: "novelai",
        model_name: "nai-diffusion-4-5-full",
        preset_type: "text",
      },
      {
        ...basePreset,
        id: "b",
        provider: "openai",
        model_name: "Qwen3-Embedding-8B",
        preset_type: "embed",
      },
      {
        ...basePreset,
        id: "c",
        provider: "openai",
        model_name: "gpt-4o-mini",
        preset_type: "text",
      },
    ];

    const imagePresets = filterPresetsByType(presets, "image_generation");
    const embeddingPresets = filterPresetsByType(presets, "embedding");
    const textPresets = filterPresetsByType(presets, "text");

    expect(imagePresets.map((p) => p.id)).toEqual(["a"]);
    expect(embeddingPresets.map((p) => p.id)).toEqual(["b"]);
    expect(textPresets.map((p) => p.id)).toEqual(["c"]);
  });
});
