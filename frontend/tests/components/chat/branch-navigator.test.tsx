import { beforeEach, describe, it, expect, vi } from "vitest";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { BranchNavigator } from "@/components/chat/branch-navigator";
import type { Message } from "@/stores/chat-store";

// We need to mock the chat store
const mockGetBranches = vi.fn();
const mockSwitchBranch = vi.fn();

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((promiseResolve, promiseReject) => {
    resolve = promiseResolve;
    reject = promiseReject;
  });
  return { promise, resolve, reject };
}

vi.mock("@/stores/chat-store", () => ({
  useChatStore: (selector: (s: Record<string, unknown>) => unknown) =>
    selector({
      getBranches: mockGetBranches,
      switchBranch: mockSwitchBranch,
    }),
}));

function makeMessage(id: string): Message {
  return {
    id,
    conversation_id: "conv-1",
    parent_id: "parent-1",
    regen_group_id: null,
    role: "assistant",
    content: `message ${id}`,
    is_active: true,
    is_deleted: false,
    metadata: null,
    media: [],
    created_at: "2026-01-01T00:00:00Z",
  };
}

describe("BranchNavigator", () => {
  beforeEach(() => {
    mockGetBranches.mockReset();
    mockSwitchBranch.mockReset();
  });

  it("renders nothing when only 1 sibling", async () => {
    mockGetBranches.mockResolvedValue([makeMessage("msg-1")]);

    const { container } = render(
      <BranchNavigator
        conversationId="conv-1"
        parentId="parent-1"
        currentMessageId="msg-1"
      />,
    );

    // Wait for the async getBranches to resolve
    await waitFor(() => {
      expect(mockGetBranches).toHaveBeenCalledWith("conv-1", "parent-1");
    });

    // With only 1 sibling, the component returns null
    expect(container.innerHTML).toBe("");
  });

  it("shows prev/next buttons when multiple siblings", async () => {
    const siblings = [makeMessage("msg-1"), makeMessage("msg-2"), makeMessage("msg-3")];
    mockGetBranches.mockResolvedValue(siblings);

    render(
      <BranchNavigator
        conversationId="conv-1"
        parentId="parent-1"
        currentMessageId="msg-2"
      />,
    );

    // Wait for the siblings to load and render
    await waitFor(() => {
      // Should show "2/3" (current is msg-2, index 1, so 1+1=2 out of 3)
      expect(screen.getByText("2/3")).toBeInTheDocument();
    });

    expect(screen.getByRole("status", { name: "branchPosition" })).toHaveTextContent("2/3");
    expect(screen.getByText("2/3")).toHaveAttribute("title", "branchPosition");
    expect(screen.getByRole("button", { name: "previousBranch" })).toHaveAttribute(
      "title",
      "previousBranch",
    );
    expect(screen.getByRole("button", { name: "nextBranch" })).toHaveAttribute(
      "title",
      "nextBranch",
    );
  });

  it("shows a retryable error when branches fail to load", async () => {
    mockGetBranches
      .mockRejectedValueOnce(new Error("branches unavailable"))
      .mockResolvedValue([makeMessage("msg-1"), makeMessage("msg-2")]);

    render(
      <BranchNavigator
        conversationId="conv-1"
        parentId="parent-1"
        currentMessageId="msg-1"
      />,
    );

    await waitFor(() => {
      expect(screen.getByRole("alert", { name: "branchLoadErrorTitle" })).toHaveTextContent(
        "branches unavailable",
      );
    });
    const alert = screen.getByRole("alert", { name: "branchLoadErrorTitle" });
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(alert).toHaveTextContent("branchLoadErrorDesc");
    expect(screen.getByTitle("branches unavailable")).toHaveClass("break-words");
    expect(screen.getByTitle("branches unavailable")).not.toHaveClass("truncate");

    const retryButton = screen.getByRole("button", { name: "retryBranchLoad" });
    expect(retryButton).toHaveAttribute("title", "retryBranchLoad");

    fireEvent.click(retryButton);

    await waitFor(() => {
      expect(screen.getByText("1/2")).toBeInTheDocument();
    });
    expect(mockGetBranches).toHaveBeenCalledTimes(2);
  });

  it("shows a concrete error when branch switching fails", async () => {
    const siblings = [makeMessage("msg-1"), makeMessage("msg-2")];
    mockGetBranches.mockResolvedValue(siblings);
    mockSwitchBranch.mockRejectedValueOnce(new Error("switch blocked"));

    render(
      <BranchNavigator
        conversationId="conv-1"
        parentId="parent-1"
        currentMessageId="msg-1"
      />,
    );

    await waitFor(() => {
      expect(screen.getByText("1/2")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "nextBranch" }));

    await waitFor(() => {
      expect(screen.getByRole("alert", { name: "branchSwitchErrorTitle" })).toHaveTextContent(
        "switch blocked",
      );
    });
    const alert = screen.getByRole("alert", { name: "branchSwitchErrorTitle" });
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(alert).toHaveTextContent("branchSwitchErrorDesc");
    expect(screen.getByTitle("switch blocked")).not.toHaveClass("truncate");
    expect(mockSwitchBranch).toHaveBeenCalledWith("conv-1", "msg-2", "parent-1");
  });

  it("marks branch switching busy and blocks duplicate requests", async () => {
    const siblings = [makeMessage("msg-1"), makeMessage("msg-2")];
    const switchRequest = createDeferred<void>();
    mockGetBranches.mockResolvedValue(siblings);
    mockSwitchBranch.mockReturnValueOnce(switchRequest.promise);

    render(
      <BranchNavigator
        conversationId="conv-1"
        parentId="parent-1"
        currentMessageId="msg-1"
      />,
    );

    await waitFor(() => {
      expect(screen.getByText("1/2")).toBeInTheDocument();
    });

    const nextButton = screen.getByRole("button", { name: "nextBranch" });
    fireEvent.click(nextButton);
    fireEvent.click(nextButton);

    expect(mockSwitchBranch).toHaveBeenCalledTimes(1);
    expect(mockSwitchBranch).toHaveBeenCalledWith("conv-1", "msg-2", "parent-1");
    await waitFor(() => {
      expect(nextButton).toBeDisabled();
      expect(nextButton).toHaveAttribute("aria-busy", "true");
    });

    await act(async () => {
      switchRequest.resolve(undefined);
      await switchRequest.promise;
    });

    await waitFor(() => {
      expect(nextButton).not.toBeDisabled();
      expect(nextButton).toHaveAttribute("aria-busy", "false");
    });
  });

  it("does not show a stale switch failure after moving to another branch scope", async () => {
    const siblings = [makeMessage("msg-1"), makeMessage("msg-2")];
    const switchRequest = createDeferred<void>();
    mockGetBranches.mockResolvedValue(siblings);
    mockSwitchBranch.mockReturnValueOnce(switchRequest.promise);

    const { rerender } = render(
      <BranchNavigator
        conversationId="conv-1"
        parentId="parent-1"
        currentMessageId="msg-1"
      />,
    );

    await waitFor(() => {
      expect(screen.getByText("1/2")).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: "nextBranch" }));

    rerender(
      <BranchNavigator
        conversationId="conv-2"
        parentId="parent-1"
        currentMessageId="msg-1"
      />,
    );

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "nextBranch" })).not.toBeDisabled();
    });

    await act(async () => {
      switchRequest.reject(new Error("old branch switch failed"));
      await expect(switchRequest.promise).rejects.toThrow("old branch switch failed");
    });

    await waitFor(() => {
      expect(screen.queryByText("old branch switch failed")).not.toBeInTheDocument();
      expect(screen.queryByRole("alert")).not.toBeInTheDocument();
      expect(screen.getByText("1/2")).toBeInTheDocument();
    });
    expect(mockSwitchBranch).toHaveBeenCalledWith("conv-1", "msg-2", "parent-1");
  });
});
