import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it } from "vitest";

import {
  filterPresetsByType,
  normalizePresetType,
  useModelPresets,
  type ModelPreset,
} from "@/hooks/use-model-presets";
import { server } from "../../mocks/server";

const basePreset: ModelPreset = {
  id: "preset-1",
  name: "Preset",
  provider: "openai",
  base_url: null,
  key_hint: null,
  model_name: "gpt-4o-mini",
  preset_type: "text",
  input_price_per_million: 1,
  cache_write_input_price_per_million: 1,
  cache_read_input_price_per_million: 0.1,
  output_price_per_million: 4,
  is_valid: true,
  created_at: "2026-02-12T00:00:00Z",
  updated_at: "2026-02-12T00:00:00Z",
};

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((promiseResolve) => {
    resolve = promiseResolve;
  });
  return { promise, resolve };
}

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

describe("useModelPresets", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("keeps the concrete API error when initial loading fails", async () => {
    server.use(
      http.get("/api/v1/model-presets", () =>
        HttpResponse.json(
          { detail: "preset registry unavailable" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() => useModelPresets());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.presets).toEqual([]);
    expect(result.current.error).toBe("preset registry unavailable");
  });

  it("keeps existing presets visible when refresh fails", async () => {
    server.use(
      http.get("/api/v1/model-presets", () => HttpResponse.json([basePreset])),
    );
    const { result } = renderHook(() => useModelPresets());

    await waitFor(() => {
      expect(result.current.presets).toHaveLength(1);
    });

    server.use(
      http.get("/api/v1/model-presets", () =>
        HttpResponse.json(
          { detail: "preset refresh failed" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.presets[0]?.id).toBe("preset-1");
    expect(result.current.error).toBe("preset refresh failed");
  });

  it("does not let an older successful refresh replace newer presets", async () => {
    server.use(
      http.get("/api/v1/model-presets", () => HttpResponse.json([basePreset])),
    );
    const { result } = renderHook(() => useModelPresets());
    await waitFor(() => expect(result.current.presets).toHaveLength(1));

    const olderResponse = createDeferred<void>();
    const newerResponse = createDeferred<void>();
    let requestCount = 0;
    server.use(
      http.get("/api/v1/model-presets", async () => {
        requestCount += 1;
        if (requestCount === 1) {
          await olderResponse.promise;
          return HttpResponse.json([{ ...basePreset, name: "Older preset" }]);
        }
        await newerResponse.promise;
        return HttpResponse.json([{ ...basePreset, name: "Newer preset" }]);
      }),
    );

    let olderRefresh!: Promise<void>;
    act(() => {
      olderRefresh = result.current.refresh();
    });
    await waitFor(() => expect(requestCount).toBe(1));
    let newerRefresh!: Promise<void>;
    act(() => {
      newerRefresh = result.current.refresh();
    });
    await waitFor(() => expect(requestCount).toBe(2));

    await act(async () => {
      newerResponse.resolve();
      await newerRefresh;
    });
    expect(result.current.presets[0]?.name).toBe("Newer preset");
    expect(result.current.loading).toBe(false);

    await act(async () => {
      olderResponse.resolve();
      await olderRefresh;
    });
    expect(result.current.presets[0]?.name).toBe("Newer preset");
    expect(result.current.error).toBe("");
    expect(result.current.loading).toBe(false);
  });

  it("does not let an older failed refresh add an error after newer success", async () => {
    server.use(
      http.get("/api/v1/model-presets", () => HttpResponse.json([basePreset])),
    );
    const { result } = renderHook(() => useModelPresets());
    await waitFor(() => expect(result.current.presets).toHaveLength(1));

    const olderResponse = createDeferred<void>();
    const newerResponse = createDeferred<void>();
    let requestCount = 0;
    server.use(
      http.get("/api/v1/model-presets", async () => {
        requestCount += 1;
        if (requestCount === 1) {
          await olderResponse.promise;
          return HttpResponse.json(
            { detail: "stale registry failure" },
            { status: 503 },
          );
        }
        await newerResponse.promise;
        return HttpResponse.json([{ ...basePreset, name: "Newer preset" }]);
      }),
    );

    let olderRefresh!: Promise<void>;
    act(() => {
      olderRefresh = result.current.refresh();
    });
    await waitFor(() => expect(requestCount).toBe(1));
    let newerRefresh!: Promise<void>;
    act(() => {
      newerRefresh = result.current.refresh();
    });
    await waitFor(() => expect(requestCount).toBe(2));

    await act(async () => {
      newerResponse.resolve();
      await newerRefresh;
      olderResponse.resolve();
      await olderRefresh;
    });
    expect(result.current.presets[0]?.name).toBe("Newer preset");
    expect(result.current.error).toBe("");
    expect(result.current.loading).toBe(false);
  });
});
