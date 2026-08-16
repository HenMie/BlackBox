import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryVectorViewer } from "@/components/memory/memory-vector-viewer";
import type { VectorRecord } from "@/hooks/use-memory";

const useMemoryVectorsMock = vi.hoisted(() => vi.fn());
const toastMocks = vi.hoisted(() => ({
  error: vi.fn(),
  success: vi.fn(),
}));

vi.mock("sonner", () => ({
  toast: toastMocks,
}));

vi.mock("@/hooks/use-memory", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/hooks/use-memory")>();
  return {
    ...actual,
    useMemoryVectors: useMemoryVectorsMock,
  };
});

const vectorRecord: VectorRecord = {
  id: "vector-1",
  content: "Memory content body",
  source_type: "chat",
  chunk_metadata: "{\"topic\":\"trust\"}",
  user_profile_id: "profile-1",
  source_message_ids: ["msg-1", "msg-2"],
  content_preview: "Memory content preview",
  created_at: "2026-01-01T00:00:00Z",
};

function mockVectorState(overrides: Partial<ReturnType<typeof useMemoryVectorsMock>> = {}) {
  const clearAll = overrides.clearAll ?? vi.fn().mockResolvedValue(undefined);
  const refresh = overrides.refresh ?? vi.fn().mockResolvedValue(undefined);
  useMemoryVectorsMock.mockReturnValue({
    vectors: [vectorRecord],
    total: 1,
    loading: false,
    loadingMore: false,
    hasMore: false,
    clearing: false,
    error: null,
    refresh,
    loadMore: vi.fn(),
    clearAll,
    ...overrides,
  });
  return { clearAll, refresh };
}

