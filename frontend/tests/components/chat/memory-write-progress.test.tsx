import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryWriteProgress } from "@/components/chat/memory-write-progress";

const { useWritebackStatusMock } = vi.hoisted(() => ({
  useWritebackStatusMock: vi.fn(),
}));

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
    });
  });

  it("renders enqueued state when enabled but no steps yet", () => {
    const { container } = render(<MemoryWriteProgress messageId="assistant-msg-1" enabled={true} />);

    expect(useWritebackStatusMock).toHaveBeenCalledWith({
      messageId: "assistant-msg-1",
      enabled: true,
    });
    expect(screen.getByText("writeEnqueued")).toBeInTheDocument();
    expect(container.firstChild).toHaveClass("bg-paper-muted/36");
  });

  it("renders step progress when writeback steps arrive", () => {
    useWritebackStatusMock.mockReturnValue({
      steps: [
        { step: "embedding", status: "running", detail: {} },
      ],
      currentStep: { step: "embedding", status: "running", detail: {} },
      isDone: false,
      hasError: false,
    });

    render(<MemoryWriteProgress messageId="assistant-msg-2" enabled={true} />);

    expect(screen.getByText("writeInProgress")).toBeInTheDocument();
    expect(screen.getByText("writeStepEmbedding")).toBeInTheDocument();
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
    });

    render(<MemoryWriteProgress messageId="assistant-msg-3" enabled={true} />);

    expect(screen.getByText("writeComplete")).toBeInTheDocument();
    expect(screen.queryByText("writeInProgress")).not.toBeInTheDocument();
  });

  it("renders nothing when disabled and no progress exists", () => {
    const { container } = render(
      <MemoryWriteProgress messageId={null} enabled={false} />,
    );

    expect(container.innerHTML).toBe("");
  });
});
