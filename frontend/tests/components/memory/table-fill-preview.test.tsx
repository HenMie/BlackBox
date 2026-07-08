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
    const sideAccentSelector = [".border", "l", "4"].join("-");
    expect(baseElement.querySelector(sideAccentSelector)).not.toBeInTheDocument();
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

  it("announces apply result summaries", () => {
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
        applyResult={{ results: [{ index: 0, success: true }] }}
        error={null}
      />,
    );

    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("applySuccess");
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(status).toHaveAttribute("aria-atomic", "true");
  });

  it("announces apply progress instead of generation progress", () => {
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
        applying
        applyResult={null}
        error={null}
      />,
    );

    const applyButton = screen.getByRole("button", { name: "applying" });
    expect(applyButton).toBeDisabled();
    expect(applyButton).toHaveAttribute("aria-busy", "true");
    expect(applyButton).toHaveAttribute("aria-live", "polite");
    expect(applyButton).toHaveAttribute("aria-atomic", "true");
    expect(applyButton.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
    expect(screen.queryByRole("button", { name: "generating" })).not.toBeInTheDocument();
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
