import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { ThinkingBlock } from "@/components/chat/thinking-block";

const { markdownRendererMock } = vi.hoisted(() => ({
  markdownRendererMock: vi.fn(),
}));

vi.mock("@/components/chat/markdown-renderer", () => ({
  MarkdownRenderer: ({ content }: { content: string }) => {
    markdownRendererMock(content);
    return <div data-testid="markdown-renderer">{content}</div>;
  },
}));

vi.mock("next-intl", () => ({
  useTranslations: () => (key: string) => {
    const translations: Record<string, string> = {
      thinkingInProgress: "Thinking...",
      thinkingProcess: "Thinking process",
      thinkingCollapse: "Collapse",
      thinkingExpand: "Expand",
    };
    return translations[key] || key;
  },
}));

vi.mock("framer-motion", () => ({
  motion: {
    div: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => (
      <div {...props}>{children}</div>
    ),
  },
  AnimatePresence: ({ children }: React.PropsWithChildren) => <>{children}</>,
}));

vi.mock("@/components/ui/collapsible", () => ({
  Collapsible: ({ children, open }: React.PropsWithChildren<{ open?: boolean }>) => (
    <div data-testid="collapsible-root" data-open={open ? "true" : "false"}>{children}</div>
  ),
  CollapsibleTrigger: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => (
    <button {...props}>{children}</button>
  ),
  CollapsibleContent: ({ children }: React.PropsWithChildren) => <div>{children}</div>,
}));

vi.mock("lucide-react", () => ({
  Brain: () => <span data-testid="brain-icon" />,
  ChevronDown: () => <span data-testid="chevron-icon" />,
}));

describe("ThinkingBlock", () => {
  beforeEach(() => {
    markdownRendererMock.mockClear();
  });

  it("renders nothing when thinking is empty", () => {
    const { container } = render(<ThinkingBlock thinking="" />);
    expect(container.innerHTML).toBe("");
    expect(markdownRendererMock).not.toHaveBeenCalled();
  });

  it("renders thinking content through MarkdownRenderer", () => {
    render(<ThinkingBlock thinking="Let me analyze this problem..." />);

    expect(screen.getByText("Thinking process")).toBeInTheDocument();
    expect(screen.getByTestId("markdown-renderer")).toHaveTextContent(
      "Let me analyze this problem...",
    );
    expect(markdownRendererMock).toHaveBeenCalledWith("Let me analyze this problem...");
  });

  it("shows streaming label when isStreaming is true", () => {
    render(<ThinkingBlock thinking="Working on it..." isStreaming={true} />);
    expect(screen.getByText("Thinking...")).toBeInTheDocument();
  });

  it("shows completed label when isStreaming is false", () => {
    render(<ThinkingBlock thinking="Done thinking." isStreaming={false} />);
    expect(screen.getByText("Thinking process")).toBeInTheDocument();
  });

  it("immediately auto-collapses when streaming ends", async () => {
    const { rerender } = render(<ThinkingBlock thinking="Working..." isStreaming={true} />);
    expect(screen.getByTestId("collapsible-root")).toHaveAttribute("data-open", "true");

    rerender(<ThinkingBlock thinking="Working..." isStreaming={false} />);

    await waitFor(() => {
      expect(screen.getByTestId("collapsible-root")).toHaveAttribute("data-open", "false");
    });
  });
});
