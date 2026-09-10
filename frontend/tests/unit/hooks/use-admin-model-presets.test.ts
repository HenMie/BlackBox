import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it } from "vitest";
import { useAdminModelPresets } from "@/hooks/use-admin-model-presets";
import type { ModelPreset } from "@/hooks/use-model-presets";
import { server } from "../../mocks/server";
import { runSessionResets } from "@/lib/session-reset";

const preset: ModelPreset = {
  id: "preset-1",
  name: "Admin Chat",
  provider: "openai",
  base_url: null,
  key_hint: "sk-...123",
  model_name: "gpt-5.6-terra",
  preset_type: "text",
  input_price_per_million: 1,
  cache_write_input_price_per_million: 1,
  cache_read_input_price_per_million: 0.1,
  output_price_per_million: 4,
  is_valid: true,
  created_at: "2026-02-12T00:00:00Z",
  updated_at: "2026-02-12T00:00:00Z",
};

describe("useAdminModelPresets", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("keeps the concrete API error when initial loading fails", async () => {
    server.use(
      http.get("/api/v1/admin/model-presets", () =>
        HttpResponse.json(
          { detail: "admin preset registry unavailable" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() => useAdminModelPresets());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.presets).toEqual([]);
    expect(result.current.error).toBe("admin preset registry unavailable");
  });

  it("keeps existing admin presets visible when refresh fails", async () => {
    server.use(
      http.get("/api/v1/admin/model-presets", () => HttpResponse.json([preset])),
    );
    const { result } = renderHook(() => useAdminModelPresets());

    await waitFor(() => {
      expect(result.current.presets).toHaveLength(1);
    });

    server.use(
      http.get("/api/v1/admin/model-presets", () =>
        HttpResponse.json(
          { detail: "admin preset refresh failed" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.presets[0]?.id).toBe("preset-1");
    expect(result.current.error).toBe("admin preset refresh failed");
  });

  it("clears old admin presets and reloads the mounted hook after a session reset", async () => {
    server.use(
      http.get("/api/v1/admin/model-presets", () => HttpResponse.json([preset])),
    );
    const { result } = renderHook(() => useAdminModelPresets());
    await waitFor(() => expect(result.current.presets).toHaveLength(1));

    let releaseCurrentRequest!: () => void;
    const currentRequest = new Promise<void>((resolve) => {
      releaseCurrentRequest = resolve;
    });
    server.use(
      http.get("/api/v1/admin/model-presets", async () => {
        await currentRequest;
        return HttpResponse.json([{ ...preset, id: "current-admin-preset" }]);
      }),
    );

    act(() => runSessionResets());
    expect(result.current.presets).toEqual([]);
    expect(result.current.loading).toBe(true);

    await act(async () => {
      releaseCurrentRequest();
      await currentRequest;
    });
    await waitFor(() => {
      expect(result.current.presets[0]?.id).toBe("current-admin-preset");
      expect(result.current.loading).toBe(false);
    });
  });
});
