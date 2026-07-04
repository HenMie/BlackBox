import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  profiles: [] as Array<Record<string, unknown>>,
  profilesError: "",
  presets: [] as Array<Record<string, unknown>>,
  presetsError: "",
  refreshProfiles: vi.fn(),
  refreshPresets: vi.fn(),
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

import { ModelTaskAssignmentSectionV2 } from "@/components/settings/model-task-assignment-section-v2";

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

  it("blocks the assignment table when model profile loading fails with no cached profiles", async () => {
    const user = userEvent.setup();
    mocks.profiles = [];
    mocks.profilesError = "model routes unavailable";

    render(<ModelTaskAssignmentSectionV2 presetsVersion={0} />);

    expect(screen.getByRole("alert")).toHaveTextContent("model routes unavailable");
    expect(screen.queryByText("bulkReviewTitle")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "retryLoad" }));
    expect(mocks.refreshProfiles).toHaveBeenCalledTimes(1);
  });

  it("blocks the assignment table when preset loading fails with no cached presets", async () => {
    const user = userEvent.setup();
    mocks.presets = [];
    mocks.presetsError = "preset registry unavailable";

    render(<ModelTaskAssignmentSectionV2 presetsVersion={0} />);

    expect(screen.getByRole("alert")).toHaveTextContent("preset registry unavailable");
    expect(screen.queryByText("addPresetFirst")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "retryLoad" }));
    expect(mocks.refreshPresets).toHaveBeenCalledTimes(1);
  });
});
