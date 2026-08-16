import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { TableFillPreview } from "@/components/memory/table-fill-preview";

describe("TableFillPreview", () => {
  it("announces generation ledger warnings while preserving suggestions", () => {
    render(
      <TableFillPreview
        open
        onOpenChange={vi.fn()}
        response={{
          instructions: [{ op: "insert", table: "tasks", data: { title: "Call Alice" } }],
          token_usage_recorded: false,
          warnings: ["token_usage_ledger_write_failed"],
        }}
        onApply={vi.fn()}
        applying={false}
        applyResult={null}
        error={null}
      />,
    );

    const warning = screen.getByRole("status", { name: "tableFillGenerationWarning" });
    expect(warning).toHaveAccessibleDescription("tableFillTokenUsageWarning");
    expect(screen.getByText("Call Alice")).toBeInTheDocument();
  });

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
        applyResult={{
          status: "partial_error",
          results: [{ index: 0, success: false, error: "row locked" }],
          embedding_results: [],
        }}
        error={null}
      />,
    );

    const alert = screen.getByRole("alert", { name: "tableFillRowError" });
    expect(alert).toHaveAccessibleDescription("row locked");
    expect(alert).toHaveAttribute("aria-live", "assertive");
  });

  it("announces embedding failures without misreporting the saved record", () => {
    render(
      <TableFillPreview
        open
        onOpenChange={vi.fn()}
        response={{
          instructions: [
            {
              op: "insert",
              table: "tasks",
              data: { title: "Call Alice" },
            },
          ],
        }}
        onApply={vi.fn()}
        applying={false}
        applyResult={{
          status: "partial_error",
          results: [{ index: 0, success: true, record_id: "task-123456" }],
          embedding_results: [
            {
              index: 0,
              table: "tasks",
              record_id: "task-123456",
              status: "embedding_error",
              embedding_dim: null,
              token_usage_recorded: false,
              embedding_written: false,
              error: "embedding provider unavailable",
              warnings: [],
            },
          ],
        }}
        error={null}
      />,
    );

    const alert = screen.getByRole("alert", { name: "tableFillEmbeddingError" });
    expect(alert).toHaveAccessibleDescription("embedding provider unavailable");
    expect(screen.getByRole("status")).toHaveTextContent("tableFillEmbeddingPartialFail");
  });

  it("announces embedding warnings without marking the apply result failed", () => {
    render(
      <TableFillPreview
        open
        onOpenChange={vi.fn()}
        response={{
          instructions: [{ op: "insert", table: "tasks", data: { title: "Call Alice" } }],
        }}
        onApply={vi.fn()}
        applying={false}
        applyResult={{
          status: "ok",
          results: [{ index: 0, success: true, record_id: "task-123456" }],
          embedding_results: [
            {
              index: 0,
              table: "tasks",
              record_id: "task-123456",
              status: "embedded",
              embedding_dim: 3,
              token_usage_recorded: false,
              embedding_written: true,
              warnings: ["usage ledger unavailable"],
            },
          ],
        }}
        error={null}
      />,
    );

    const warning = screen.getByRole("status", { name: "tableFillEmbeddingWarning" });
    expect(warning).toHaveAccessibleDescription("usage ledger unavailable");
    expect(warning).toHaveAttribute("aria-live", "polite");
    expect(screen.getByText("applySuccess")).toBeInTheDocument();
  });

  it("announces a skipped embedding as a warning instead of an indexing failure", () => {
    render(
      <TableFillPreview
        open
        onOpenChange={vi.fn()}
        response={{
          instructions: [{ op: "insert", table: "tasks", data: { title: "" } }],
        }}
        onApply={vi.fn()}
        applying={false}
        applyResult={{
          status: "ok",
          results: [{ index: 0, success: true, record_id: "task-123456" }],
          embedding_results: [
            {
              index: 0,
              table: "tasks",
              record_id: "task-123456",
              status: "skipped",
              embedding_dim: null,
              token_usage_recorded: false,
              embedding_written: false,
              error: "embedding text is empty",
              warnings: [],
            },
          ],
        }}
        error={null}
      />,
    );

    expect(screen.queryByRole("alert", { name: "tableFillEmbeddingError" })).not.toBeInTheDocument();
    expect(
      screen.getByRole("status", { name: "tableFillEmbeddingWarning" }),
    ).toHaveAccessibleDescription("embedding text is empty");
    expect(screen.getByText("applySuccess")).toBeInTheDocument();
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
        applyResult={{
          status: "ok",
          results: [{ index: 0, success: true }],
          embedding_results: [],
        }}
        error={null}
      />,
    );

    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("applySuccess");
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(status).toHaveAttribute("aria-atomic", "true");
  });

  it("offers retry when any instruction lacks a successful result", () => {
    const onRetryFailed = vi.fn();
    render(
      <TableFillPreview
        open
        onOpenChange={vi.fn()}
        response={{
          instructions: [
            { op: "insert", table: "tasks", data: { title: "Saved" } },
            { op: "insert", table: "tasks", data: { title: "Unresolved" } },
          ],
        }}
        onApply={vi.fn()}
        onRetryFailed={onRetryFailed}
        applying={false}
        applyResult={{
          status: "partial_error",
          results: [{ index: 0, success: true }],
          embedding_results: [],
        }}
        error={null}
      />,
    );

    expect(screen.getByRole("status")).toHaveTextContent("applyPartialFail");
    fireEvent.click(screen.getByRole("button", { name: "fillRetryFailed" }));
    expect(onRetryFailed).toHaveBeenCalledTimes(1);
    expect(screen.getAllByRole("button", { name: "close" })).toHaveLength(2);
  });

  it("announces apply progress instead of generation progress", () => {
    const onOpenChange = vi.fn();
    render(
      <TableFillPreview
        open
        onOpenChange={onOpenChange}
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
    expect(screen.getByRole("button", { name: "cancelChanges" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "close" })).not.toBeInTheDocument();

    fireEvent.keyDown(document, { key: "Escape" });
    expect(onOpenChange).not.toHaveBeenCalled();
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
