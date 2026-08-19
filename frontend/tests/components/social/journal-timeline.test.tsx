import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { JournalTimeline } from "@/components/social/journal-timeline";
import type { DiaryEntry } from "@/hooks/use-diary";

vi.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => "en-US",
}));

const characterMap = new Map([
  ["char-1", { name: "Alice", avatar_url: null }],
]);

const entry: DiaryEntry = {
  id: "diary-1",
  user_id: "user-1",
  character_id: "char-1",
  entry_date: "2026-03-18",
  content: "First paragraph\n\nSecond paragraph",
  scope: "private",
  created_at: "2026-03-18T08:00:00Z",
};

describe("JournalTimeline", () => {
  const originalClipboard = navigator.clipboard;

  beforeEach(() => {
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText: vi.fn().mockResolvedValue(undefined) },
    });
  });

  afterEach(() => {
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: originalClipboard,
    });
  });

  it("keeps successful entries visible when another character request failed", async () => {
    const user = userEvent.setup();
    const onRetry = vi.fn();

    render(
      <JournalTimeline
        entries={[entry]}
        characterMap={characterMap}
        loading={false}
        error="Bob diary failed"
        onRetry={onRetry}
        onLoadEarlier={vi.fn()}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent("Bob diary failed");
    expect(screen.getByText("First paragraph")).toBeInTheDocument();
    expect(screen.getByText("Second paragraph")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "retry" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("copies only the real journal content", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    render(
      <JournalTimeline
        entries={[entry]}
        characterMap={characterMap}
        loading={false}
        error={null}
        onRetry={vi.fn()}
        onLoadEarlier={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "journalEntryActions" }));
    await user.click(screen.getByRole("menuitem", { name: "copyJournal" }));

    expect(writeText).toHaveBeenCalledWith(entry.content);
    expect(await screen.findByRole("status")).toHaveTextContent("copySuccess");
  });

  it("surfaces an explicit clipboard error", async () => {
    const user = userEvent.setup();
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: undefined,
    });
    render(
      <JournalTimeline
        entries={[entry]}
        characterMap={characterMap}
        loading={false}
        error={null}
        onRetry={vi.fn()}
        onLoadEarlier={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "journalEntryActions" }));
    await user.click(screen.getByRole("menuitem", { name: "copyJournal" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("copyUnavailable");
  });

  it("renders loading, empty, and load-earlier states without fake entries", async () => {
    const user = userEvent.setup();
    const onLoadEarlier = vi.fn();
    const { rerender } = render(
      <JournalTimeline
        entries={[]}
        characterMap={characterMap}
        loading
        error={null}
        onRetry={vi.fn()}
        onLoadEarlier={onLoadEarlier}
      />,
    );

    expect(screen.getByRole("status")).toHaveTextContent("loadingJournal");

    rerender(
      <JournalTimeline
        entries={[]}
        characterMap={characterMap}
        loading={false}
        error={null}
        onRetry={vi.fn()}
        onLoadEarlier={onLoadEarlier}
      />,
    );
    expect(screen.getByRole("heading", { name: "journalEmptyTitle" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "loadEarlierJournal" }));
    await waitFor(() => expect(onLoadEarlier).toHaveBeenCalledTimes(1));
  });
});
