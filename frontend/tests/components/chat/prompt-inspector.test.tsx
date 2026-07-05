import { describe, it, expect, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PromptInspector } from "@/components/chat/prompt-inspector";
import type { PromptInspectData } from "@/stores/chat-store";

vi.mock("@/components/ui/dialog", () => ({
  Dialog: ({ children }: { children: React.ReactNode }) => <div data-slot="dialog">{children}</div>,
  DialogContent: ({ children, className }: React.PropsWithChildren<{ className?: string }>) => (
    <div data-slot="dialog-content" className={className}>{children}</div>
  ),
  DialogHeader: ({ children, className }: React.PropsWithChildren<{ className?: string }>) => (
    <div data-slot="dialog-header" className={className}>{children}</div>
  ),
  DialogTitle: ({ children, className }: React.PropsWithChildren<{ className?: string }>) => (
    <div data-slot="dialog-title" className={className}>{children}</div>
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
      {
        key: "chat_history",
        content: "history content",
        char_count: 64,
        token_estimate: 12,
        message_count: 2,
      },
    ],
    messages: [
      {
        role: "system",
        content: "system rules",
        token_estimate: 10,
      },
      {
        role: "assistant",
        content: "assistant reply",
        token_estimate: 22,
      },
      {
        role: "user",
        content: "hello world",
        token_estimate: 18,
      },
    ],
    total_token_estimate: 62,
  };
}

function stubClipboard(writeText: ReturnType<typeof vi.fn>) {
  Object.defineProperty(navigator, "clipboard", {
    configurable: true,
    value: { writeText },
  });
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

    expect(screen.getByText("62")).toBeInTheDocument();
    expect(screen.getByText("32")).toBeInTheDocument();
    expect(screen.getAllByText("tokenEstimate").length).toBeGreaterThan(0);
    expect(screen.getByText("18")).toBeInTheDocument();
    expect(screen.queryByText(/~\d/)).not.toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: "rawPrompt" }));

    expect(screen.getByText("18 tokens")).toBeInTheDocument();
    expect(screen.queryByText(/~\d/)).not.toBeInTheDocument();
  });


  it("keeps a bounded scroll container for prompt content", () => {
    const { container } = render(
      <PromptInspector
        open={true}
        onOpenChange={vi.fn()}
        data={buildInspectData()}
      />,
    );

    const dialogContent = container.querySelector('[data-slot="dialog-content"]');
    const dialogHeader = container.querySelector('[data-slot="dialog-header"]');
    const overviewContent = container.querySelector('[data-slot="tabs-content"]');
    const scrollArea = container.querySelector('[data-slot="scroll-area"]');

    expect(dialogContent?.className).toContain('h-[90vh]');
    expect(dialogContent?.className).toContain('min-h-0');
    expect(dialogHeader?.className).toContain('pr-16');
    expect(dialogHeader?.className).toContain('bg-paper-muted/22');
    expect(overviewContent?.className).toContain('min-h-0');
    expect(scrollArea?.className).toContain('h-full');
    expect(scrollArea?.className).toContain('min-h-0');
  });

  it("uses high-contrast color classes for section and role badges", async () => {
    const user = userEvent.setup();

    render(
      <PromptInspector
        open={true}
        onOpenChange={vi.fn()}
        data={buildInspectData()}
      />,
    );

    const systemSection = screen.getByText("systemPrompt").closest(".rounded-xl");
    const historySection = screen.getByText("chatHistory").closest(".rounded-xl");

    expect(systemSection?.className).toContain("bg-blue-50/50");
    expect(screen.getByText("systemPrompt").className).toContain("text-blue-900");
    expect(historySection?.className).toContain("bg-slate-50/60");
    expect(screen.getByText("chatHistory").className).toContain("text-slate-900");

    await user.click(screen.getByRole("tab", { name: "rawPrompt" }));

    const systemBadge = screen.getByText("system");
    const assistantBadge = screen.getByText("assistant");

    expect(systemBadge.className).toContain("bg-blue-50");
    expect(systemBadge.className).toContain("text-blue-900");
    expect(assistantBadge.className).toContain("bg-violet-50");
    expect(assistantBadge.className).toContain("text-violet-900");
  });

  it("copies the full prompt and names the copied state", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockResolvedValue(undefined);
    stubClipboard(writeText);

    render(
      <PromptInspector
        open={true}
        onOpenChange={vi.fn()}
        data={buildInspectData()}
      />,
    );

    const copyButton = screen.getByRole("button", { name: "copyAll" });
    expect(copyButton).toHaveAttribute("type", "button");
    expect(copyButton).toHaveAttribute("title", "copyAll");

    await user.click(copyButton);

    await waitFor(() => {
      expect(writeText).toHaveBeenCalledWith(
        "[system]\nsystem rules\n\n---\n\n[assistant]\nassistant reply\n\n---\n\n[user]\nhello world",
      );
    });
    expect(screen.getByRole("button", { name: "copied" })).toHaveAttribute("title", "copied");
  });

  it("surfaces the concrete full prompt copy failure", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockRejectedValue(new Error("clipboard blocked"));
    stubClipboard(writeText);

    render(
      <PromptInspector
        open={true}
        onOpenChange={vi.fn()}
        data={buildInspectData()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "copyAll" }));

    expect(await screen.findByRole("alert", { name: "copyFailed" })).toHaveTextContent("clipboard blocked");
    expect(screen.queryByRole("button", { name: "copied" })).not.toBeInTheDocument();
  });

  it("surfaces the concrete raw message copy failure", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockRejectedValue(new Error("raw copy denied"));
    stubClipboard(writeText);

    render(
      <PromptInspector
        open={true}
        onOpenChange={vi.fn()}
        data={buildInspectData()}
      />,
    );

    await user.click(screen.getByRole("tab", { name: "rawPrompt" }));
    await user.click(screen.getAllByRole("button", { name: "copy" })[0]);

    expect(await screen.findByRole("alert", { name: "copyFailed" })).toHaveTextContent("raw copy denied");
    expect(writeText).toHaveBeenCalledWith("system rules");
  });
});
