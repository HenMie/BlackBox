import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it } from "vitest";
import { ModelPresetSection } from "@/components/settings/model-preset-section";
import type { ModelPreset } from "@/hooks/use-model-presets";
import { server } from "../../mocks/server";

const preset: ModelPreset = {
  id: "preset-1",
  name: "Warm Chat",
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

describe("ModelPresetSection", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("shows a retryable load error when presets cannot be loaded", async () => {
    server.use(
      http.get("/api/v1/model-presets", () =>
        HttpResponse.json(
          { detail: "preset registry unavailable" },
          { status: 503 },
        ),
      ),
    );

    render(<ModelPresetSection />);

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("preset registry unavailable");
    });
    expect(screen.getByRole("button", { name: "retryLoad" })).toBeInTheDocument();
  });

  it("keeps existing presets visible when refresh fails", async () => {
    const user = userEvent.setup();
    let failRefresh = false;
    server.use(
      http.get("/api/v1/model-presets", () => {
        if (failRefresh) {
          return HttpResponse.json(
            { detail: "preset refresh failed" },
            { status: 503 },
          );
        }
        return HttpResponse.json([preset]);
      }),
      http.post("/api/v1/model-presets/:id/validate", () =>
        HttpResponse.json({
          id: preset.id,
          is_valid: true,
          message: "ok",
        }),
      ),
    );

    render(<ModelPresetSection />);

    expect(await screen.findByText("Warm Chat")).toBeInTheDocument();

    failRefresh = true;
    await user.click(screen.getByRole("button", { name: "validate" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("preset refresh failed");
    });
    expect(screen.getByText("Warm Chat")).toBeInTheDocument();
  });

  it("shows the concrete validation failure on the preset row", async () => {
    const user = userEvent.setup();
    server.use(
      http.get("/api/v1/model-presets", () => HttpResponse.json([preset])),
      http.post("/api/v1/model-presets/:id/validate", () =>
        HttpResponse.json(
          { detail: "provider rejected this key" },
          { status: 503 },
        ),
      ),
    );

    render(<ModelPresetSection />);

    expect(await screen.findByText("Warm Chat")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "validate" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("provider rejected this key");
    });
    expect(screen.getByText("Warm Chat")).toBeInTheDocument();
  });
});
