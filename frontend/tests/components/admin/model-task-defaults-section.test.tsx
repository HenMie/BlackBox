import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ModelTaskDefaultsSection } from "@/components/admin/model-task-defaults-section";

const mocks = vi.hoisted(() => ({
  defaults: [] as Array<Record<string, unknown>>,
  error: "",
  refresh: vi.fn(),
  save: vi.fn(),
}));

vi.mock("@/hooks/use-providers", () => ({
  PROVIDERS: [
    { key: "openai", label: "OpenAI" },
    { key: "gemini", label: "Gemini" },
  ],
}));

vi.mock("@/hooks/use-model-presets", () => ({
  filterPresetsByType: (presets: Array<Record<string, unknown>>, type: string) =>
    presets.filter((preset) => preset.preset_type === type),
}));

vi.mock("@/hooks/use-admin-model-task-defaults", () => ({
  useAdminModelTaskDefaults: () => ({
    defaults: mocks.defaults,
    loading: false,
    error: mocks.error,
    refresh: mocks.refresh,
  }),
  saveAdminModelTaskDefault: (...args: unknown[]) => mocks.save(...args),
}));

function getTaskRow(label: string) {
  const title = screen.getByText(label);
  const row = title.closest("div.rounded-2xl");
  if (!row) {
    throw new Error(`Unable to find row for ${label}`);
  }
  return row;
}

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("ModelTaskDefaultsSection", () => {
  beforeEach(() => {
    mocks.defaults = [
      {
        id: null,
        task_type: "embedding",
        model_preset_id: null,
        preset_name: null,
        provider: null,
        model_name: null,
        preset_type: null,
        is_configured: false,
        created_at: null,
        updated_at: null,
      },
    ];
    mocks.refresh.mockReset();
    mocks.save.mockReset().mockResolvedValue(undefined);
    mocks.error = "";
  });

  it("saves admin default assignment for a task", async () => {
    const user = userEvent.setup();
    const saveRequest = createDeferred<unknown>();
    mocks.save.mockReturnValueOnce(saveRequest.promise);

    render(
      <ModelTaskDefaultsSection
        presets={[
          {
            id: "preset-embed",
            name: "Embed Default",
            provider: "openai",
            base_url: null,
            key_hint: null,
            model_name: "text-embedding-3-large",
            preset_type: "embedding",
            input_price_per_million: 0,
            cache_write_input_price_per_million: 0,
            cache_read_input_price_per_million: 0,
            output_price_per_million: 0,
            is_valid: true,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: "2026-01-01T00:00:00Z",
          },
        ]}
        presetsVersion={0}
      />,
    );

    const row = getTaskRow("taskTypes.embedding");
    await user.click(
      within(row).getByRole("combobox", {
        name: "taskTypes.embedding - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: /Embed Default/ }));
    await user.click(within(row).getByRole("button", { name: "save" }));

    const savingButton = await within(row).findByRole("button", { name: "saving" });
    expect(savingButton).toBeDisabled();
    expect(savingButton).toHaveAttribute("aria-busy", "true");
    expect(savingButton).toHaveAttribute("aria-live", "polite");
    expect(savingButton).toHaveAttribute("aria-atomic", "true");
    expect(savingButton).toHaveAttribute("aria-label", "saving");
    expect(savingButton).toHaveAttribute("title", "saving");
    expect(savingButton.querySelector(".animate-spin")).toHaveAttribute("aria-hidden", "true");

    saveRequest.resolve(undefined);

    await waitFor(() => {
      expect(mocks.save).toHaveBeenCalledWith("embedding", "preset-embed");
    });
  });

  it("preserves a new default selection while an earlier save refreshes", async () => {
    const user = userEvent.setup();
    const saveRequest = createDeferred<unknown>();
    mocks.save.mockReturnValueOnce(saveRequest.promise);
    const presets = [
      {
        id: "preset-embed",
        name: "Embed Default",
        provider: "openai",
        base_url: null,
        key_hint: null,
        model_name: "text-embedding-3-large",
        preset_type: "embedding",
        input_price_per_million: 0,
        cache_write_input_price_per_million: 0,
        cache_read_input_price_per_million: 0,
        output_price_per_million: 0,
        is_valid: true,
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
      {
        id: "preset-embed-backup",
        name: "Embed Backup",
        provider: "gemini",
        base_url: null,
        key_hint: null,
        model_name: "text-embedding-004",
        preset_type: "embedding",
        input_price_per_million: 0,
        cache_write_input_price_per_million: 0,
        cache_read_input_price_per_million: 0,
        output_price_per_million: 0,
        is_valid: true,
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ];

    const { rerender } = render(
      <ModelTaskDefaultsSection presets={presets} presetsVersion={0} />,
    );

    const row = getTaskRow("taskTypes.embedding");
    await user.click(
      within(row).getByRole("combobox", {
        name: "taskTypes.embedding - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: /Embed Default/ }));
    await user.click(within(row).getByRole("button", { name: "save" }));

    expect(await within(row).findByRole("button", { name: "saving" })).toHaveAttribute(
      "aria-busy",
      "true",
    );

    await user.click(
      within(row).getByRole("combobox", {
        name: "taskTypes.embedding - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: /Embed Backup/ }));

    await act(async () => {
      saveRequest.resolve(undefined);
      await saveRequest.promise;
      await Promise.resolve();
    });

    mocks.defaults = [
      {
        id: "default-embedding",
        task_type: "embedding",
        model_preset_id: "preset-embed",
        preset_name: "Embed Default",
        provider: "openai",
        model_name: "text-embedding-3-large",
        preset_type: "embedding",
        is_configured: true,
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ];

    rerender(<ModelTaskDefaultsSection presets={presets} presetsVersion={0} />);

    const refreshedRow = getTaskRow("taskTypes.embedding");
    expect(
      within(refreshedRow).getByRole("combobox", {
        name: "taskTypes.embedding - selectPreset",
      }),
    ).toHaveTextContent("Embed Backup");
    expect(within(refreshedRow).getByRole("button", { name: "save" })).toBeEnabled();
    expect(mocks.save).toHaveBeenCalledWith("embedding", "preset-embed");
  });

  it("does not render a clear-default option", async () => {
    const user = userEvent.setup();

    render(
      <ModelTaskDefaultsSection
        presets={[
          {
            id: "preset-embed",
            name: "Embed Default",
            provider: "openai",
            base_url: null,
            key_hint: null,
            model_name: "text-embedding-3-large",
            preset_type: "embedding",
            input_price_per_million: 0,
            cache_write_input_price_per_million: 0,
            cache_read_input_price_per_million: 0,
            output_price_per_million: 0,
            is_valid: true,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: "2026-01-01T00:00:00Z",
          },
        ]}
        presetsVersion={0}
      />,
    );

    const row = getTaskRow("taskTypes.embedding");
    await user.click(
      within(row).getByRole("combobox", {
        name: "taskTypes.embedding - selectPreset",
      }),
    );

    expect(screen.queryByRole("option", { name: "noDefault" })).not.toBeInTheDocument();
  });

  it("announces defaults loading errors", () => {
    mocks.error = "admin defaults unavailable";

    render(<ModelTaskDefaultsSection presets={[]} presetsVersion={0} />);

    const alert = screen.getByRole("alert", { name: "defaultLoadFailed" });
    expect(alert).toHaveAccessibleDescription("admin defaults unavailable");
    expect(alert).toHaveAttribute("aria-live", "assertive");
  });

  it("shows concrete save failures as alerts", async () => {
    const user = userEvent.setup();
    mocks.save.mockRejectedValueOnce(new Error("admin default denied"));

    render(
      <ModelTaskDefaultsSection
        presets={[
          {
            id: "preset-embed",
            name: "Embed Default",
            provider: "openai",
            base_url: null,
            key_hint: null,
            model_name: "text-embedding-3-large",
            preset_type: "embedding",
            input_price_per_million: 0,
            cache_write_input_price_per_million: 0,
            cache_read_input_price_per_million: 0,
            output_price_per_million: 0,
            is_valid: true,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: "2026-01-01T00:00:00Z",
          },
        ]}
        presetsVersion={0}
      />,
    );

    const row = getTaskRow("taskTypes.embedding");
    await user.click(
      within(row).getByRole("combobox", {
        name: "taskTypes.embedding - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: /Embed Default/ }));
    await user.click(within(row).getByRole("button", { name: "save" }));

    const alert = await within(row).findByRole("alert", { name: "defaultSaveFailed" });
    expect(alert).toHaveAccessibleDescription("admin default denied");
    expect(alert).toHaveAttribute("aria-live", "assertive");
  });
});
