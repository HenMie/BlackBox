import { describe, expect, it, vi } from "vitest";
import {
  collectAutoTableFillApplyIssues,
  notifyAutoTableFillApplyIssues,
  notifyAutoTableFillFailure,
  notifyAutoTableFillGenerationWarning,
} from "@/hooks/use-auto-table-fill";

describe("collectAutoTableFillApplyIssues", () => {
  it("collects mutation errors, embedding errors, and warnings", () => {
    expect(
      collectAutoTableFillApplyIssues({
        status: "partial_error",
        results: [
          { index: 0, success: false, error: "row locked" },
          { index: 1, success: true, record_id: "task-1" },
        ],
        embedding_results: [
          {
            index: 1,
            table: "tasks",
            record_id: "task-1",
            status: "embedding_error",
            embedding_dim: null,
            token_usage_recorded: false,
            embedding_written: false,
            error: "provider unavailable",
            warnings: ["usage ledger unavailable"],
          },
        ],
      }),
    ).toEqual({
      errors: ["row locked", "provider unavailable"],
      warnings: ["usage ledger unavailable"],
    });
  });

  it("returns separate warning-only results", () => {
    expect(
      collectAutoTableFillApplyIssues({
        status: "ok",
        results: [{ index: 0, success: true }],
        embedding_results: [
          {
            index: 0,
            table: "tasks",
            status: "embedded",
            embedding_dim: 3,
            token_usage_recorded: false,
            embedding_written: true,
            warnings: ["usage ledger unavailable"],
          },
        ],
      }),
    ).toEqual({ errors: [], warnings: ["usage ledger unavailable"] });
  });

  it("treats skipped embedding reasons as warnings", () => {
    expect(
      collectAutoTableFillApplyIssues({
        status: "ok",
        results: [{ index: 0, success: true }],
        embedding_results: [
          {
            index: 0,
            table: "tasks",
            status: "skipped",
            embedding_dim: null,
            token_usage_recorded: false,
            embedding_written: false,
            error: "embedding text is empty",
            warnings: [],
          },
        ],
      }),
    ).toEqual({ errors: [], warnings: ["embedding text is empty"] });
  });

  it("dispatches partial errors and warnings to user notifications and diagnostics", () => {
    const notifications = { error: vi.fn(), warning: vi.fn() };
    const diagnostics = { error: vi.fn(), warning: vi.fn() };

    notifyAutoTableFillApplyIssues(
      { errors: ["row locked"], warnings: ["usage ledger unavailable"] },
      { error: "partial title", warning: "warning title" },
      notifications,
      diagnostics,
    );

    expect(notifications.error).toHaveBeenCalledWith("partial title", "row locked");
    expect(notifications.warning).toHaveBeenCalledWith(
      "warning title",
      "usage ledger unavailable",
    );
    expect(diagnostics.error).toHaveBeenCalledWith(
      "[auto-table-fill] apply completed with errors:",
      ["row locked"],
    );
    expect(diagnostics.warning).toHaveBeenCalledWith(
      "[auto-table-fill] apply completed with warnings:",
      ["usage ledger unavailable"],
    );
  });

  it("dispatches thrown auto-fill failures with their concrete detail", () => {
    const notifications = { error: vi.fn(), warning: vi.fn() };
    const diagnostics = { error: vi.fn(), warning: vi.fn() };
    const error = new Error("provider timed out");

    notifyAutoTableFillFailure(error, "failed title", notifications, diagnostics);

    expect(notifications.error).toHaveBeenCalledWith("failed title", "provider timed out");
    expect(notifications.warning).not.toHaveBeenCalled();
    expect(diagnostics.error).toHaveBeenCalledWith("[auto-table-fill] failed:", error);
  });

  it("surfaces generation ledger failures without treating suggestions as failed", () => {
    const notifications = { error: vi.fn(), warning: vi.fn() };
    const diagnostics = { error: vi.fn(), warning: vi.fn() };

    notifyAutoTableFillGenerationWarning(
      {
        token_usage_recorded: false,
        warnings: ["token_usage_ledger_write_failed"],
      },
      { title: "warning title", detail: "usage was not recorded" },
      notifications,
      diagnostics,
    );

    expect(notifications.warning).toHaveBeenCalledWith(
      "warning title",
      "usage was not recorded",
    );
    expect(notifications.error).not.toHaveBeenCalled();
    expect(diagnostics.warning).toHaveBeenCalledWith(
      "[auto-table-fill] generation completed without token usage ledger entry:",
      ["token_usage_ledger_write_failed"],
    );
  });

  it("does not warn when generation usage was recorded", () => {
    const notifications = { error: vi.fn(), warning: vi.fn() };
    const diagnostics = { error: vi.fn(), warning: vi.fn() };

    notifyAutoTableFillGenerationWarning(
      { token_usage_recorded: true, warnings: [] },
      { title: "warning title", detail: "usage was not recorded" },
      notifications,
      diagnostics,
    );

    expect(notifications.warning).not.toHaveBeenCalled();
    expect(diagnostics.warning).not.toHaveBeenCalled();
  });
});
