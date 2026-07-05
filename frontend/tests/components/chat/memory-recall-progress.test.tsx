import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRecallProgress } from "@/components/chat/memory-recall-progress";
import type { MemoryRecallStep } from "@/stores/chat-store";

// Mock next-intl
vi.mock("next-intl", () => ({
  useTranslations: () => (key: string) => {
    const translations: Record<string, string> = {
      recallInProgress: "Recalling memories...",
      recallComplete: "Recall complete",
      recallStepQueryRewrite: "Query Rewrite",
      recallStepEmbedding: "Embedding",
      recallStepStructuredRetrieval: "Structured Retrieval",
      recallStepVectorRetrieval: "Vector Retrieval",
      recallStepStructuredRerank: "Structured Rerank",
      recallStepChatRerank: "Chat Rerank",
      recallStepChunkContext: "Chunk Context",
      recallStepRecentSummary: "Recent Summary",
      recallStepDone: "Done",
      recallStepRunning: "Running",
      recallStepCompleted: "Completed",
      recallStepSkipped: "Skipped",
      recallStepError: "Error",
    };
    return translations[key] || key;
  },
}));

// Mock framer-motion
vi.mock("framer-motion", () => ({
  motion: {
    div: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => (
      <div {...props}>{children}</div>
    ),
  },
  AnimatePresence: ({ children }: React.PropsWithChildren) => <>{children}</>,
}));

// Mock Collapsible to always render children
vi.mock("@/components/ui/collapsible", () => ({
  Collapsible: ({ children }: React.PropsWithChildren) => <div>{children}</div>,
  CollapsibleTrigger: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => (
    <button {...props}>{children}</button>
  ),
  CollapsibleContent: ({ children }: React.PropsWithChildren) => <div>{children}</div>,
}));

// Mock lucide-react icons
vi.mock("lucide-react", () => ({
  Search: () => <span data-testid="icon-search" />,
  Zap: () => <span data-testid="icon-zap" />,
  Database: () => <span data-testid="icon-database" />,
  Target: () => <span data-testid="icon-target" />,
  FileText: () => <span data-testid="icon-filetext" />,
  ArrowUpDown: () => <span data-testid="icon-arrowupdown" />,
  Check: () => <span data-testid="icon-check" />,
  Loader2: () => <span data-testid="icon-loader" />,
  SkipForward: () => <span data-testid="icon-skip" />,
  AlertCircle: () => <span data-testid="icon-alert" />,
}));

describe("MemoryRecallProgress", () => {
  it("renders nothing when steps array is empty", () => {
    const { container } = render(
      <MemoryRecallProgress steps={[]} isComplete={false} />,
    );
    expect(container.innerHTML).toBe("");
  });

  it("renders steps when provided", () => {
    const steps: MemoryRecallStep[] = [
      { step: "query_rewrite", status: "completed", timestamp: new Date().toISOString() },
      { step: "structured_rerank", status: "completed", timestamp: new Date().toISOString() },
      { step: "chat_rerank", status: "running", timestamp: new Date().toISOString() },
      { step: "recent_summary", status: "skipped", timestamp: new Date().toISOString() },
      { step: "vector_retrieval", status: "error", timestamp: new Date().toISOString() },
    ];
    render(<MemoryRecallProgress steps={steps} isComplete={false} />);
    expect(screen.getByText("Recalling memories...")).toBeInTheDocument();
    expect(screen.getByRole("alert", { name: "Recalling memories..." })).toHaveAttribute("aria-busy", "true");
    expect(screen.getByRole("button", { name: "Recalling memories..." })).toHaveAttribute("title", "Recalling memories...");
    expect(screen.getByText("Query Rewrite")).toBeInTheDocument();
    expect(screen.getByText("Structured Rerank")).toBeInTheDocument();
    expect(screen.getByText("Chat Rerank")).toBeInTheDocument();
    expect(screen.getByText("Recent Summary")).toBeInTheDocument();
    expect(screen.getByText("Vector Retrieval")).toBeInTheDocument();
    expect(screen.getAllByTitle("Completed")).toHaveLength(2);
    expect(screen.getByTitle("Running")).toHaveTextContent("Running");
    expect(screen.getByTitle("Skipped")).toHaveTextContent("Skipped");
    expect(screen.getByTitle("Error")).toHaveTextContent("Error");
  });

  it("shows complete label when isComplete is true", () => {
    const steps: MemoryRecallStep[] = [
      { step: "query_rewrite", status: "completed", timestamp: new Date().toISOString() },
      { step: "done", status: "completed", timestamp: new Date().toISOString() },
    ];
    render(<MemoryRecallProgress steps={steps} isComplete={true} />);
    expect(screen.getByText("Recall complete")).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "Recall complete" })).toHaveAttribute("aria-busy", "false");
    expect(screen.getByRole("button", { name: "Recall complete" })).toHaveAttribute("title", "Recall complete");
  });

  it("filters out 'done' step from visible steps", () => {
    const steps: MemoryRecallStep[] = [
      { step: "query_rewrite", status: "completed", timestamp: new Date().toISOString() },
      { step: "done", status: "completed", timestamp: new Date().toISOString() },
    ];
    render(<MemoryRecallProgress steps={steps} isComplete={true} />);
    expect(screen.getByText("Query Rewrite")).toBeInTheDocument();
    expect(screen.queryByText("Done")).not.toBeInTheDocument();
  });
});
