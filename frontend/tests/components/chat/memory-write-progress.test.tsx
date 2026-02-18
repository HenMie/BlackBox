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
      currentStep: null,
      isDone: false,
      isTimeout: false,
      pollCount: 0,
    });
  });

  it("renders step progress when writeback is enqueued", () => {
    useWritebackStatusMock.mockReturnValue({
      currentStep: { step: "embedding", status: "running", detail: {} },
      isDone: false,
      isTimeout: false,
      pollCount: 1,
    });

    render(<MemoryWriteProgress messageId="assistant-msg-1" enabled={true} />);

    expect(useWritebackStatusMock).toHaveBeenCalledWith({
      messageId: "assistant-msg-1",
      enabled: true,
    });
    expect(screen.getByText("writeInProgress")).toBeInTheDocument();
    expect(screen.getByText("writeStepEmbedding")).toBeInTheDocument();
  });

  it("renders timeout state after polling ceiling", () => {
    useWritebackStatusMock.mockReturnValue({
      currentStep: { step: "storing", status: "running", detail: {} },
      isDone: false,
      isTimeout: true,
      pollCount: 30,
    });

    render(<MemoryWriteProgress messageId="assistant-msg-2" enabled={true} />);

    expect(screen.getByText("writeTimeout")).toBeInTheDocument();
  });

  it("renders completion state when done", () => {
    useWritebackStatusMock.mockReturnValue({
      currentStep: { step: "done", status: "completed", detail: {} },
      isDone: true,
      isTimeout: false,
      pollCount: 2,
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
