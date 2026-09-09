import { describe, it, expect, vi } from "vitest";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MomentCard } from "@/components/moment-card";
import type { Moment } from "@/hooks/use-moments";

vi.mock("framer-motion", () => ({
  AnimatePresence: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  motion: {
    div: ({
      children,
      initial,
      animate,
      exit,
      transition,
      ...htmlProps
    }: React.HTMLAttributes<HTMLDivElement> & {
      initial?: unknown;
      animate?: unknown;
      exit?: unknown;
      transition?: unknown;
    }) => {
      void initial;
      void animate;
      void exit;
      void transition;
      return <div {...htmlProps}>{children}</div>;
    },
  },
}));

// Mock framer-motion components
vi.mock("@/components/motion", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/components/motion")>();
  return {
    ...actual,
    CardReveal: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
    LikeBounce: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  };
});

// Mock getMediaUrl
vi.mock("@/hooks/use-media", () => ({
  getMediaUrl: (id: string) => `/api/v1/media/${id}`,
}));

function makeMoment(overrides: Partial<Moment> = {}): Moment {
  return {
    id: "moment-1",
    user_id: "user-1",
    character_id: "char-1",
    content: "This is a test moment",
    trigger_type: "auto",
    published_at: new Date().toISOString(),
    created_at: new Date().toISOString(),
    media: [],
    interactions: [],
    like_count: 5,
    comment_count: 2,
    user_liked: false,
    ...overrides,
  };
}

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((promiseResolve, promiseReject) => {
    resolve = promiseResolve;
    reject = promiseReject;
  });
  return { promise, resolve, reject };
}

