import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ModelTaskDefaultsSection } from "@/components/admin/model-task-defaults-section";

const mocks = vi.hoisted(() => ({
  defaults: [] as Array<Record<string, unknown>>,
  error: "",
  refresh: vi.fn(),
  save: vi.fn(),
  clear: vi.fn(),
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
  isModelPresetAssignable: (preset: Record<string, unknown>) =>
    preset.is_valid === true &&
    preset.is_enabled !== false &&
    preset.catalog_available !== false,
}));

vi.mock("@/hooks/use-admin-model-task-defaults", () => ({
  useAdminModelTaskDefaults: () => ({
    defaults: mocks.defaults,
    loading: false,
    error: mocks.error,
    refresh: mocks.refresh,
  }),
  saveAdminModelTaskDefault: (...args: unknown[]) => mocks.save(...args),
  clearAdminModelTaskDefault: (...args: unknown[]) => mocks.clear(...args),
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

function textPreset(id: string, name: string, modelName = "gpt-5.6-terra") {
  return {
    id,
    name,
    provider: "openai",
    base_url: null,
    key_hint: null,
    model_name: modelName,
    preset_type: "text",
    input_price_per_million: 0,
    cache_write_input_price_per_million: 0,
    cache_read_input_price_per_million: 0,
    output_price_per_million: 0,
    is_valid: true,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
}

describe("ModelTaskDefaultsSection", () => {
  beforeEach(() => {
    mocks.defaults = [];
    mocks.refresh.mockReset();
    mocks.save.mockReset().mockResolvedValue(undefined);
    mocks.clear.mockReset().mockResolvedValue(undefined);
    mocks.error = "";
  });

  it("renders only the current assignment tasks", () => {
    render(<ModelTaskDefaultsSection presets={[]} presetsVersion={0} />);

    expect(screen.getByText("taskTypes.main_chat")).toBeInTheDocument();
    expect(screen.getByText("taskTypes.image_generation")).toBeInTheDocument();
    expect(screen.getByText("taskTypes.vision")).toBeInTheDocument();
  });

  it("saves admin default assignment for a current task", async () => {
    const user = userEvent.setup();
    const saveRequest = createDeferred<unknown>();
    mocks.save.mockReturnValueOnce(saveRequest.promise);

    render(
      <ModelTaskDefaultsSection
        presets={[textPreset("preset-chat", "Chat Default")]}
        presetsVersion={0}
      />,
    );

    const row = getTaskRow("taskTypes.main_chat");
    await user.click(
      within(row).getByRole("combobox", {
        name: "taskTypes.main_chat - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: /Chat Default/ }));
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
      expect(mocks.save).toHaveBeenCalledWith("main_chat", "preset-chat");
    });
  });

  it("preserves a new default selection while an earlier save refreshes", async () => {
    const user = userEvent.setup();
    const saveRequest = createDeferred<unknown>();
    mocks.save.mockReturnValueOnce(saveRequest.promise);
    const presets = [
      textPreset("preset-chat", "Chat Default"),
      textPreset("preset-chat-backup", "Chat Backup", "gpt-5.6-terra"),
    ];
    const { rerender } = render(
      <ModelTaskDefaultsSection presets={presets} presetsVersion={0} />,
    );

    const row = getTaskRow("taskTypes.main_chat");
    await user.click(
      within(row).getByRole("combobox", {
        name: "taskTypes.main_chat - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: /Chat Default/ }));
    await user.click(within(row).getByRole("button", { name: "save" }));
    expect(await within(row).findByRole("button", { name: "saving" })).toHaveAttribute(
      "aria-busy",
      "true",
    );

    await user.click(
      within(row).getByRole("combobox", {
        name: "taskTypes.main_chat - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: /Chat Backup/ }));

    await act(async () => {
      saveRequest.resolve(undefined);
      await saveRequest.promise;
      await Promise.resolve();
    });

    mocks.defaults = [
      {
        id: "default-chat",
        task_type: "main_chat",
        model_preset_id: "preset-chat",
        preset_name: "Chat Default",
        provider: "openai",
        model_name: "gpt-5.6-terra",
        preset_type: "text",
        is_configured: true,
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ];
    rerender(<ModelTaskDefaultsSection presets={presets} presetsVersion={0} />);

    const refreshedRow = getTaskRow("taskTypes.main_chat");
    expect(
      within(refreshedRow).getByRole("combobox", {
        name: "taskTypes.main_chat - selectPreset",
      }),
    ).toHaveTextContent("Chat Backup");
    expect(within(refreshedRow).getByRole("button", { name: "save" })).toBeEnabled();
    expect(mocks.save).toHaveBeenCalledWith("main_chat", "preset-chat");
  });

  it("does not render a clear-default option", async () => {
    const user = userEvent.setup();
    render(
      <ModelTaskDefaultsSection
        presets={[textPreset("preset-chat", "Chat Default")]}
        presetsVersion={0}
      />,
    );

    const row = getTaskRow("taskTypes.main_chat");
    await user.click(
      within(row).getByRole("combobox", {
        name: "taskTypes.main_chat - selectPreset",
      }),
    );

    expect(screen.queryByRole("option", { name: "noDefault" })).not.toBeInTheDocument();
  });

  it("excludes presets that cannot be assigned", async () => {
    const user = userEvent.setup();
    render(
      <ModelTaskDefaultsSection
        presets={[
          textPreset("preset-ready", "Ready Preset"),
          { ...textPreset("preset-invalid", "Invalid Preset"), is_valid: false },
          { ...textPreset("preset-disabled", "Disabled Preset"), is_enabled: false },
          {
            ...textPreset("preset-unavailable", "Unavailable Preset"),
            catalog_available: false,
          },
        ]}
        presetsVersion={0}
      />,
    );

    const row = getTaskRow("taskTypes.main_chat");
    await user.click(
      within(row).getByRole("combobox", {
        name: "taskTypes.main_chat - selectPreset",
      }),
    );

    expect(await screen.findByRole("option", { name: /Ready Preset/ })).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: /Invalid Preset/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("option", { name: /Disabled Preset/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("option", { name: /Unavailable Preset/ })).not.toBeInTheDocument();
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
        presets={[textPreset("preset-chat", "Chat Default")]}
        presetsVersion={0}
      />,
    );

    const row = getTaskRow("taskTypes.main_chat");
    await user.click(
      within(row).getByRole("combobox", {
        name: "taskTypes.main_chat - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: /Chat Default/ }));
    await user.click(within(row).getByRole("button", { name: "save" }));

    const alert = await within(row).findByRole("alert", { name: "defaultSaveFailed" });
    expect(alert).toHaveAccessibleDescription("admin default denied");
    expect(alert).toHaveAttribute("aria-live", "assertive");
  });

  it("shows loading skeletons instead of empty preset warnings while presets are loading", () => {
    render(
      <ModelTaskDefaultsSection
        presets={[]}
        presetsVersion={0}
        presetsLoading={true}
      />,
    );

    expect(screen.queryByText("noMatchingPresets")).not.toBeInTheDocument();
    expect(document.querySelector('[aria-busy="true"]')).toBeInTheDocument();
  });

  it("surfaces presetsError inline and suppresses misleading empty-preset copy", () => {
    render(
      <ModelTaskDefaultsSection
        presets={[]}
        presetsVersion={0}
        presetsError="admin preset registry unavailable"
      />,
    );

    const alert = screen.getByRole("alert", { name: "defaultLoadFailed" });
    expect(alert).toHaveAccessibleDescription("admin preset registry unavailable");
    expect(screen.queryByText("noMatchingPresets")).not.toBeInTheDocument();
  });

  it("clears a configured task default via explicit button and confirmation dialog", async () => {
    const user = userEvent.setup();
    mocks.defaults = [
      {
        id: "default-chat",
        task_type: "main_chat",
        model_preset_id: "preset-chat",
        preset_name: "Chat Default",
        provider: "openai",
        model_name: "gpt-5.6-terra",
        preset_type: "text",
        is_configured: true,
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ];

    render(
      <ModelTaskDefaultsSection
        presets={[textPreset("preset-chat", "Chat Default")]}
        presetsVersion={0}
      />,
    );

    const row = getTaskRow("taskTypes.main_chat");
    await user.click(within(row).getByRole("button", { name: "clearDefault" }));
    expect(mocks.clear).not.toHaveBeenCalled();

    const confirmDialog = await screen.findByRole("alertdialog");
    await user.click(within(confirmDialog).getByRole("button", { name: "clearDefault" }));

    await waitFor(() => {
      expect(mocks.clear).toHaveBeenCalledWith("main_chat");
    });
    expect(mocks.refresh).toHaveBeenCalledTimes(1);
  });

  it("renders clear-default failures inside the open confirmation dialog and clears on reopen", async () => {
    const user = userEvent.setup();
    mocks.clear.mockRejectedValueOnce(new Error("task default locked"));
    mocks.defaults = [
      {
        id: "default-chat",
        task_type: "main_chat",
        model_preset_id: "preset-chat",
        preset_name: "Chat Default",
        provider: "openai",
        model_name: "gpt-5.6-terra",
        preset_type: "text",
        is_configured: true,
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ];

    render(
      <ModelTaskDefaultsSection
        presets={[textPreset("preset-chat", "Chat Default")]}
        presetsVersion={0}
      />,
    );

    const row = getTaskRow("taskTypes.main_chat");
    await user.click(within(row).getByRole("button", { name: "clearDefault" }));
    const confirmDialog = await screen.findByRole("alertdialog");
    await user.click(within(confirmDialog).getByRole("button", { name: "clearDefault" }));

    const alert = await within(confirmDialog).findByRole("alert", {
      name: "clearDefaultFailed",
    });
    expect(alert).toHaveAccessibleDescription("task default locked");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(within(row).queryByRole("alert", { name: "clearDefaultFailed" })).not.toBeInTheDocument();

    // Closing and reopening clears the stale dialog error
    await user.click(within(confirmDialog).getByRole("button", { name: "cancel" }));
    await waitFor(() => {
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    });
    await user.click(within(row).getByRole("button", { name: "clearDefault" }));
    const reopenedDialog = await screen.findByRole("alertdialog");
    expect(
      within(reopenedDialog).queryByRole("alert", { name: "clearDefaultFailed" }),
    ).not.toBeInTheDocument();
  });
});
