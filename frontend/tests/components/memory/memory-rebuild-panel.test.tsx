import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRebuildPanel } from "@/components/memory/memory-rebuild-panel";
import type { RebuildEstimate, RebuildJob } from "@/hooks/use-memory-rebuild";

const startRebuildMock = vi.fn();
const cancelRebuildMock = vi.fn();
const retryStatusMock = vi.fn();
const setActiveJobMock = vi.fn();

let mockEstimate: RebuildEstimate | null = null;
let mockActiveJob: RebuildJob | null = null;
let mockIsRebuilding = false;
let mockIsCancelling = false;
let mockError: string | null = null;

vi.mock("@/hooks/use-memory-rebuild", async (importOriginal) => {
  const mod = await importOriginal<typeof import("@/hooks/use-memory-rebuild")>();
  return {
    ...mod,
    useMemoryRebuild: () => ({
      estimate: mockEstimate,
      startRebuild: startRebuildMock,
      cancelRebuild: cancelRebuildMock,
      retryStatus: retryStatusMock,
      activeJob: mockActiveJob,
      setActiveJob: setActiveJobMock,
      isRebuilding: mockIsRebuilding,
      isCancelling: mockIsCancelling,
      error: mockError,
    }),
  };
});

function buildEstimate(): RebuildEstimate {
  return {
    conversation_count: 4,
    message_count: 20,
    context_depth: 3,
    update_frequency: 1,
    table_fill_batches: 8,
  };
}

function buildJob(overrides: Partial<RebuildJob>): RebuildJob {
  return {
    job_id: "job-1",
    status: "running",
    mode: "vectors",
    result: null,
    created_at: "2026-01-01T00:00:00Z",
    ...overrides,
  };
}

