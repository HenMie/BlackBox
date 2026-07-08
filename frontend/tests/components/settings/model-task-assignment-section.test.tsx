import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ModelTaskAssignmentSection } from "@/components/settings/model-task-assignment-section";

const mocks = vi.hoisted(() => ({
  profiles: [] as Array<Record<string, unknown>>,
  presets: [] as Array<Record<string, unknown>>,
  presetsError: "",
  refreshProfiles: vi.fn(),
  refreshPresets: vi.fn(),
  api: vi.fn(),
}));

vi.mock("@/hooks/use-providers", () => ({
  PROVIDERS: [
    { key: "openai", label: "OpenAI" },
    { key: "gemini", label: "Gemini" },
  ],
  useModelProfiles: () => ({
    profiles: mocks.profiles,
    loading: false,
    refresh: mocks.refreshProfiles,
  }),
}));

vi.mock("@/hooks/use-model-presets", () => ({
  filterPresetsByType: (presets: Array<Record<string, unknown>>, type: string) =>
    presets.filter((preset) => preset.preset_type === type),
  useModelPresets: () => ({
    presets: mocks.presets,
    loading: false,
    error: mocks.presetsError,
    refresh: mocks.refreshPresets,
  }),
}));

vi.mock("@/lib/api", () => ({
  ApiError: class ApiError extends Error {
    constructor(message: string) {
      super(message);
      this.name = "ApiError";
    }
  },
  api: (...args: unknown[]) => mocks.api(...args),
}));

function getTaskCard(label: string) {
  const title = screen.getByText(label);
  const card = title.closest("[class*='rounded-2xl']");
  if (!card) {
    throw new Error(`Unable to find card for ${label}`);
  }
  return card;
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

describe("ModelTaskAssignmentSection", () => {
  beforeEach(() => {
    mocks.profiles = [];
    mocks.presets = [
      {
        id: "preset-embed",
        name: "Embed Default",
        provider: "openai",
        model_name: "text-embedding-3-large",
        preset_type: "embedding",
      },
      {
        id: "preset-text",
        name: "Chat Default",
        provider: "openai",
        model_name: "gpt-4o-mini",
        preset_type: "text",
      },
    ];
    mocks.presetsError = "";
    mocks.refreshProfiles.mockReset();
    mocks.refreshPresets.mockReset();
    mocks.api.mockReset().mockResolvedValue(undefined);
  });

  it("shows follow-admin state when user has no manual override", () => {
    mocks.profiles = [
      {
        id: null,
        task_type: "embedding",
        assignment_mode: "follow_admin",
        provider: "openai",
        model: "text-embedding-3-large",
        config: null,
        effective_preset_id: "preset-embed",
        effective_preset_name: "Embed Default",
        admin_preset_id: "preset-embed",
        admin_preset_name: "Embed Default",
        is_admin_default_configured: true,
        is_legacy_custom_config: false,
        created_at: null,
        updated_at: null,
      },
    ];

    render(<ModelTaskAssignmentSection presetsVersion={0} />);

    const card = getTaskCard("taskTypes.embedding");
    expect(within(card).getByText(/followingAdmin/)).toBeInTheDocument();
    expect(
      within(card).getByRole("combobox", {
        name: "taskTypes.embedding - selectPreset",
      }),
    ).toHaveTextContent("followAdmin");
  });

  it("announces preset load failures", () => {
    mocks.presetsError = "preset library unavailable";

    render(<ModelTaskAssignmentSection presetsVersion={0} />);

    expect(screen.getByRole("alert")).toHaveTextContent(
      "preset library unavailable",
    );
  });

  it("saves follow-admin mode explicitly", async () => {
    const user = userEvent.setup();
    const saveRequest = createDeferred<unknown>();
    mocks.profiles = [
      {
        id: "profile-embed",
        task_type: "embedding",
        assignment_mode: "custom",
        provider: "openai",
        model: "text-embedding-3-large",
        config: { model_preset_id: "preset-embed" },
        effective_preset_id: "preset-embed",
        effective_preset_name: "Embed Default",
        admin_preset_id: "preset-embed",
        admin_preset_name: "Embed Default",
        is_admin_default_configured: true,
        is_legacy_custom_config: false,
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ];
    mocks.api.mockReturnValueOnce(saveRequest.promise);

    render(<ModelTaskAssignmentSection presetsVersion={0} />);

    const card = getTaskCard("taskTypes.embedding");
    const combo = within(card).getByRole("combobox", {
      name: "taskTypes.embedding - selectPreset",
    });
    await user.click(combo);
    await user.click(await screen.findByRole("option", { name: "followAdmin" }));
    await user.click(within(card).getByRole("button", { name: "save" }));

    const savingButton = await within(card).findByRole("button", { name: "saving" });
    expect(savingButton).toBeDisabled();
    expect(savingButton).toHaveAttribute("aria-busy", "true");
    expect(savingButton).toHaveAttribute("aria-live", "polite");
    expect(savingButton).toHaveAttribute("aria-atomic", "true");
    expect(savingButton.querySelector(".animate-spin")).toHaveAttribute("aria-hidden", "true");

    saveRequest.resolve(undefined);

    await waitFor(() => {
      expect(mocks.api).toHaveBeenCalledWith("/v1/settings/models/embedding", {
        method: "PATCH",
        body: JSON.stringify({ assignment_mode: "follow_admin" }),
      });
    });
  });

  it("disables follow-admin selection when admin default is not configured", async () => {
    const user = userEvent.setup();
    mocks.profiles = [
      {
        id: "profile-embed",
        task_type: "embedding",
        assignment_mode: "custom",
        provider: "openai",
        model: "text-embedding-3-large",
        config: { model_preset_id: "preset-embed" },
        effective_preset_id: "preset-embed",
        effective_preset_name: "Embed Default",
        admin_preset_id: null,
        admin_preset_name: null,
        is_admin_default_configured: false,
        is_legacy_custom_config: false,
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ];

    render(<ModelTaskAssignmentSection presetsVersion={0} />);

    const card = getTaskCard("taskTypes.embedding");
    await user.click(
      within(card).getByRole("combobox", {
        name: "taskTypes.embedding - selectPreset",
      }),
    );

    const option = await screen.findByRole("option", { name: "followAdmin" });
    expect(option).toHaveAttribute("data-disabled");
  });

  it("shows concrete save failures as alerts", async () => {
    const user = userEvent.setup();
    mocks.profiles = [
      {
        id: "profile-embed",
        task_type: "embedding",
        assignment_mode: "custom",
        provider: "openai",
        model: "text-embedding-3-large",
        config: { model_preset_id: "preset-embed" },
        effective_preset_id: "preset-embed",
        effective_preset_name: "Embed Default",
        admin_preset_id: "preset-embed",
        admin_preset_name: "Embed Default",
        is_admin_default_configured: true,
        is_legacy_custom_config: false,
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ];
    mocks.api.mockRejectedValueOnce(new Error("legacy assignment denied"));

    render(<ModelTaskAssignmentSection presetsVersion={0} />);

    const card = getTaskCard("taskTypes.embedding");
    const combo = within(card).getByRole("combobox", {
      name: "taskTypes.embedding - selectPreset",
    });
    await user.click(combo);
    await user.click(await screen.findByRole("option", { name: "followAdmin" }));
    await user.click(within(card).getByRole("button", { name: "save" }));

    expect(await within(card).findByRole("alert")).toHaveTextContent(
      "legacy assignment denied",
    );
  });
});
