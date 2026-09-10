import { act, render, screen, waitFor } from "@testing-library/react";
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

const backupPreset: ModelPreset = {
  ...preset,
  id: "preset-2",
  name: "Backup Chat",
  model_name: "gpt-5.6-terra",
};

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

describe("ModelPresetSection", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("announces loading and empty states", async () => {
    server.use(http.get("/api/v1/model-presets", () => HttpResponse.json([])));

    render(<ModelPresetSection />);

    expect(screen.getByRole("status")).toHaveTextContent("loading");
    expect(screen.getByRole("status")).toHaveAttribute("aria-busy", "true");

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent("noPresets");
    });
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
      expect(screen.getByRole("alert", { name: "loadFailed" })).toHaveAccessibleDescription(
        "preset registry unavailable",
      );
    });
    expect(screen.getByRole("button", { name: "retryLoad" })).toHaveAttribute("title", "retryLoad");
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
    const validateButton = screen.getByRole("button", { name: "validateFor" });
    expect(validateButton).toHaveAttribute("title", "validateFor");
    await user.click(validateButton);

    await waitFor(() => {
      expect(screen.getByRole("alert", { name: "refreshFailed" })).toHaveAccessibleDescription(
        "preset refresh failed",
      );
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
    await user.click(screen.getByRole("button", { name: "validateFor" }));

    await waitFor(() => {
      expect(screen.getByRole("alert", { name: "validateFailed" })).toHaveAccessibleDescription(
        "provider rejected this key",
      );
    });
    expect(screen.getByText("Warm Chat")).toBeInTheDocument();
  });

  it("shows a rejected validation returned with a successful HTTP response", async () => {
    const user = userEvent.setup();
    let validationCompleted = false;
    server.use(
      http.get("/api/v1/model-presets", () =>
        HttpResponse.json([
          validationCompleted ? { ...preset, is_valid: false } : preset,
        ]),
      ),
      http.post("/api/v1/model-presets/:id/validate", () => {
        validationCompleted = true;
        return HttpResponse.json({
          id: preset.id,
          is_valid: false,
          message: "provider rejected this key",
        });
      }),
    );

    render(<ModelPresetSection />);
    expect(await screen.findByText("Warm Chat")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "validateFor" }));

    await waitFor(() => {
      expect(
        screen.getByRole("alert", { name: "validationRejected" }),
      ).toHaveAccessibleDescription("provider rejected this key");
    });
    expect(screen.getByText("invalid")).toBeInTheDocument();
  });

  it("does not show an older rejection after a newer validation refreshes", async () => {
    const user = userEvent.setup();
    const olderRefresh = createDeferred<void>();
    let refreshRequests = 0;
    server.use(
      http.get("/api/v1/model-presets", () => {
        refreshRequests += 1;
        if (refreshRequests === 1) {
          return HttpResponse.json([preset, backupPreset]);
        }
        if (refreshRequests === 2) {
          return olderRefresh.promise.then(() =>
            HttpResponse.json([{ ...preset, is_valid: false }, backupPreset]),
          );
        }
        return HttpResponse.json([preset, backupPreset]);
      }),
      http.post("/api/v1/model-presets/:id/validate", ({ params }) =>
        HttpResponse.json({
          id: String(params.id),
          is_valid: params.id !== "preset-1",
          message: params.id === "preset-1" ? "older provider rejection" : "ok",
        }),
      ),
    );

    render(<ModelPresetSection />);
    expect(await screen.findByText("Warm Chat")).toBeInTheDocument();
    const validateButtons = screen.getAllByRole("button", { name: "validateFor" });

    await user.click(validateButtons[0]);
    await waitFor(() => expect(refreshRequests).toBe(2));
    await user.click(validateButtons[1]);

    await waitFor(() => {
      expect(refreshRequests).toBe(3);
      expect(screen.queryByText("validating")).not.toBeInTheDocument();
    });

    await act(async () => {
      olderRefresh.resolve();
      await olderRefresh.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(screen.queryByText("older provider rejection")).not.toBeInTheDocument();
    expect(screen.queryByRole("alert", { name: "validationRejected" })).not.toBeInTheDocument();
  });

  it("ignores a delayed validation failure after a newer validation starts", async () => {
    const user = userEvent.setup();
    const firstValidation = createDeferred<void>();
    const secondValidation = createDeferred<void>();
    server.use(
      http.get("/api/v1/model-presets", () => HttpResponse.json([preset, backupPreset])),
      http.post("/api/v1/model-presets/:id/validate", ({ params }) => {
        if (params.id === "preset-1") {
          return firstValidation.promise.then(() =>
            HttpResponse.json(
              { detail: "first provider validation failed" },
              { status: 503 },
            ),
          );
        }
        return secondValidation.promise.then(() =>
          HttpResponse.json({
            id: "preset-2",
            is_valid: true,
            message: "second ok",
          }),
        );
      }),
    );

    render(<ModelPresetSection />);

    expect(await screen.findByText("Warm Chat")).toBeInTheDocument();
    const validateButtons = screen.getAllByRole("button", { name: "validateFor" });

    await user.click(validateButtons[0]);
    await user.click(validateButtons[1]);

    await act(async () => {
      secondValidation.resolve();
      await secondValidation.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    await waitFor(() => {
      expect(screen.queryByText("validating")).not.toBeInTheDocument();
    });

    await act(async () => {
      firstValidation.resolve();
      await firstValidation.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(screen.queryByText("first provider validation failed")).not.toBeInTheDocument();
  });
});