describe("MemoryVectorViewer", () => {
  beforeEach(() => {
    useMemoryVectorsMock.mockReset();
    toastMocks.error.mockReset();
    toastMocks.success.mockReset();
  });

  it("announces initial vector loading while the skeleton is visible", () => {
    mockVectorState({
      vectors: [],
      total: 0,
      loading: true,
    });

    const { container } = render(<MemoryVectorViewer characterId="character-1" />);

    const loadingStatus = screen.getByRole("status");
    expect(loadingStatus).toHaveTextContent("loading");
    expect(loadingStatus).toHaveAttribute("aria-live", "polite");
    expect(loadingStatus).toHaveAttribute("aria-busy", "true");
    expect(loadingStatus).toHaveAttribute("aria-atomic", "true");
    expect(container.querySelectorAll('[data-slot="skeleton"]').length).toBeGreaterThan(0);
    expect(screen.queryByRole("textbox", { name: "vectorsSearchPlaceholder" })).not.toBeInTheDocument();
  });

  it("keeps the clear confirmation open with the concrete failure", async () => {
    const user = userEvent.setup();
    const { clearAll } = mockVectorState({
      clearAll: vi.fn().mockRejectedValue(new Error("vector index locked")),
    });

    render(<MemoryVectorViewer characterId="character-1" />);

    await user.click(screen.getByRole("button", { name: "vectorsClearAll" }));
    const dialog = await screen.findByRole("alertdialog");

    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    const alert = await within(dialog).findByRole("alert", {
      name: "vectorsClearFailed",
    });
    expect(alert).toHaveAccessibleDescription("vector index locked");
    expect(alert).toHaveTextContent("vector index locked");
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(clearAll).toHaveBeenCalled();
    expect(toastMocks.success).not.toHaveBeenCalled();
  });

  it("offers an explicit retry without describing a failed load as empty", async () => {
    const user = userEvent.setup();
    const { refresh } = mockVectorState({
      vectors: [],
      total: 0,
      error: "vector index unavailable",
    });

    render(<MemoryVectorViewer characterId="character-1" />);

    expect(
      screen.getByRole("alert", { name: "vectorsLoadFailed" }),
    ).toHaveAccessibleDescription("vector index unavailable");
    expect(screen.queryByText("vectorsEmpty")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "vectorsRetryLoad" }));
    expect(refresh).toHaveBeenCalledOnce();
  });

  it("announces vector clearing in the confirmation dialog while the request is running", async () => {
    const user = userEvent.setup();
    const clearAll = vi.fn(() => new Promise<void>(() => undefined));
    let vectorState = {
      vectors: [vectorRecord],
      total: 1,
      loading: false,
      loadingMore: false,
      hasMore: false,
      clearing: false,
      error: null,
      refresh: vi.fn(),
      loadMore: vi.fn(),
      clearAll,
    };
    useMemoryVectorsMock.mockImplementation(() => vectorState);

    const { rerender } = render(<MemoryVectorViewer characterId="character-1" />);

    await user.click(screen.getByRole("button", { name: "vectorsClearAll" }));
    const dialog = await screen.findByRole("alertdialog");
    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    vectorState = { ...vectorState, clearing: true };
    rerender(<MemoryVectorViewer characterId="character-1" />);

    const clearingDialog = screen.getByRole("alertdialog");
    const confirmButton = within(clearingDialog).getByRole("button", {
      name: "vectorsClearing",
    });
    expect(confirmButton).toBeDisabled();
    expect(confirmButton).toHaveAttribute("aria-busy", "true");
    expect(confirmButton).toHaveAttribute("aria-live", "polite");
    expect(confirmButton).toHaveAttribute("aria-atomic", "true");
    expect(within(clearingDialog).getByRole("button", { name: "cancel" })).toBeDisabled();
    expect(
      screen.getByRole("textbox", { name: "vectorsSearchPlaceholder", hidden: true }),
    ).toBeDisabled();
    expect(
      screen.getByRole("combobox", { name: "vectorsFilterSource", hidden: true }),
    ).toBeDisabled();
    expect(
      screen.getByRole("combobox", { name: "vectorsSortLabel", hidden: true }),
    ).toBeDisabled();
    expect(clearAll).toHaveBeenCalledTimes(1);
  });

  it("shows the concrete clipboard copy failure", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockRejectedValue(new Error("clipboard permission denied"));
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    mockVectorState();

    render(<MemoryVectorViewer characterId="character-1" />);

    await user.click(screen.getByText("Memory content preview"));
    await user.click(await screen.findByRole("button", { name: "vectorsCopyContent" }));

    await waitFor(() => {
      expect(toastMocks.error).toHaveBeenCalledWith("clipboard permission denied");
    });
    expect(writeText).toHaveBeenCalledWith("Memory content body");
  });

  it("names search, source, and sort controls", () => {
    mockVectorState();

    render(<MemoryVectorViewer characterId="character-1" />);

    expect(
      screen.getByRole("textbox", { name: "vectorsSearchPlaceholder" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("combobox", { name: "vectorsFilterSource" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("combobox", { name: "vectorsSortLabel" }),
    ).toBeInTheDocument();
  });

  it("announces vector pagination loading without hiding existing vectors", () => {
    mockVectorState({
      total: 2,
      hasMore: true,
      loadingMore: true,
    });

    render(<MemoryVectorViewer characterId="character-1" />);

    expect(screen.getByText("Memory content preview")).toBeInTheDocument();
    const loadMoreButton = screen.getByRole("button", { name: "vectorsLoadingMore" });
    expect(loadMoreButton).toBeDisabled();
    expect(loadMoreButton).toHaveAttribute("aria-busy", "true");
    expect(loadMoreButton).toHaveAttribute("aria-live", "polite");
    expect(loadMoreButton).toHaveAttribute("aria-atomic", "true");
  });

  it("resets local viewer state after switching characters", async () => {
    const user = userEvent.setup();
    mockVectorState();

    const { rerender } = render(<MemoryVectorViewer characterId="character-1" />);

    await user.type(
      screen.getByRole("textbox", { name: "vectorsSearchPlaceholder" }),
      "trust",
    );
    await user.click(screen.getByRole("button", { name: "vectorsClearAll" }));
    expect(await screen.findByRole("alertdialog")).toBeInTheDocument();

    rerender(<MemoryVectorViewer characterId="character-2" />);

    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(
      screen.getByRole("textbox", { name: "vectorsSearchPlaceholder" }),
    ).toHaveValue("");
  });
});
