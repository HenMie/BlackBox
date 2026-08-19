import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  AssistantRuntimeProvider,
  useLocalRuntime,
  type ChatModelAdapter,
  type ThreadMessageLike,
} from "@assistant-ui/react";
import type { PropsWithChildren } from "react";
import { describe, expect, it, vi } from "vitest";

import { Thread } from "@/components/assistant-ui/thread";

vi.mock("@/components/assistant-ui/attachment", () => ({
  ComposerAddAttachment: () => <button type="button">uploadFile</button>,
  ComposerAttachments: () => <div data-testid="composer-attachments" />,
  UserMessageAttachments: () => null,
}));

vi.mock("@/components/chat/sticker-composer-button", () => ({
  StickerComposerButton: () => <button type="button">manageStickers</button>,
}));

vi.mock("@/components/chat/message-more-menu", () => ({
  MessageMoreMenu: () => <button type="button">messageMore</button>,
}));

Object.defineProperty(HTMLElement.prototype, "scrollTo", {
  configurable: true,
  value: vi.fn(),
});

const initialMessages: ThreadMessageLike[] = [
  {
    role: "assistant",
    content: [{ type: "text", text: "A clear assistant reply" }],
    status: { type: "complete", reason: "stop" },
  },
  {
    role: "user",
    content: [{ type: "text", text: "A short user reply" }],
  },
];

function RuntimeProvider({
  children,
  adapter,
  messages = initialMessages,
}: PropsWithChildren<{
  adapter: ChatModelAdapter;
  messages?: ThreadMessageLike[];
}>) {
  const runtime = useLocalRuntime(adapter, { initialMessages: messages });
  return <AssistantRuntimeProvider runtime={runtime}>{children}</AssistantRuntimeProvider>;
}

describe("Thread", () => {
  it("renders flat assistant text, a peach user bubble, and the one-line composer", async () => {
    const adapter: ChatModelAdapter = { async *run() {} };
    const user = userEvent.setup();
    const { container } = render(
      <RuntimeProvider adapter={adapter}>
        <Thread components={{ ComposerTools: () => <button type="button">modelAndMemory</button> }} />
      </RuntimeProvider>,
    );

    await screen.findByText("A clear assistant reply");
    const assistantContent = container.querySelector('[data-slot="aui_assistant-message-content"]');
    const userContent = container.querySelector(".aui-user-message-content");
    const composer = container.querySelector('[data-slot="aui_composer-shell"]');

    expect(assistantContent).not.toHaveClass("bg-muted");
    expect(userContent?.className).toContain("bg-[color:var(--chat-user-bubble)]");
    expect(composer).toHaveClass("rounded-(--composer-radius)");
    expect(screen.getByRole("textbox", { name: "messageInputLabel" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "uploadFile" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "composerTools" }));
    expect(screen.getByRole("button", { name: "uploadFile" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "manageStickers" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "modelAndMemory" })).toBeInTheDocument();
  });

  it("switches from send to stop while a run is active", async () => {
    const pending = new Promise<never>(() => undefined);
    const adapter: ChatModelAdapter = {
      async *run() {
        await pending;
      },
    };
    const user = userEvent.setup();
    render(
      <RuntimeProvider adapter={adapter} messages={[]}>
        <Thread />
      </RuntimeProvider>,
    );

    const input = screen.getByRole("textbox", { name: "messageInputLabel" });
    await user.type(input, "Send this message");
    await user.click(screen.getByRole("button", { name: "send" }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "stopGenerating" })).toBeInTheDocument();
    });
    await act(async () => {
      await user.click(screen.getByRole("button", { name: "stopGenerating" }));
    });
  });
});