describe("MomentCard", () => {
  const defaultProps = {
    onLike: vi.fn().mockResolvedValue(true),
    onComment: vi.fn().mockResolvedValue({
      id: "interaction-new",
      moment_id: "moment-1",
      user_id: "user-1",
      interaction_type: "comment" as const,
      content: "test comment",
      actor_type: "user" as const,
      created_at: new Date().toISOString(),
    }),
  };

  it("renders moment content", () => {
    render(<MomentCard moment={makeMoment()} {...defaultProps} />);

    expect(screen.getByText("This is a test moment")).toBeInTheDocument();
  });

  it("shows like count", () => {
    render(<MomentCard moment={makeMoment({ like_count: 5 })} {...defaultProps} />);

    // t("likes", { count: 5 }) => "likes" (mock returns key)
    expect(screen.getByText("likes")).toBeInTheDocument();
  });

  it("calls onLike when like button clicked", async () => {
    const user = userEvent.setup();
    const onLike = vi.fn().mockResolvedValue(true);

    render(<MomentCard moment={makeMoment()} onLike={onLike} onComment={defaultProps.onComment} />);

    const likeButton = screen.getByRole("button", { name: "likes" });
    expect(likeButton).toHaveAttribute("title", "likes");

    await user.click(likeButton);

    expect(onLike).toHaveBeenCalledWith("moment-1");
  });

  it("surfaces like failures and blocks duplicate likes while pending", async () => {
    const user = userEvent.setup();
    let rejectLike!: (reason?: unknown) => void;
    const pendingLike = new Promise<boolean>((_resolve, reject) => {
      rejectLike = reject;
    });
    const onLike = vi.fn().mockReturnValueOnce(pendingLike);

    render(<MomentCard moment={makeMoment()} onLike={onLike} onComment={defaultProps.onComment} />);

    const likeButton = screen.getByRole("button", { name: "likes" });
    await user.click(likeButton);

    expect(likeButton).toBeDisabled();
    expect(likeButton).toHaveAttribute("aria-busy", "true");

    await user.click(likeButton);
    expect(onLike).toHaveBeenCalledTimes(1);

    rejectLike(new Error("Like service unavailable"));

    await waitFor(() => {
      expect(screen.getByRole("alert", { name: "likeFailed" })).toHaveTextContent(
        "Like service unavailable",
      );
    });
    const alert = screen.getByRole("alert", { name: "likeFailed" });
    const detail = screen.getByText("Like service unavailable");
    expect(alert).toHaveAttribute("aria-describedby", detail.id);
    expect(likeButton).not.toBeDisabled();
  });

  it("clears pending like state on moment change and ignores the previous failure", async () => {
    const user = userEvent.setup();
    const pendingLike = createDeferred<boolean>();
    const onLike = vi.fn().mockReturnValueOnce(pendingLike.promise);

    const { rerender } = render(
      <MomentCard moment={makeMoment()} onLike={onLike} onComment={defaultProps.onComment} />,
    );

    const likeButton = screen.getByRole("button", { name: "likes" });
    await user.click(likeButton);

    await waitFor(() => {
      expect(likeButton).toBeDisabled();
    });

    rerender(
      <MomentCard
        moment={makeMoment({ id: "moment-2", content: "Another moment" })}
        onLike={onLike}
        onComment={defaultProps.onComment}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText("Another moment")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "likes" })).not.toBeDisabled();
    });

    await act(async () => {
      pendingLike.reject(new Error("Old like failed"));
      await expect(pendingLike.promise).rejects.toThrow("Old like failed");
    });

    expect(screen.queryByText("Old like failed")).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("shows comment input when comment icon is clicked", async () => {
    const user = userEvent.setup();
    const moment = makeMoment({
      interactions: [
        {
          id: "int-1",
          moment_id: "moment-1",
          user_id: "user-1",
          interaction_type: "comment",
          content: "Nice post!",
          actor_type: "user",
          created_at: new Date().toISOString(),
        },
      ],
      comment_count: 1,
    });

    render(<MomentCard moment={moment} {...defaultProps} />);

    const toggleButton = screen.getByRole("button", { name: "viewAllComments" });
    expect(toggleButton).toHaveAttribute("title", "viewAllComments");
    await user.click(toggleButton);

    // After expanding, the comment input should be visible
    const commentInput = screen.getByRole("textbox", { name: "addComment" });
    expect(commentInput).toBeInTheDocument();

    // The existing comment should also be visible
    expect(screen.getByText("Nice post!")).toBeInTheDocument();
  });

  it("names the image preview dialog and close action", async () => {
    const user = userEvent.setup();
    const moment = makeMoment({
      media: [
        {
          id: "media-1",
          media_asset_id: "asset-1",
          display_order: 0,
        },
      ],
    });

    render(<MomentCard moment={moment} {...defaultProps} />);

    await user.click(screen.getByRole("button", { name: "This is a test moment" }));

    const dialog = await screen.findByRole("dialog", { name: "imagePreview" });
    expect(dialog).toBeInTheDocument();

    const closeButton = screen.getByRole("button", { name: "close" });
    expect(closeButton).toHaveAttribute("title", "close");
    await user.click(closeButton);

    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: "imagePreview" })).not.toBeInTheDocument();
    });
  });

  it("surfaces comment failures without clearing the draft", async () => {
    const user = userEvent.setup();
    const onComment = vi.fn().mockRejectedValueOnce(new Error("Comment moderation failed"));

    render(<MomentCard moment={makeMoment()} onLike={defaultProps.onLike} onComment={onComment} />);

    await user.click(screen.getByRole("button", { name: "viewAllComments" }));
    const commentInput = screen.getByRole("textbox", { name: "addComment" });
    await user.type(commentInput, "Please keep this comment");
    await user.click(screen.getByRole("button", { name: "post" }));

    await waitFor(() => {
      expect(screen.getByRole("alert", { name: "commentFailed" })).toHaveTextContent(
        "Comment moderation failed",
      );
    });
    const alert = screen.getByRole("alert", { name: "commentFailed" });
    const detail = screen.getByText("Comment moderation failed");
    expect(alert).toHaveAttribute("aria-describedby", detail.id);
    expect(commentInput).toHaveValue("Please keep this comment");
  });

  it("surfaces interaction refresh failures after posting a comment", async () => {
    vi.useFakeTimers();
    const onComment = vi.fn().mockResolvedValue({
      id: "interaction-new",
      moment_id: "moment-1",
      user_id: "user-1",
      interaction_type: "comment" as const,
      content: "Refresh me",
      actor_type: "user" as const,
      created_at: new Date().toISOString(),
    });
    const onInteractionsRefresh = vi
      .fn()
      .mockRejectedValueOnce(new Error("Comment refresh failed"));

    try {
      render(
        <MomentCard
          moment={makeMoment()}
          onLike={defaultProps.onLike}
          onComment={onComment}
          onInteractionsRefresh={onInteractionsRefresh}
        />,
      );

      fireEvent.click(screen.getByRole("button", { name: "viewAllComments" }));
      const commentInput = screen.getByRole("textbox", { name: "addComment" });
      fireEvent.change(commentInput, { target: { value: "Refresh me" } });
      await act(async () => {
        fireEvent.click(screen.getByRole("button", { name: "post" }));
      });

      expect(onComment).toHaveBeenCalledWith("moment-1", expect.objectContaining({
        content: "Refresh me", profileId: expect.any(String), key: expect.any(String),
      }));
      expect(commentInput).toHaveValue("");

      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });

      expect(onInteractionsRefresh).toHaveBeenCalledWith("moment-1");
      const alert = screen.getByRole("alert", { name: "commentsRefreshFailed" });
      const detail = screen.getByText("Comment refresh failed");

      expect(alert).toHaveAttribute("aria-describedby", detail.id);
    } finally {
      vi.useRealTimers();
    }
  });

  it("cancels a scheduled interaction refresh when the card moves to another moment", async () => {
    vi.useFakeTimers();
    const onComment = vi.fn().mockResolvedValue({
      id: "interaction-new",
      moment_id: "moment-1",
      user_id: "user-1",
      interaction_type: "comment" as const,
      content: "Do not refresh later",
      actor_type: "user" as const,
      created_at: new Date().toISOString(),
    });
    const onInteractionsRefresh = vi.fn();

    try {
      const { rerender } = render(
        <MomentCard
          moment={makeMoment()}
          onLike={defaultProps.onLike}
          onComment={onComment}
          onInteractionsRefresh={onInteractionsRefresh}
        />,
      );

      fireEvent.click(screen.getByRole("button", { name: "viewAllComments" }));
      const commentInput = screen.getByRole("textbox", { name: "addComment" });
      fireEvent.change(commentInput, { target: { value: "Do not refresh later" } });
      await act(async () => {
        fireEvent.click(screen.getByRole("button", { name: "post" }));
      });

      rerender(
        <MomentCard
          moment={makeMoment({ id: "moment-2", content: "Another moment" })}
          onLike={defaultProps.onLike}
          onComment={onComment}
          onInteractionsRefresh={onInteractionsRefresh}
        />,
      );

      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });

      expect(onInteractionsRefresh).not.toHaveBeenCalled();
      expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });
});
