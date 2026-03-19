import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MomentCard } from "@/components/moment-card";
import type { Moment } from "@/hooks/use-moments";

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

    await user.click(screen.getByRole("button", { name: "likes" }));

    expect(onLike).toHaveBeenCalledWith("moment-1");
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
    await user.click(toggleButton);

    // After expanding, the comment input should be visible
    const commentInput = screen.getByPlaceholderText("addComment");
    expect(commentInput).toBeInTheDocument();

    // The existing comment should also be visible
    expect(screen.getByText("Nice post!")).toBeInTheDocument();
  });
});
