import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("@/components/settings/model-preset-section", () => ({
  ModelPresetSection: () => <div data-testid="preset-library">preset-library</div>,
}));

vi.mock("@/components/settings/model-task-assignment-section-v2", () => ({
  ModelTaskAssignmentSectionV2: () => <div data-testid="assignment-workspace">assignment-workspace</div>,
}));

import { ModelsWorkspacePanel } from "@/components/settings/models-workspace-panel";

describe("ModelsWorkspacePanel", () => {
  it("renders intro, preset library card, and assignment workspace in order", () => {
    render(<ModelsWorkspacePanel />);

    expect(screen.getByRole("heading", { name: "modelsWorkspaceTitle" })).toBeInTheDocument();
    expect(screen.getByText("modelsWorkspaceDesc")).toBeInTheDocument();
    expect(screen.getByText("modelsWorkspacePresetLibraryTitle")).toBeInTheDocument();
    expect(screen.getByText("modelsWorkspacePresetLibraryDesc")).toBeInTheDocument();
    expect(screen.getByTestId("preset-library")).toBeInTheDocument();
    expect(screen.getByTestId("assignment-workspace")).toBeInTheDocument();
  });
});
