import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { TableFillPreview } from "@/components/memory/table-fill-preview";

describe("TableFillPreview", () => {
  it("renders operation suggestions without side-tab accent borders", () => {
    const { baseElement } = render(
      <TableFillPreview
        open
        onOpenChange={vi.fn()}
        response={{
          thought: "Apply the memory edits carefully.",
          instructions: [
            {
              op: "insert",
              table: "characters",
              data: { name: "Ada" },
            },
            {
              op: "update",
              table: "tasks",
              record_id: "task-123456",
              data: { status: "done" },
            },
            {
              op: "delete",
              table: "events",
              record_id: "event-123456",
              data: { reason: "duplicate" },
            },
          ],
        }}
        onApply={vi.fn()}
        applying={false}
        applyResult={null}
        error={null}
      />,
    );

    const insertCard = screen.getByText("Ada").closest(".rounded-md");
    const updateCard = screen.getByText("done").closest(".rounded-md");
    const deleteCard = screen.getByText("duplicate").closest(".rounded-md");

    expect(insertCard).toHaveClass("border-green-500/30", "bg-green-500/5");
    expect(updateCard).toHaveClass("border-blue-500/30", "bg-blue-500/5");
    expect(deleteCard).toHaveClass("border-red-500/30", "bg-red-500/5");
    expect(baseElement.querySelector(".border-l-4")).not.toBeInTheDocument();
  });

  it("announces failed instruction results", () => {
    render(
      <TableFillPreview
        open
        onOpenChange={vi.fn()}
        response={{
          instructions: [
            {
              op: "update",
              table: "tasks",
              record_id: "task-123456",
              data: { status: "done" },
            },
          ],
        }}
        onApply={vi.fn()}
        applying={false}
        applyResult={{ results: [{ index: 0, success: false, error: "row locked" }] }}
        error={null}
      />,
    );

    const alert = screen.getByRole("alert", { name: "tableFillRowError" });
    expect(alert).toHaveAccessibleDescription("row locked");
    expect(alert).toHaveAttribute("aria-live", "assertive");
  });

  it("announces apply failures with concrete details", () => {
    render(
      <TableFillPreview
        open
        onOpenChange={vi.fn()}
        response={{
          instructions: [
            {
              op: "insert",
              table: "characters",
              data: { name: "Ada" },
            },
          ],
        }}
        onApply={vi.fn()}
        applying={false}
        applyResult={null}
        error="table fill backend crashed"
      />,
    );

    const alert = screen.getByRole("alert", { name: "tableFillError" });
    expect(alert).toHaveAccessibleDescription("table fill backend crashed");
    expect(alert).toHaveAttribute("aria-live", "assertive");
  });
});
