import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MomentsFeed } from "@/components/moments-feed";
import type { Moment } from "@/hooks/use-moments";

vi.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: { message?: string }) =>
    key === "errorDetail" && values?.message ? `${key}:${values.message}` : key,
  useLocale: () => "en",
}));

vi.mock("@/components/motion", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/components/motion")>();
  return {
    ...actual,
    CardReveal: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
    LikeBounce: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  };
});

vi.mock("@/hooks/use-media", () => ({
  getMediaUrl: (id: string) => `/api/v1/media/${id}`,
}));

const mockRefresh = vi.fn();
const mockLoadMore = vi.fn();
const mockToggleLike = vi.fn();
const mockAddComment = vi.fn();
const mockLoadInteractions = vi.fn();
const mockSetMoments = vi.fn();

let mockFeedState: {
  moments: Moment[];
  loading: boolean;
  error: string | null;
  hasMore: boolean;
};

vi.mock("@/hooks/use-moments", () => ({
  useMomentsFeed: () => ({
    ...mockFeedState,
    setMoments: mockSetMoments,
    loadMore: mockLoadMore,
    refresh: mockRefresh,
  }),
  useMomentActions: () => ({
    toggleLike: mockToggleLike,
    addComment: mockAddComment,
    loadInteractions: mockLoadInteractions,
  }),
  enrichMoments: (moments: Moment[], characterMap: Map<string, { name: string; avatar_url: string | null }>) =>
    moments.map((moment) => {
      const character = characterMap.get(moment.character_id);
      return {
        ...moment,
        character_name: character?.name ?? "AI",
        character_avatar_url: character?.avatar_url ?? null,
      };
    }),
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

const characterMap = new Map([["char-1", { name: "Alice", avatar_url: null }]]);

describe("MomentsFeed", () => {
  beforeEach(() => {
    mockRefresh.mockReset();
    mockLoadMore.mockReset();
    mockToggleLike.mockReset();
    mockAddComment.mockReset();
    mockLoadInteractions.mockReset();
    mockSetMoments.mockReset();
  });

  it("renders moment cards from feed data", () => {
    mockFeedState = {
      moments: [
        makeMoment("m1", "First moment content"),
        makeMoment("m2", "Second moment content"),
      ],
      loading: false,
      error: null,
      hasMore: false,
    };

    render(<MomentsFeed characterMap={characterMap} />);

    expect(screen.getByText("First moment content")).toBeInTheDocument();
    expect(screen.getByText("Second moment content")).toBeInTheDocument();
    expect(mockRefresh).toHaveBeenCalledTimes(1);
  });


  it("renders mixed-feed context header", () => {
    mockFeedState = {
      moments: [makeMoment("m1", "First moment content")],
      loading: false,
      error: null,
      hasMore: false,
    };

    render(<MomentsFeed characterMap={characterMap} />);

    expect(screen.getByText("moments")).toBeInTheDocument();
    expect(screen.getByText("emptyTitleAll")).toBeInTheDocument();
  });

  it("renders selected-character context header", () => {
    mockFeedState = {
      moments: [makeMoment("m1", "First moment content")],
      loading: false,
      error: null,
      hasMore: false,
    };

    render(<MomentsFeed characterId="char-1" characterMap={characterMap} />);

    expect(screen.getByText("characterTimeline")).toBeInTheDocument();
    expect(screen.getAllByText("emptyTitle").length).toBeGreaterThan(0);
  });

  it("shows skeleton loading state before feed data arrives", () => {
    mockFeedState = {
      moments: [],
      loading: true,
      error: null,
      hasMore: true,
    };

    const { container } = render(<MomentsFeed characterMap={characterMap} />);

    expect(container.querySelectorAll('[data-slot="skeleton"]').length).toBeGreaterThan(0);
  });

  it("shows mixed-feed empty state when no moments and no filter", () => {
    mockFeedState = {
      moments: [],
      loading: false,
      error: null,
      hasMore: false,
    };

    render(<MomentsFeed characterMap={characterMap} />);

    expect(screen.getAllByText("emptyTitleAll").length).toBeGreaterThan(0);
    expect(screen.getAllByText("feedContextAll").length).toBeGreaterThan(0);
    expect(screen.getAllByText("emptyStateHintAll").length).toBeGreaterThan(0);
  });

  it("shows filtered empty state when a character is selected", () => {
    mockFeedState = {
      moments: [],
      loading: false,
      error: null,
      hasMore: false,
    };

    render(<MomentsFeed characterId="char-1" characterMap={characterMap} />);

    expect(screen.getAllByText("emptyTitle").length).toBeGreaterThan(0);
  });

  it("shows error state and retry affordance", () => {
    mockFeedState = {
      moments: [],
      loading: false,
      error: "Storage is temporarily unavailable",
      hasMore: false,
    };

    render(<MomentsFeed characterMap={characterMap} />);

    const alert = screen.getByRole("alert", { name: "loadFailed" });
    const detail = screen.getByText("errorDetail:Storage is temporarily unavailable");
    const retryButton = screen.getByRole("button", { name: "retry" });

    expect(alert).toHaveTextContent("Storage is temporarily unavailable");
    expect(alert).toHaveAttribute("aria-describedby", detail.id);
    expect(retryButton).toHaveAttribute("type", "button");
    expect(retryButton).toHaveAttribute("title", "retry");
  });

  it("keeps loaded moments visible and retries only the failed page", async () => {
    const user = userEvent.setup();
    mockFeedState = {
      moments: [makeMoment("m1", "Already loaded moment")],
      loading: false,
      error: "The next page is temporarily unavailable",
      hasMore: true,
    };

    render(<MomentsFeed characterMap={characterMap} />);

    expect(screen.getByText("Already loaded moment")).toBeInTheDocument();
    const alert = screen.getByRole("alert", { name: "loadFailed" });
    expect(alert).toHaveTextContent("The next page is temporarily unavailable");

    await user.click(screen.getByRole("button", { name: "retry" }));

    expect(mockLoadMore).toHaveBeenCalledTimes(1);
    expect(mockRefresh).toHaveBeenCalledTimes(1);
  });

  it("uses a feed-loading label when loading more moments", () => {
    mockFeedState = {
      moments: [makeMoment("m1", "First moment content")],
      loading: true,
      error: null,
      hasMore: true,
    };

    render(<MomentsFeed characterMap={characterMap} />);

    expect(screen.getByText("loadingMore")).toBeInTheDocument();
    expect(screen.queryByText("generating")).not.toBeInTheDocument();
  });
});