describe("MemoryRebuildPanel", () => {
  beforeEach(() => {
    mockEstimate = buildEstimate();
    mockActiveJob = null;
    mockIsRebuilding = false;
    mockIsCancelling = false;
    mockError = null;
    startRebuildMock.mockReset();
    cancelRebuildMock.mockReset();
    retryStatusMock.mockReset();
    setActiveJobMock.mockReset();
  });

  it("names mode choices as a single radio group and preserves start position controls", () => {
    render(<MemoryRebuildPanel characterId="char-1" />);

    const modeGroup = screen.getByRole("radiogroup", { name: "rebuildMode" });
    const vectorsMode = within(modeGroup).getByRole("radio", { name: "rebuildVectors" });
    const tableFillMode = within(modeGroup).getByRole("radio", { name: "rebuildTableFill" });
    const allMode = within(modeGroup).getByRole("radio", { name: "rebuildAll" });

    expect(vectorsMode).toHaveAttribute("aria-checked", "true");
    expect(vectorsMode).toHaveAttribute("tabindex", "0");
    expect(tableFillMode).toHaveAttribute("aria-checked", "false");
    expect(tableFillMode).toHaveAttribute("tabindex", "-1");
    expect(allMode).toHaveAttribute("aria-checked", "false");
    expect(screen.getByRole("spinbutton", { name: "rebuildStartFromLabel" })).toHaveValue(1);

    fireEvent.click(tableFillMode);

    expect(vectorsMode).toHaveAttribute("aria-checked", "false");
    expect(tableFillMode).toHaveAttribute("aria-checked", "true");
    expect(tableFillMode).toHaveAttribute("tabindex", "0");
  });

  it("supports keyboard navigation across rebuild mode radios", () => {
    render(<MemoryRebuildPanel characterId="char-1" />);

    const modeGroup = screen.getByRole("radiogroup", { name: "rebuildMode" });
    const vectorsMode = within(modeGroup).getByRole("radio", { name: "rebuildVectors" });
    const tableFillMode = within(modeGroup).getByRole("radio", { name: "rebuildTableFill" });
    const allMode = within(modeGroup).getByRole("radio", { name: "rebuildAll" });

    fireEvent.keyDown(vectorsMode, { key: "ArrowDown" });

    expect(tableFillMode).toHaveAttribute("aria-checked", "true");

    fireEvent.keyDown(tableFillMode, { key: "End" });

    expect(allMode).toHaveAttribute("aria-checked", "true");

    fireEvent.keyDown(allMode, { key: "Home" });

    expect(vectorsMode).toHaveAttribute("aria-checked", "true");
  });

  it("describes full rebuild warnings and hides them for partial rebuilds", () => {
    render(<MemoryRebuildPanel characterId="char-1" />);

    const modeGroup = screen.getByRole("radiogroup", { name: "rebuildMode" });
    const tableFillMode = within(modeGroup).getByRole("radio", { name: "rebuildTableFill" });
    const allMode = within(modeGroup).getByRole("radio", { name: "rebuildAll" });

    fireEvent.click(allMode);

    const allWarning = screen.getByRole("note", { name: "rebuildWarningClear" });
    expect(allWarning).toHaveTextContent("rebuildWarningClear");
    expect(allWarning).toHaveAccessibleDescription("rebuildWarningLLM");

    fireEvent.click(tableFillMode);

    const tableFillWarning = screen.getByRole("note", { name: "rebuildWarningClear" });
    expect(tableFillWarning).toHaveAccessibleDescription("rebuildWarningLLM");

    fireEvent.change(screen.getByRole("spinbutton", { name: "rebuildStartFromLabel" }), {
      target: { value: "2" },
    });

    expect(screen.queryByRole("note", { name: "rebuildWarningClear" })).not.toBeInTheDocument();
  });

  it("attaches the partial rebuild hint to the start position input", () => {
    render(<MemoryRebuildPanel characterId="char-1" />);

    const startInput = screen.getByRole("spinbutton", { name: "rebuildStartFromLabel" });
    expect(startInput).not.toHaveAccessibleDescription("rebuildPartialHint");

    fireEvent.change(startInput, { target: { value: "4" } });

    const updatedStartInput = screen.getByRole("spinbutton", { name: "rebuildStartFromLabel" });
    expect(updatedStartInput).toHaveAccessibleDescription("rebuildPartialHint");

    fireEvent.change(updatedStartInput, { target: { value: "1" } });

    expect(screen.getByRole("spinbutton", { name: "rebuildStartFromLabel" })).not.toHaveAccessibleDescription(
      "rebuildPartialHint",
    );
  });

  it("exposes running rebuild progress as status and progressbar", () => {
    mockActiveJob = buildJob({
      status: "running",
      progress: { stage: "vectorizing", processed: 3, total: 10 },
    });

    render(<MemoryRebuildPanel characterId="char-1" />);

    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("rebuildProgress");
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(status).toHaveAttribute("aria-busy", "true");
    expect(status).toHaveAttribute("aria-atomic", "true");
    expect(screen.getByRole("progressbar", { name: "rebuildProgress" })).toHaveAttribute(
      "aria-valuenow",
      "30",
    );
  });

  it("exposes an interrupted status poll and lets the user resume it", () => {
    mockActiveJob = buildJob({ status: "running" });
    mockError = "status route unavailable";
    mockIsRebuilding = false;

    render(<MemoryRebuildPanel characterId="char-1" />);

    expect(
      screen.getByRole("alert", { name: "rebuildControlFailed" }),
    ).toHaveAccessibleDescription("status route unavailable");
    fireEvent.click(screen.getByRole("button", { name: "rebuildRetryStatus" }));
    expect(retryStatusMock).toHaveBeenCalledOnce();
  });

  it("locks both stop actions and announces cancellation in flight", () => {
    mockActiveJob = buildJob({ status: "running" });
    mockIsRebuilding = true;
    mockIsCancelling = true;

    render(<MemoryRebuildPanel characterId="char-1" />);

    expect(screen.getByRole("status")).toHaveTextContent("rebuildCancelling");
    expect(screen.getByRole("button", { name: "rebuildCancelKeep" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "rebuildCancelDiscard" })).toBeDisabled();
  });

  it("announces completed rebuild as a terminal status", () => {
    mockActiveJob = buildJob({ status: "completed" });

    render(<MemoryRebuildPanel characterId="char-1" />);

    const status = screen.getByRole("status", { name: "rebuildCompleted" });
    expect(status).toHaveTextContent("rebuildCompleted");
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(status).toHaveAttribute("aria-atomic", "true");
    expect(screen.getByRole("button", { name: "rebuildStart" })).toBeInTheDocument();
  });

  it("announces a completed rebuild with embedding errors as partial", () => {
    mockActiveJob = buildJob({
      status: "completed",
      mode: "table_fill",
      result: {
        status: "partial_error",
        embedding_error_count: 2,
        embedding_warning_count: 0,
      },
    });

    render(<MemoryRebuildPanel characterId="char-1" />);

    const alert = screen.getByRole("alert", { name: "rebuildCompletedWithErrors" });
    expect(alert).toHaveTextContent("rebuildCompletedWithErrors");
    expect(alert).toHaveAccessibleDescription("rebuildPartialErrorSummary");
    expect(screen.queryByRole("status", { name: "rebuildCompleted" })).not.toBeInTheDocument();
  });

  it("announces a completed rebuild with embedding warnings separately", () => {
    mockActiveJob = buildJob({
      status: "completed",
      mode: "all",
      result: {
        table_fill: {
          status: "ok",
          embedding_error_count: 0,
          embedding_warning_count: 1,
        },
      },
    });

    render(<MemoryRebuildPanel characterId="char-1" />);

    const note = screen.getByRole("note", { name: "rebuildCompletedWithWarnings" });
    expect(note).toHaveTextContent("rebuildCompletedWithWarnings");
    expect(note).toHaveAccessibleDescription("rebuildEmbeddingWarningSummary");
    expect(screen.queryByRole("status", { name: "rebuildCompleted" })).not.toBeInTheDocument();
  });

  it("announces compression failures instead of a successful terminal state", () => {
    mockActiveJob = buildJob({
      status: "completed",
      mode: "vectors",
      result: {
        status: "partial_error",
        compression: { error: "provider unavailable" },
      },
    });

    render(<MemoryRebuildPanel characterId="char-1" />);

    const alert = screen.getByRole("alert", { name: "rebuildCompletedWithErrors" });
    expect(alert).toHaveAccessibleDescription("rebuildPartialErrorSummary");
    expect(screen.queryByRole("status", { name: "rebuildCompleted" })).not.toBeInTheDocument();
  });

  it("does not hide a nested vector failure behind an all-mode completion", () => {
    mockActiveJob = buildJob({
      status: "completed",
      mode: "all",
      result: {
        vectors: { error: "embedding batch failed" },
      },
    });

    render(<MemoryRebuildPanel characterId="char-1" />);

    expect(
      screen.getByRole("alert", { name: "rebuildCompletedWithErrors" }),
    ).toHaveAccessibleDescription("rebuildPartialErrorSummary");
    expect(screen.queryByRole("status", { name: "rebuildCompleted" })).not.toBeInTheDocument();
  });

  it("announces cancelled rebuild state without hiding the restart action", () => {
    mockActiveJob = buildJob({ status: "cancelled", result: { discarded: false } });

    render(<MemoryRebuildPanel characterId="char-1" />);

    const status = screen.getByRole("status", { name: "rebuildCancelled" });
    expect(status).toHaveTextContent("rebuildCancelled");
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(status).toHaveAttribute("aria-atomic", "true");
    expect(screen.getByRole("button", { name: "rebuildStart" })).toBeInTheDocument();
  });

  it("announces discarded rebuild state as a distinct terminal status", () => {
    mockActiveJob = buildJob({ status: "cancelled", result: { discarded: true } });

    render(<MemoryRebuildPanel characterId="char-1" />);

    const status = screen.getByRole("status", { name: "rebuildDiscarded" });
    expect(status).toHaveTextContent("rebuildDiscarded");
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(status).toHaveAttribute("aria-atomic", "true");
    expect(screen.getByRole("button", { name: "rebuildStart" })).toBeInTheDocument();
  });

  it("announces failed rebuild details with the failure summary", () => {
    mockActiveJob = buildJob({
      status: "failed",
      error: "vector store rejected the rebuild batch",
    });

    render(<MemoryRebuildPanel characterId="char-1" />);

    const alert = screen.getByRole("alert", { name: "rebuildFailed" });
    expect(alert).toHaveTextContent("rebuildFailed");
    expect(alert).toHaveAccessibleDescription(
      "vector store rejected the rebuild batch",
    );
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(screen.getByRole("button", { name: "rebuildStart" })).toHaveAttribute(
      "title",
      "rebuildStart",
    );
  });

  it("announces rebuild startup errors with a stable failure label", () => {
    mockError = "scheduler refused rebuild";

    render(<MemoryRebuildPanel characterId="char-1" />);

    const alert = screen.getByRole("alert", { name: "rebuildFailed" });
    expect(alert).toHaveAccessibleDescription("scheduler refused rebuild");
    expect(alert).toHaveAttribute("aria-live", "assertive");
  });
});
