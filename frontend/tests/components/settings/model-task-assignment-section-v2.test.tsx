import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  profiles: [] as Array<Record<string, unknown>>,
  presets: [] as Array<Record<string, unknown>>,
  refreshProfiles: vi.fn(),
  refreshPresets: vi.fn(),
  api: vi.fn(),
}));

vi.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
}));

vi.mock("@/hooks/use-providers", () => ({
  useModelProfiles: () => ({
    profiles: mocks.profiles,
    loading: false,
    error: null,
    refresh: mocks.refreshProfiles,
  }),
}));

vi.mock("@/hooks/use-model-presets", () => ({
  useModelPresets: () => ({
    presets: mocks.presets,
    loading: false,
    error: null,
    refresh: mocks.refreshPresets,
  }),
}));

vi.mock("@/lib/api", () => ({
  ApiError: class ApiError extends Error {},
  api: (...args: unknown[]) => mocks.api(...args),
}));

import { ModelTaskAssignmentSectionV2 } from "@/components/settings/model-task-assignment-section-v2";

const automaticConfig = {
  temperature: null,
  top_p: null,
  max_tokens: 8192,
  reasoning_effort: null,
  thinking_mode: "auto",
};

describe("ModelTaskAssignmentSectionV2", () => {
  beforeEach(() => {
    mocks.profiles = ["main_chat", "diary", "moment"].map((taskType) => ({
      task_type: taskType,
      assignment_mode: "follow_admin",
      effective_preset_id: "preset-default",
      admin_preset_id: "preset-default",
      generation_config: automaticConfig,
    }));
    mocks.presets = [
      {
        id: "preset-default",
        name: "Default Model",
        provider: "openai",
        model_name: "gpt-default",
        preset_type: "text",
        max_output_tokens: 8192,
        capabilities: { temperature: true, top_p: true },
      },
      {
        id: "preset-reasoning",
        name: "Reasoning Model",
        provider: "openai",
        model_name: "gpt-reasoning",
        preset_type: "text",
        max_output_tokens: 32768,
        capabilities: {
          temperature: false,
          top_p: false,
          reasoning: true,
          thinking: true,
          reasoning_efforts: ["low", "medium", "high"],
        },
      },
    ];
    mocks.api.mockReset().mockResolvedValue(undefined);
    mocks.refreshProfiles.mockReset().mockResolvedValue(undefined);
    mocks.refreshPresets.mockReset();
  });

  it("renders independent chat, diary, and moment task settings", () => {
    render(<ModelTaskAssignmentSectionV2 />);

    expect(screen.getByText("taskTypes.main_chat")).toBeInTheDocument();
    expect(screen.getByText("taskTypes.diary")).toBeInTheDocument();
    expect(screen.getByText("taskTypes.moment")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "applyModelSettings" })).toHaveLength(3);
  });

  it("uses unique labels for every task generation control", () => {
    render(<ModelTaskAssignmentSectionV2 />);

    const temperatureInputs = screen.getAllByRole("spinbutton", { name: "modelTemperature" });
    expect(temperatureInputs).toHaveLength(3);
    expect(new Set(temperatureInputs.map((input) => input.id)).size).toBe(3);
  });

  it("applies a model switch and all five generation settings atomically", async () => {
    const user = userEvent.setup();
    render(<ModelTaskAssignmentSectionV2 />);

    await user.click(screen.getByRole("combobox", { name: "taskTypes.main_chat" }));
    await user.click(await screen.findByRole("option", { name: /Reasoning Model/ }));
    await user.click(screen.getAllByRole("button", { name: "applyModelSettings" })[0]);

    await waitFor(() => expect(mocks.api).toHaveBeenCalledTimes(1));
    expect(mocks.api).toHaveBeenCalledWith("/v1/settings/models/main_chat", {
      method: "PATCH",
      body: JSON.stringify({
        assignment_mode: "custom",
        model_preset_id: "preset-reasoning",
        generation_config: {
          temperature: null,
          top_p: null,
          max_tokens: 32768,
          reasoning_effort: null,
          thinking_mode: "auto",
        },
      }),
    });
  });

  it("keeps diary configuration isolated from the other tasks", async () => {
    const user = userEvent.setup();
    render(<ModelTaskAssignmentSectionV2 />);

    const temperatureInputs = screen.getAllByRole("spinbutton", { name: "modelTemperature" });
    await user.type(temperatureInputs[1], "0.4");
    await user.click(screen.getAllByRole("button", { name: "applyModelSettings" })[1]);

    await waitFor(() => expect(mocks.api).toHaveBeenCalledTimes(1));
    expect(mocks.api.mock.calls[0][0]).toBe("/v1/settings/models/diary");
    expect(JSON.parse(mocks.api.mock.calls[0][1].body)).toMatchObject({
      assignment_mode: "follow_admin",
      model_preset_id: null,
      generation_config: { temperature: 0.4 },
    });
  });

  it("clears legacy task overrides that the effective model does not support", async () => {
    const user = userEvent.setup();
    mocks.profiles[0] = {
      ...mocks.profiles[0],
      generation_config: {
        temperature: 0.85,
        top_p: 0.95,
        max_tokens: 8192,
        reasoning_effort: "high",
        thinking_mode: "enabled",
      },
    };
    mocks.presets[0] = {
      ...mocks.presets[0],
      capabilities: {
        temperature: false,
        top_p: false,
        reasoning: false,
        thinking: false,
      },
    };

    render(<ModelTaskAssignmentSectionV2 />);

    const temperature = screen.getAllByRole("spinbutton", { name: "modelTemperature" })[0];
    expect(temperature).toBeDisabled();
    expect(temperature).toHaveValue(null);

    await user.click(screen.getAllByRole("button", { name: "applyModelSettings" })[0]);

    await waitFor(() => expect(mocks.api).toHaveBeenCalledTimes(1));
    expect(JSON.parse(mocks.api.mock.calls[0][1].body)).toMatchObject({
      generation_config: {
        temperature: null,
        top_p: null,
        max_tokens: 8192,
        reasoning_effort: null,
        thinking_mode: "auto",
      },
    });
  });
});
