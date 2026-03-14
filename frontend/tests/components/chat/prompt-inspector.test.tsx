import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PromptInspector } from "@/components/chat/prompt-inspector";
import type { PromptInspectData } from "@/stores/chat-store";

vi.mock("@/components/ui/dialog", () => ({
  Dialog: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  DialogContent: ({ children, className }: React.PropsWithChildren<{ className?: string }>) => (
    <div className={className}>{children}</div>
  ),
  DialogHeader: ({ children, className }: React.PropsWithChildren<{ className?: string }>) => (
    <div className={className}>{children}</div>
  ),
  DialogTitle: ({ children, className }: React.PropsWithChildren<{ className?: string }>) => (
    <div className={className}>{children}</div>
  ),
}));

vi.mock("@/components/chat/markdown-renderer", () => ({
  MarkdownRenderer: ({ content }: { content: string }) => <div>{content}</div>,
}));

function buildInspectData(): PromptInspectData {
  return {
    model_info: {
      provider: "openai",
      model: "gpt-5-mini",
      base_url: "https://api.example.com/v1",
      temperature: 0.7,
      max_tokens: 4096,
      top_p: 1,
      token_estimate_mode: "provider",
      token_estimate_source: "litellm",
      token_estimate_reason: "unit-test",
    },
    sections: [
      {
        key: "system_prompt",
        content: "system content",
        char_count: 120,
        token_estimate: 32,
        message_count: 1,
      },
    ],
    messages: [
      {
        role: "user",
        content: "hello world",
        token_estimate: 18,
      },
    ],
    total_token_estimate: 50,
  };
}

describe("PromptInspector", () => {
  it("renders estimated token counts without a tilde prefix", async () => {
    const user = userEvent.setup();

    render(
      <PromptInspector
        open={true}
        onOpenChange={vi.fn()}
        data={buildInspectData()}
      />,
    );

    expect(screen.getByText("50")).toBeInTheDocument();
    expect(screen.getByText(/32\s+tokenEstimate/)).toBeInTheDocument();
    expect(screen.getByText("18")).toBeInTheDocument();
    expect(screen.queryByText(/~\d/)).not.toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: "rawPrompt" }));

    expect(screen.getByText("18 tokens")).toBeInTheDocument();
    expect(screen.queryByText(/~\d/)).not.toBeInTheDocument();
  });
});
