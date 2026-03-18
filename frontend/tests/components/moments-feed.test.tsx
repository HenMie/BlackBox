import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MomentsFeed } from "@/components/moments-feed";
import type { Moment } from "@/hooks/use-moments";

// Mock framer-motion (used by MomentCard -> CardReveal, LikeBounce)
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

const mockRefresh = vi.fn();
const mockLoadMore = vi.fn();
const mockToggleLike = vi.fn();
const mockAddComment = vi.fn();
const mockLoadInteractions = vi.fn();

let mockFeedState: {
  moments: Moment[];
  loading: boolean;
  error: string | null;
  hasMore: boolean;
};

vi.mock("@/hooks/use-moments", () => ({
  useMomentsFeed: () => ({
    ...mockFeedState,
    loadMore: mockLoadMore,
    refresh: mockRefresh,
  }),
  useMomentActions: () => ({
    toggleLike: mockToggleLike,
    addComment: mockAddComment,
    loadInteractions: mockLoadInteractions,
  }),
  enrichMoments: (moments: Moment[], characterMap?: Map<string, { name: string; avatar_url: string | null }>) =>
    moments.map((moment) => ({
      ...moment,
      character_name: characterMap?.get(moment.character_id)?.name ?? null,
      character_avatar_url: characterMap?.get(moment.character_id)?.avatar_url ?? null,
    })),
}));

function makeMoment(id: string, content: string): Moment {
  return {
    id,
    user_id: "user-1",
    character_id: "char-1",
    content,
    trigger_type: "auto",
    published_at: new Date().toISOString(),
    created_at: new Date().toISOString(),
    media: [],
    interactions: [],
    like_count: 0,
    comment_count: 0,
    user_liked: false,
  };
}

describe("MomentsFeed", () => {
  it("renders moment cards from API data", () => {
    mockFeedState = {
      moments: [
        makeMoment("m1", "First moment content"),
        makeMoment("m2", "Second moment content"),
      ],
      loading: false,
      error: null,
      hasMore: false,
    };

    render(<MomentsFeed characterMap={new Map()} />);

    expect(screen.getByText("First moment content")).toBeInTheDocument();
    expect(screen.getByText("Second moment content")).toBeInTheDocument();
  });

  it("shows loading state", () => {
    mockFeedState = {
      moments: [],
      loading: true,
      error: null,
      hasMore: true,
    };

    render(<MomentsFeed characterMap={new Map()} />);

    // When loading with no moments, the loading spinner should be visible
    // (The Loader2 icon spinner is rendered when loading is true)
    const spinners = document.querySelectorAll(".animate-spin");
    expect(spinners.length).toBeGreaterThanOrEqual(1);
  });

  it("shows empty state when no moments and not loading", () => {
    mockFeedState = {
      moments: [],
      loading: false,
      error: null,
      hasMore: false,
    };

    render(<MomentsFeed characterMap={new Map()} />);

    expect(screen.getByText("emptyTitleAll")).toBeInTheDocument();
  });

  it("shows error state", () => {
    mockFeedState = {
      moments: [],
      loading: false,
      error: "Something went wrong",
      hasMore: false,
    };

    render(<MomentsFeed characterMap={new Map()} />);

    expect(screen.getByText("loadFailed")).toBeInTheDocument();
  });
});
