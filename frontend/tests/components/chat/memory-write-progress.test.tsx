import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryWriteProgress } from "@/components/chat/memory-write-progress";

const { useWritebackStatusMock } = vi.hoisted(() => ({
  useWritebackStatusMock: vi.fn(),
}));
const retryWritebackMock = vi.fn();

vi.mock("@/hooks/use-writeback-status", () => ({
  useWritebackStatus: useWritebackStatusMock,
}));

vi.mock("framer-motion", () => ({
  motion: {
    div: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => (
      <div {...props}>{children}</div>
    ),
  },
  AnimatePresence: ({ children }: React.PropsWithChildren) => <>{children}</>,
}));

describe("MemoryWriteProgress", () => {
  beforeEach(() => {
    useWritebackStatusMock.mockReset();
    useWritebackStatusMock.mockReturnValue({
      steps: [],
      currentStep: null,
      isDone: false,
      hasError: false,
      connectionError: false,
      timedOut: false,
      retry: retryWritebackMock,
    });
    retryWritebackMock.mockReset();
  });

  it("renders enqueued state when enabled but no steps yet", () => {
    const { container } = render(<MemoryWriteProgress messageId="assistant-msg-1" enabled={true} />);

    expect(useWritebackStatusMock).toHaveBeenCalledWith({
      messageId: "assistant-msg-1",
      enabled: true,
    });
    expect(screen.getByText("writeEnqueued")).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "writeEnqueued" })).toHaveAttribute("aria-busy", "true");
    expect(container.firstChild).toHaveClass("bg-paper-muted/36");
  });

  it("announces writeback connection failures and exposes reconnect", async () => {
    const user = userEvent.setup();
    useWritebackStatusMock.mockReturnValue({
      steps: [],
      currentStep: null,
      isDone: false,
      hasError: true,
      connectionError: true,
      timedOut: false,
      retry: retryWritebackMock,
    });

    render(<MemoryWriteProgress messageId="assistant-msg-error" enabled={true} />);

    expect(screen.getByRole("alert", { name: "writeConnectionError" })).toHaveAttribute("aria-busy", "false");
    const retryButton = screen.getByRole("button", { name: "writeRetryStatus" });
    expect(retryButton).toHaveAttribute("title", "writeRetryStatus");
    await user.click(retryButton);
    expect(retryWritebackMock).toHaveBeenCalledOnce();
  });

  it("announces a closed stream without done as a retryable timeout", async () => {
    const user = userEvent.setup();
    useWritebackStatusMock.mockReturnValue({
      steps: [],
      currentStep: null,
      isDone: false,
      hasError: false,
      connectionError: false,
      timedOut: true,
      retry: retryWritebackMock,
    });

    render(<MemoryWriteProgress messageId="assistant-msg-timeout" enabled={true} />);

    expect(screen.getByRole("status", { name: "writeTimeout" })).toHaveAttribute(
      "aria-busy",
      "false",
    );
    expect(screen.queryByText("writeEnqueued")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "writeRetryStatus" }));
    expect(retryWritebackMock).toHaveBeenCalledOnce();
  });

  it("renders step progress when writeback steps arrive", () => {
    useWritebackStatusMock.mockReturnValue({
      steps: [
        { step: "embedding", status: "running", detail: {} },
        { step: "storing", status: "completed", detail: {} },
        { step: "auto_filling", status: "skipped", detail: {} },
        { step: "summarizing", status: "error", detail: {} },
      ],
      currentStep: { step: "embedding", status: "running", detail: {} },
      isDone: false,
      hasError: true,
      connectionError: false,
      timedOut: false,
    });

    render(<MemoryWriteProgress messageId="assistant-msg-2" enabled={true} />);

    expect(screen.getByText("writeInProgress")).toBeInTheDocument();
    expect(screen.getByRole("alert", { name: "writeInProgress" })).toHaveAttribute("aria-busy", "true");
    expect(screen.getByRole("button", { name: "writeInProgress" })).toHaveAttribute("title", "writeInProgress");
    expect(screen.getByText("writeStepEmbedding")).toBeInTheDocument();
    expect(screen.getByTitle("writeStepRunning")).toHaveTextContent("writeStepRunning");
    expect(screen.getByTitle("writeStepCompleted")).toHaveTextContent("writeStepCompleted");
    expect(screen.getByTitle("writeStepSkipped")).toHaveTextContent("writeStepSkipped");
    expect(screen.getByTitle("writeStepError")).toHaveTextContent("writeStepError");
  });

  it("keeps partial steps visible but stops announcing work after the connection fails", () => {
    useWritebackStatusMock.mockReturnValue({
      steps: [
        { step: "embedding", status: "completed", detail: {} },
      ],
      currentStep: { step: "embedding", status: "completed", detail: {} },
      isDone: false,
      hasError: true,
      connectionError: true,
      timedOut: false,
      retry: retryWritebackMock,
    });

    render(<MemoryWriteProgress messageId="assistant-msg-partial-error" enabled={true} />);

    expect(screen.getByText("writeStepEmbedding")).toBeInTheDocument();
    expect(screen.getByRole("alert", { name: "writeConnectionError" })).toHaveAttribute(
      "aria-busy",
      "false",
    );
    expect(screen.queryByText("writeInProgress")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "writeRetryStatus" })).toHaveAttribute(
      "title",
      "writeRetryStatus",
    );
  });

  it("renders completion state when done", () => {
    useWritebackStatusMock.mockReturnValue({
      steps: [
        { step: "embedding", status: "completed", detail: {} },
        { step: "storing", status: "completed", detail: {} },
        { step: "done", status: "completed", detail: {} },
      ],
      currentStep: { step: "done", status: "completed", detail: {} },
      isDone: true,
      hasError: false,
      connectionError: false,
      timedOut: false,
    });

    render(<MemoryWriteProgress messageId="assistant-msg-3" enabled={true} />);

    expect(screen.getByText("writeComplete")).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "writeComplete" })).toHaveAttribute("aria-busy", "false");
    expect(screen.getByRole("button", { name: "writeComplete" })).toHaveAttribute("title", "writeComplete");
    expect(screen.queryByText("writeInProgress")).not.toBeInTheDocument();
  });

  it("announces a terminal writeback error instead of reporting success", () => {
    useWritebackStatusMock.mockReturnValue({
      steps: [
        { step: "embedding", status: "completed", detail: {} },
        { step: "auto_filling", status: "error", detail: { error: "auto_fill_failed" } },
        { step: "done", status: "error", detail: { error: "auto_fill_failed" } },
      ],
      currentStep: { step: "done", status: "error", detail: { error: "auto_fill_failed" } },
      isDone: true,
      hasError: true,
      connectionError: false,
      timedOut: false,
    });

    render(<MemoryWriteProgress messageId="assistant-msg-error" enabled={true} />);

    expect(
      screen.getByRole("alert", { name: "writeCompletedWithErrors" }),
    ).toHaveAttribute("aria-busy", "false");
    expect(
      screen.getByRole("button", { name: "writeCompletedWithErrors" }),
    ).toHaveAttribute("title", "writeCompletedWithErrors");
    expect(screen.queryByText("writeComplete")).not.toBeInTheDocument();
  });

  it("renders nothing when disabled and no progress exists", () => {
    const { container } = render(
      <MemoryWriteProgress messageId={null} enabled={false} />,
    );

    expect(container.innerHTML).toBe("");
  });
});
