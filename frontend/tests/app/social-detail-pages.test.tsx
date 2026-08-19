import type { ReactNode } from "react";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import DiaryPage from "@/app/social/diary/page";
import CalendarPage from "@/app/social/calendar/page";

const pushMock = vi.fn();
const diaryEntriesHookMock = vi.fn();
const refreshDiaryEntriesMock = vi.fn();
const refreshCharacters = vi.fn();
const apiMock = vi.fn();
const storiesBarPropsMock = vi.fn();
const anniversaryPropsMock = vi.fn();

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((promiseResolve, promiseReject) => {
    resolve = promiseResolve;
    reject = promiseReject;
  });
  return { promise, resolve, reject };
}

vi.mock("next-intl", () => ({
  useTranslations: (ns: string) => (key: string) => `${ns}.${key}`,
  useLocale: () => "en-US",
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: pushMock,
    replace: vi.fn(),
    back: vi.fn(),
    refresh: vi.fn(),
    prefetch: vi.fn(),
  }),
}));

vi.mock("@/hooks/use-auth-guard", () => ({
  useAuthGuard: () => true,
}));

vi.mock("@/hooks/use-characters", () => ({
  useCharacters: () => ({
    characters: [
      {
        id: "char-1",
        name: "Alice",
        avatar_url: null,
        festivals_enabled: true,
      },
      {
        id: "char-2",
        name: "Bob",
        avatar_url: null,
        festivals_enabled: false,
      },
    ],
    refresh: refreshCharacters,
  }),
}));

vi.mock("@/hooks/use-diary", () => ({
  useDiaryEntries: (...args: unknown[]) => diaryEntriesHookMock(...args),
}));

vi.mock("@/lib/api", () => ({
  api: (...args: unknown[]) => apiMock(...args),
}));

vi.mock("@/components/app-layout", () => ({
  AppLayout: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));

vi.mock("@/components/social/stories-bar", () => ({
  StoriesBar: (props: {
    selectedCharacterId: string | null;
    showAllOption?: boolean;
    onSelect: (id: string | null) => void;
  }) => {
    storiesBarPropsMock(props);
    return (
      <div>
        <button onClick={() => props.onSelect("char-1")}>pick-first-character</button>
        <button onClick={() => props.onSelect("char-2")}>pick-second-character</button>
        <span>stories-bar</span>
      </div>
    );
  },
}));

vi.mock("@/components/anniversary-calendar", () => ({
  AnniversaryCalendar: (props: {
    characterId: string | null;
    festivalsEnabled: boolean;
    onFestivalsEnabledChange: (enabled: boolean) => void;
  }) => {
    anniversaryPropsMock(props);
    return (
      <button onClick={() => props.onFestivalsEnabledChange(false)}>
        toggle-festivals
      </button>
    );
  },
}));

describe("Social detail pages", () => {
  beforeEach(() => {
    pushMock.mockReset();
    diaryEntriesHookMock.mockReset();
    diaryEntriesHookMock.mockReturnValue({
      entries: [
        {
          id: "diary-1",
          user_id: "user-1",
          character_id: "char-1",
          entry_date: "2026-03-18",
          content: "A real journal entry",
          scope: "private",
          created_at: "2026-03-18T08:00:00Z",
        },
      ],
      loading: false,
      error: null,
      refresh: refreshDiaryEntriesMock,
    });
    refreshDiaryEntriesMock.mockReset();
    refreshCharacters.mockReset();
    apiMock.mockReset();
    storiesBarPropsMock.mockReset();
    anniversaryPropsMock.mockReset();
  });

  it("loads a merged monthly journal timeline and supports character and month filters", async () => {
    const user = userEvent.setup();
    const now = new Date();
    const previous = new Date(now.getFullYear(), now.getMonth() - 1, 1);

    render(<DiaryPage />);

    expect(screen.getByRole("heading", { level: 1, name: "social.journalReview" })).toBeInTheDocument();
    expect(screen.getByText("A real journal entry")).toBeInTheDocument();
    expect(diaryEntriesHookMock).toHaveBeenCalledWith(
      ["char-1", "char-2"],
      now.getFullYear(),
      now.getMonth() + 1,
    );

    await user.click(screen.getAllByRole("button", { name: "social.discoveryActions" })[0]);
    await user.click(screen.getByRole("menuitemradio", { name: "Bob" }));
    await waitFor(() => {
      expect(diaryEntriesHookMock).toHaveBeenLastCalledWith(
        ["char-2"],
        now.getFullYear(),
        now.getMonth() + 1,
      );
    });

    await user.click(screen.getByRole("button", { name: "social.previousMonth" }));
    await waitFor(() => {
      expect(diaryEntriesHookMock).toHaveBeenLastCalledWith(
        ["char-2"],
        previous.getFullYear(),
        previous.getMonth() + 1,
      );
    });
  });

  it("passes selected character state into calendar and surfaces explicit save failures", async () => {
    apiMock.mockRejectedValueOnce(new Error("save failed"));

    const user = userEvent.setup();
    render(<CalendarPage />);

    expect(screen.getByLabelText("social.backToFeed")).toHaveAttribute(
      "title",
      "social.backToFeed",
    );

    await waitFor(() => {
      expect(anniversaryPropsMock).toHaveBeenCalledWith(
        expect.objectContaining({ characterId: "char-1", festivalsEnabled: true }),
      );
    });

    await user.click(screen.getByRole("button", { name: "pick-second-character" }));
    await waitFor(() => {
      expect(anniversaryPropsMock).toHaveBeenLastCalledWith(
        expect.objectContaining({ characterId: "char-2", festivalsEnabled: false }),
      );
    });

    await user.click(screen.getByRole("button", { name: "toggle-festivals" }));

    await waitFor(() => {
      expect(screen.getByRole("alert", { name: "social.festivalPreferenceSaveFailed" }))
        .toHaveAccessibleDescription("save failed");
    });
    expect(refreshCharacters).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "pick-first-character" }));
    await waitFor(() => {
      expect(anniversaryPropsMock).toHaveBeenLastCalledWith(
        expect.objectContaining({ characterId: "char-1", festivalsEnabled: true }),
      );
    });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("ignores a festival save failure after switching characters", async () => {
    const user = userEvent.setup();
    const pendingSave = createDeferred<unknown>();
    apiMock.mockReturnValueOnce(pendingSave.promise);

    render(<CalendarPage />);

    await waitFor(() => {
      expect(anniversaryPropsMock).toHaveBeenCalledWith(
        expect.objectContaining({ characterId: "char-1", festivalsEnabled: true }),
      );
    });

    await user.click(screen.getByRole("button", { name: "toggle-festivals" }));
    expect(apiMock).toHaveBeenCalledWith("/v1/characters/char-1", {
      method: "PATCH",
      body: JSON.stringify({ festivals_enabled: false }),
    });

    await user.click(screen.getByRole("button", { name: "pick-second-character" }));
    await waitFor(() => {
      expect(anniversaryPropsMock).toHaveBeenLastCalledWith(
        expect.objectContaining({ characterId: "char-2", festivalsEnabled: false }),
      );
    });

    await act(async () => {
      pendingSave.reject(new Error("old festival save failed"));
      await expect(pendingSave.promise).rejects.toThrow("old festival save failed");
    });

    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(refreshCharacters).not.toHaveBeenCalled();
  });
});
