import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("@/components/settings/model-task-assignment-section-v2", () => ({
  ModelTaskAssignmentSectionV2: () => <div data-testid="assignment-workspace">assignment-workspace</div>,
}));

import { ModelsWorkspacePanel } from "@/components/settings/models-workspace-panel";

describe("ModelsWorkspacePanel", () => {
  it("renders personal task defaults without ordinary-user model management", () => {
    render(<ModelsWorkspacePanel />);

    expect(screen.getByRole("heading", { name: "modelsWorkspaceTitle" })).toBeInTheDocument();
    expect(screen.getByText("modelsWorkspaceDesc")).toBeInTheDocument();
    expect(screen.queryByText("modelsWorkspacePresetLibraryTitle")).not.toBeInTheDocument();
    expect(screen.queryByTestId("preset-library")).not.toBeInTheDocument();
    expect(screen.getByTestId("assignment-workspace")).toBeInTheDocument();
  });
});
