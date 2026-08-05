import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  profiles: [] as Array<Record<string, unknown>>,
  profilesError: "",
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
    error: mocks.profilesError,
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

import { ModelTaskAssignmentSectionV2 } from "@/components/settings/model-task-assignment-section-v2";

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("ModelTaskAssignmentSectionV2", () => {
  beforeEach(() => {
    mocks.profiles = [
      {
        task_type: "main_chat",
        assignment_mode: "follow_admin",
        provider: "openai",
        model: "gpt-4o-mini",
      },
      {
        task_type: "embedding",
        assignment_mode: "custom",
        provider: "openai",
        model: "text-embedding-3-large",
      },
    ];
    mocks.presets = [
      {
        id: "preset-text",
        name: "Chat Default",
        provider: "openai",
        model_name: "gpt-4o-mini",
        preset_type: "text",
      },
      {
        id: "preset-embed",
        name: "Embed Default",
        provider: "openai",
        model_name: "text-embedding-3-large",
        preset_type: "embedding",
      },
    ];
    mocks.profilesError = "";
    mocks.presetsError = "";
    mocks.refreshProfiles.mockReset();
    mocks.refreshPresets.mockReset();
    mocks.api.mockReset().mockResolvedValue(undefined);
  });

  it("renders workspace copy and task descriptions", () => {
    render(<ModelTaskAssignmentSectionV2 presetsVersion={0} />);

    expect(screen.getByText("modelAssignmentWorkspaceTitle")).toBeInTheDocument();
    expect(screen.getByText("modelAssignmentWorkspaceHint")).toBeInTheDocument();
    expect(screen.getByText("bulkReviewTitle")).toBeInTheDocument();
    expect(screen.getByText("bulkReviewDesc")).toBeInTheDocument();
    expect(screen.getAllByText("taskTypeDescriptions.main_chat").length).toBeGreaterThan(0);
    expect(screen.getAllByText("currentSelectionLabel").length).toBeGreaterThan(0);
  });

  it("renders grouped mobile summaries with task counts", () => {
    render(<ModelTaskAssignmentSectionV2 presetsVersion={0} />);

    expect(screen.getByRole("region", { name: "modelAssignmentGroupsLabel" })).toBeInTheDocument();
    expect(screen.getByText("groupDescriptions.coreChat")).toBeInTheDocument();
    expect(screen.getByText("groupDescriptions.memorySystem")).toBeInTheDocument();
  });

  it("names task preset selectors with task context", () => {
    render(<ModelTaskAssignmentSectionV2 presetsVersion={0} />);

    const desktopRegion = screen.getByRole("region", { name: "bulkReviewTitle" });
    expect(
      within(desktopRegion).getByRole("combobox", {
        name: "taskTypes.main_chat - selectPreset",
      }),
    ).toBeInTheDocument();
    expect(
      within(desktopRegion).getByRole("combobox", {
        name: "taskTypes.embedding - selectPreset",
      }),
    ).toBeInTheDocument();
  });

  it("keeps cached assignment views available when refreshes fail", async () => {
    const user = userEvent.setup();
    mocks.profilesError = "profile refresh failed";
    mocks.presetsError = "preset refresh failed";

    render(<ModelTaskAssignmentSectionV2 presetsVersion={0} />);

    expect(screen.getByRole("region", { name: "bulkReviewTitle" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "modelAssignmentGroupsLabel" })).toBeInTheDocument();

    const profilesAlert = screen.getByRole("alert", {
      name: "modelAssignmentPartialLoadErrorTitle: modelAssignmentProfilesLoadErrorLabel",
    });
    expect(profilesAlert).toHaveAccessibleDescription(
      "modelAssignmentPartialLoadErrorDesc profile refresh failed",
    );
    const presetsAlert = screen.getByRole("alert", {
      name: "modelAssignmentPartialLoadErrorTitle: modelAssignmentPresetsLoadErrorLabel",
    });
    expect(presetsAlert).toHaveAccessibleDescription(
      "modelAssignmentPartialLoadErrorDesc preset refresh failed",
    );

    const retryButtons = screen.getAllByRole("button", { name: "retryLoad" });
    await user.click(retryButtons[0]);
    await user.click(retryButtons[1]);

    expect(mocks.refreshProfiles).toHaveBeenCalledTimes(1);
    expect(mocks.refreshPresets).toHaveBeenCalledTimes(1);
  });

  it("names the bulk save pending state", async () => {
    const user = userEvent.setup();
    const saveRequest = createDeferred<unknown>();
    mocks.api.mockReturnValueOnce(saveRequest.promise);

    render(<ModelTaskAssignmentSectionV2 presetsVersion={0} />);

    const desktopRegion = screen.getByRole("region", { name: "bulkReviewTitle" });
    await user.click(
      within(desktopRegion).getByRole("combobox", {
        name: "taskTypes.main_chat - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: /Chat Default/ }));
    await user.click(within(desktopRegion).getByRole("button", { name: "save (1)" }));

    const savingButton = await within(desktopRegion).findByRole("button", { name: "saving" });
    expect(savingButton).toBeDisabled();
    expect(savingButton).toHaveAttribute("aria-busy", "true");
    expect(savingButton).toHaveAttribute("aria-live", "polite");
    expect(savingButton).toHaveAttribute("aria-atomic", "true");
    expect(savingButton.querySelector(".animate-spin")).toHaveAttribute("aria-hidden", "true");

    saveRequest.resolve(undefined);

    await waitFor(() => {
      expect(mocks.api).toHaveBeenCalledWith("/v1/settings/models/main_chat", {
        method: "PATCH",
        body: JSON.stringify({ assignment_mode: "custom", model_preset_id: "preset-text" }),
      });
    });
  });

  it("preserves bulk edits made while an earlier save is in flight", async () => {
    const user = userEvent.setup();
    const saveRequest = createDeferred<unknown>();
    mocks.api.mockReturnValueOnce(saveRequest.promise);

    render(<ModelTaskAssignmentSectionV2 presetsVersion={0} />);

    const desktopRegion = screen.getByRole("region", { name: "bulkReviewTitle" });
    await user.click(
      within(desktopRegion).getByRole("combobox", {
        name: "taskTypes.main_chat - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: /Chat Default/ }));
    await user.click(within(desktopRegion).getByRole("button", { name: "save (1)" }));

    expect(await within(desktopRegion).findByRole("button", { name: "saving" })).toHaveAttribute(
      "aria-busy",
      "true",
    );

    await user.click(
      within(desktopRegion).getByRole("combobox", {
        name: "taskTypes.embedding - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: /Embed Default/ }));

    await act(async () => {
      saveRequest.resolve(undefined);
      await saveRequest.promise;
      await Promise.resolve();
    });

    await waitFor(() => {
      expect(within(desktopRegion).getByRole("button", { name: "save (1)" })).toBeEnabled();
    });
    expect(mocks.api).toHaveBeenCalledTimes(1);
    expect(mocks.api).toHaveBeenCalledWith("/v1/settings/models/main_chat", {
      method: "PATCH",
      body: JSON.stringify({ assignment_mode: "custom", model_preset_id: "preset-text" }),
    });
  });

  it("shows the concrete bulk save failure", async () => {
    const user = userEvent.setup();
    mocks.api.mockRejectedValueOnce(new Error("assignment route denied"));

    render(<ModelTaskAssignmentSectionV2 presetsVersion={0} />);

    const desktopRegion = screen.getByRole("region", { name: "bulkReviewTitle" });
    await user.click(
      within(desktopRegion).getByRole("combobox", {
        name: "taskTypes.main_chat - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: /Chat Default/ }));
    await user.click(within(desktopRegion).getByRole("button", { name: "save (1)" }));

    const alert = await within(desktopRegion).findByRole("alert", {
      name: "modelAssignmentSaveErrorTitle",
    });
    expect(alert).toHaveAccessibleDescription(
      "modelAssignmentSaveErrorDesc assignment route denied",
    );
  });

  it("keeps only failed assignments dirty after a partial bulk save", async () => {
    const user = userEvent.setup();
    const mainChatRequest = createDeferred<unknown>();
    let embeddingAttempts = 0;
    mocks.api.mockImplementation((url: string) => {
      if (url.endsWith("/main_chat")) {
        return mainChatRequest.promise;
      }
      if (url.endsWith("/embedding")) {
        embeddingAttempts += 1;
        return embeddingAttempts === 1
          ? Promise.reject(new Error("embedding route denied"))
          : Promise.resolve(undefined);
      }
      throw new Error(`Unexpected assignment URL: ${url}`);
    });

    render(<ModelTaskAssignmentSectionV2 presetsVersion={0} />);

    const desktopRegion = screen.getByRole("region", { name: "bulkReviewTitle" });
    await user.click(
      within(desktopRegion).getByRole("combobox", {
        name: "taskTypes.main_chat - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: /Chat Default/ }));
    await user.click(
      within(desktopRegion).getByRole("combobox", {
        name: "taskTypes.embedding - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: /Embed Default/ }));
    await user.click(within(desktopRegion).getByRole("button", { name: "save (2)" }));

    await waitFor(() => expect(embeddingAttempts).toBe(1));
    expect(within(desktopRegion).getByRole("button", { name: "saving" })).toBeDisabled();

    await act(async () => {
      mainChatRequest.resolve(undefined);
      await mainChatRequest.promise;
    });

    const alert = await within(desktopRegion).findByRole("alert", {
      name: "modelAssignmentSaveErrorTitle",
    });
    expect(alert).toHaveAccessibleDescription(
      "modelAssignmentPartialSaveErrorDesc taskTypes.embedding: embedding route denied",
    );
    expect(within(desktopRegion).getByRole("button", { name: "save (1)" })).toBeEnabled();
    expect(mocks.refreshProfiles).toHaveBeenCalledTimes(1);

    await user.click(within(desktopRegion).getByRole("button", { name: "save (1)" }));

    await waitFor(() => {
      expect(embeddingAttempts).toBe(2);
      expect(mocks.refreshProfiles).toHaveBeenCalledTimes(2);
    });
    expect(
      mocks.api.mock.calls.filter(([url]) => String(url).endsWith("/main_chat")),
    ).toHaveLength(1);
    expect(
      mocks.api.mock.calls.filter(([url]) => String(url).endsWith("/embedding")),
    ).toHaveLength(2);
    expect(within(desktopRegion).getByRole("button", { name: "save" })).toBeDisabled();
    expect(within(desktopRegion).queryByRole("alert")).not.toBeInTheDocument();
  });

  it("preserves a mobile row edit made while an earlier save refreshes", async () => {
    const user = userEvent.setup();
    const saveRequest = createDeferred<unknown>();
    mocks.api.mockReturnValueOnce(saveRequest.promise);
    mocks.presets = [
      ...mocks.presets,
      {
        id: "preset-text-alt",
        name: "Narration Backup",
        provider: "gemini",
        model_name: "gemini-3-flash-preview",
        preset_type: "text",
      },
    ];

    const { rerender } = render(<ModelTaskAssignmentSectionV2 presetsVersion={0} />);

    const mobileRegion = screen.getByRole("region", { name: "modelAssignmentGroupsLabel" });
    await user.click(
      within(mobileRegion).getByRole("combobox", {
        name: "taskTypes.main_chat - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: "Chat Default" }));
    const saveButton = within(mobileRegion)
      .getAllByRole("button", { name: "save" })
      .find((button) => !button.hasAttribute("disabled"));
    expect(saveButton).toBeDefined();
    await user.click(saveButton!);

    const savingButton = await within(mobileRegion).findByRole("button", { name: "saving" });
    expect(savingButton).toBeDisabled();
    expect(savingButton).toHaveAttribute("aria-busy", "true");
    expect(savingButton).toHaveAttribute("aria-live", "polite");
    expect(savingButton).toHaveAttribute("aria-atomic", "true");
    expect(savingButton.querySelector(".animate-spin")).toHaveAttribute("aria-hidden", "true");

    await user.click(
      within(mobileRegion).getByRole("combobox", {
        name: "taskTypes.main_chat - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: "Narration Backup" }));

    await act(async () => {
      saveRequest.resolve(undefined);
      await saveRequest.promise;
      await Promise.resolve();
    });

    mocks.profiles = mocks.profiles.map((profile) =>
      profile.task_type === "main_chat"
        ? {
          ...profile,
          assignment_mode: "custom",
          provider: "openai",
          model: "gpt-4o-mini",
          effective_preset_id: "preset-text",
        }
        : profile,
    );

    rerender(<ModelTaskAssignmentSectionV2 presetsVersion={0} />);

    const refreshedMobileRegion = screen.getByRole("region", {
      name: "modelAssignmentGroupsLabel",
    });
    expect(
      within(refreshedMobileRegion).getByRole("combobox", {
        name: "taskTypes.main_chat - selectPreset",
      }),
    ).toHaveTextContent("Narration Backup");
    expect(
      within(refreshedMobileRegion)
        .getAllByRole("button", { name: "save" })
        .some((button) => !button.hasAttribute("disabled")),
    ).toBe(true);
  });

  it("announces concrete mobile row save failures", async () => {
    const user = userEvent.setup();
    mocks.api.mockRejectedValueOnce(new Error("mobile assignment rejected"));

    render(<ModelTaskAssignmentSectionV2 presetsVersion={0} />);

    const mobileRegion = screen.getByRole("region", { name: "modelAssignmentGroupsLabel" });
    await user.click(
      within(mobileRegion).getByRole("combobox", {
        name: "taskTypes.main_chat - selectPreset",
      }),
    );
    await user.click(await screen.findByRole("option", { name: "Chat Default" }));
    const saveButton = within(mobileRegion)
      .getAllByRole("button", { name: "save" })
      .find((button) => !button.hasAttribute("disabled"));
    expect(saveButton).toBeDefined();
    await user.click(saveButton!);

    const alert = await within(mobileRegion).findByRole("alert", {
      name: "modelAssignmentMobileSaveErrorTitle",
    });
    expect(alert).toHaveAccessibleDescription(
      "modelAssignmentSaveErrorDesc mobile assignment rejected",
    );
  });

  it("blocks the assignment table when model profile loading fails with no cached profiles", async () => {
    const user = userEvent.setup();
    mocks.profiles = [];
    mocks.profilesError = "model routes unavailable";

    render(<ModelTaskAssignmentSectionV2 presetsVersion={0} />);

    const alert = screen.getByRole("alert", { name: "modelAssignmentLoadErrorTitle" });
    expect(alert).toHaveAccessibleDescription(
      "modelAssignmentLoadErrorDesc model routes unavailable",
    );
    expect(screen.queryByText("bulkReviewTitle")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "retryLoad" }));
    expect(mocks.refreshProfiles).toHaveBeenCalledTimes(1);
  });

  it("blocks the assignment table when preset loading fails with no cached presets", async () => {
    const user = userEvent.setup();
    mocks.presets = [];
    mocks.presetsError = "preset registry unavailable";

    render(<ModelTaskAssignmentSectionV2 presetsVersion={0} />);

    const alert = screen.getByRole("alert", { name: "modelAssignmentLoadErrorTitle" });
    expect(alert).toHaveAccessibleDescription(
      "modelAssignmentLoadErrorDesc preset registry unavailable",
    );
    expect(screen.queryByText("addPresetFirst")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "retryLoad" }));
    expect(mocks.refreshPresets).toHaveBeenCalledTimes(1);
  });
});
