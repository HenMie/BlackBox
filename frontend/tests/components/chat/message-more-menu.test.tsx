import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { MessageMoreMenu } from "@/components/chat/message-more-menu";
import { useChatStore } from "@/stores/chat-store";

const mocks = vi.hoisted(() => ({
  deleteMessage: vi.fn(),
  reloadThread: vi.fn(),
  deleteStructuredMessage: vi.fn(),
  toastSuccess: vi.fn(),
  toastError: vi.fn(),
}));

vi.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
}));

vi.mock("sonner", () => ({
  toast: { success: mocks.toastSuccess, error: mocks.toastError },
}));

vi.mock("@/lib/assistant-ui/runtime", () => ({
  useBlackBoxAssistantRuntimeActions: () => ({
    reloadThread: mocks.reloadThread,
    resolveMessageId: (messageId: string) => messageId,
  }),
}));

vi.mock("@/lib/assistant-ui/message-deletion", () => ({
  deleteStructuredMessage: mocks.deleteStructuredMessage,
}));

vi.mock("@/components/assistant-ui/tooltip-icon-button", () => ({
  TooltipIconButton: ({ children, tooltip, ...props }: React.PropsWithChildren<{ tooltip: string }>) => (
    <button type="button" aria-label={tooltip} {...props}>{children}</button>
  ),
}));

vi.mock("@assistant-ui/react", () => ({
  useAui: () => ({ message: { delete: mocks.deleteMessage } }),
  useAuiState: (selector: (state: { message: { id: string } }) => unknown) =>
    selector({ message: { id: "message-1" } }),
  ActionBarPrimitive: {
    Edit: ({ children }: React.PropsWithChildren) => <>{children}</>,
    ExportMarkdown: ({ children }: React.PropsWithChildren) => <>{children}</>,
  },
  ActionBarMorePrimitive: {
    Root: ({ children }: React.PropsWithChildren) => <div>{children}</div>,
    Trigger: ({ children }: React.PropsWithChildren) => <>{children}</>,
    Content: ({ children }: React.PropsWithChildren) => <div>{children}</div>,
    Separator: () => <hr />,
    Item: ({
      children,
      onSelect,
      ...props
    }: React.PropsWithChildren<{ onSelect?: () => void }>) => (
      <button type="button" onClick={onSelect} {...props}>{children}</button>
    ),
  },
}));

describe("MessageMoreMenu", () => {
  beforeEach(() => {
    mocks.deleteMessage.mockReset();
    mocks.reloadThread.mockReset();
    mocks.deleteStructuredMessage.mockReset();
    mocks.deleteStructuredMessage.mockResolvedValue(undefined);
    mocks.toastSuccess.mockReset();
    mocks.toastError.mockReset();
    useChatStore.setState({ currentConversationId: "conversation-1" });
  });

  it("confirms a single-message deletion through the injected runtime", async () => {
    const user = userEvent.setup();
    render(<MessageMoreMenu allowEdit allowExport />);

    await user.click(screen.getByRole("button", { name: "deleteMessageTitle" }));
    expect(screen.getByRole("alertdialog")).toHaveTextContent("deleteMessageConfirm");
    await user.click(screen.getByRole("button", { name: "confirm" }));

    expect(mocks.deleteStructuredMessage).toHaveBeenCalledWith(
      expect.objectContaining({
        mode: "single",
        conversationId: "conversation-1",
        messageId: "message-1",
        refetchThread: mocks.reloadThread,
      }),
    );
    expect(mocks.toastSuccess).toHaveBeenCalledWith("messageDeleted");
  });
});
