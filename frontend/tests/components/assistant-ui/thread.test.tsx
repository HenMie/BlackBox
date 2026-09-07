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

const runtimeActions = vi.hoisted(() => ({ cancelRun: vi.fn(async () => {}) }));
vi.mock("@/lib/assistant-ui/runtime", () => ({ useBlackBoxAssistantRuntimeActions: () => runtimeActions }));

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

const timedReasoningMessages: ThreadMessageLike[] = [
  {
    role: "assistant",
    content: [
      { type: "reasoning", text: "Checking the available context." },
      { type: "text", text: "The answer is ready." },
    ],
    status: { type: "complete", reason: "stop" },
    metadata: {
      timing: {
        streamStartTime: 1,
        firstTokenTime: 120,
        totalStreamTime: 920,
        totalChunks: 4,
        toolCallCount: 0,
      },
      custom: {},
    },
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
  it("renders flat messages with the assistant-ui Composer element", async () => {
    const adapter: ChatModelAdapter = { async *run() {} };
    const user = userEvent.setup();
    const { container } = render(
      <RuntimeProvider adapter={adapter}>
        <Thread
          components={{
            ComposerModelControl: () => <button type="button">modelControl</button>,
            ComposerContextControl: () => <button type="button">contextControl</button>,
            ComposerTools: () => <button type="button">memoryControl</button>,
          }}
        />
      </RuntimeProvider>,
    );

    await screen.findByText("A clear assistant reply");
    const assistantContent = container.querySelector('[data-slot="aui_assistant-message-content"]');
    const userContent = container.querySelector(".aui-user-message-content");
    const composer = container.querySelector('[data-slot="composer"]');
    const composerBar = container.querySelector('[data-slot="composer-bar"]');

    expect(assistantContent).not.toHaveClass("bg-muted");
    expect(userContent?.className).toContain("bg-[color:var(--chat-user-bubble)]");
    expect(composer).toHaveClass("max-w-none");
    expect(composerBar).toHaveClass("rounded-[24px]");
    expect(container.querySelector('[data-slot="composer-toolbar"]')).toBeInTheDocument();
    expect(container.querySelector('[data-slot="composer-actions"]')).toBeInTheDocument();
    expect(container.querySelector('[data-slot="composer-send"]')).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "messageInputLabel" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "modelControl" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "contextControl" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "uploadFile" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "memoryControl" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "composerTools" }));
    expect(screen.getByRole("button", { name: "uploadFile" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "manageStickers" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "memoryControl" })).toBeInTheDocument();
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
    expect(runtimeActions.cancelRun).toHaveBeenCalledTimes(1);
  });

  it("uses the Elements streaming text, reasoning panel, and timing components", async () => {
    const adapter: ChatModelAdapter = { async *run() {} };
    const { container } = render(
      <RuntimeProvider adapter={adapter} messages={timedReasoningMessages}>
        <Thread />
      </RuntimeProvider>,
    );

    expect(await screen.findByText("The answer is ready.")).toBeInTheDocument();
    expect(container.querySelector('[data-slot="reasoning-panel"]')).toBeInTheDocument();
    expect(container.querySelector('[data-slot="message-timing-trigger"]')).toBeInTheDocument();
  });

  it("uses StreamingText while a plain assistant response is still running", async () => {
    let finishRun!: () => void;
    const runFinished = new Promise<void>((resolve) => {
      finishRun = resolve;
    });
    const adapter: ChatModelAdapter = {
      async *run() {
        yield { content: [{ type: "text", text: "A live answer" }] };
        await runFinished;
      },
    };
    const user = userEvent.setup();
    const { container } = render(
      <RuntimeProvider adapter={adapter} messages={[]}>
        <Thread />
      </RuntimeProvider>,
    );

    await user.type(screen.getByRole("textbox", { name: "messageInputLabel" }), "Start");
    await user.click(screen.getByRole("button", { name: "send" }));
    await waitFor(() => {
      expect(container.querySelector('[data-slot="streaming-text"]')).toBeInTheDocument();
    });

    await act(async () => {
      finishRun();
    });
  });
});
