import type { ReactNode } from "react";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import DiaryPage from "@/app/social/diary/page";
import CalendarPage from "@/app/social/calendar/page";

const pushMock = vi.fn();
const fetchEntryMock = vi.fn();
const fetchDatesMock = vi.fn();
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
  useDiaryEntry: () => ({
    entry: null,
    loading: false,
    error: null,
    fetchEntry: fetchEntryMock,
  }),
  useDiaryDates: () => ({
    dates: ["2026-03-18"],
    fetchDates: fetchDatesMock,
  }),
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

vi.mock("@/components/diary", () => ({
  DiaryCalendar: ({
    onSelectDate,
    onMonthChange,
  }: {
    onSelectDate: (date: string) => void;
    onMonthChange: (year: number, month: number) => void;
  }) => (
    <div>
      <button onClick={() => onSelectDate("2026-03-18")}>select-diary-date</button>
      <button onClick={() => onMonthChange(2026, 4)}>load-next-month</button>
    </div>
  ),
  DiaryEntryView: ({ selectedDate }: { selectedDate: string | null }) => (
    <div>diary-entry:{selectedDate ?? "none"}</div>
  ),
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
    fetchEntryMock.mockReset();
    fetchDatesMock.mockReset();
    refreshCharacters.mockReset();
    apiMock.mockReset();
    storiesBarPropsMock.mockReset();
    anniversaryPropsMock.mockReset();
  });

  it("loads diary dates, fetches entry on selection, and keeps stories bar in single-character mode", async () => {
    const user = userEvent.setup();

    render(<DiaryPage />);

    expect(screen.getByText("diary.selectDate")).toBeInTheDocument();

    expect(storiesBarPropsMock).toHaveBeenCalledWith(
      expect.objectContaining({ showAllOption: false, selectedCharacterId: "char-1" }),
    );

    await user.click(screen.getByRole("button", { name: "select-diary-date" }));
    expect(fetchEntryMock).toHaveBeenCalledWith("2026-03-18");
    expect(screen.getByText("diary-entry:2026-03-18")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "load-next-month" }));
    expect(fetchDatesMock).toHaveBeenCalledWith(2026, 4);

    await user.click(screen.getByRole("button", { name: "pick-second-character" }));
    await waitFor(() => {
      expect(storiesBarPropsMock).toHaveBeenLastCalledWith(
        expect.objectContaining({ selectedCharacterId: "char-2", showAllOption: false }),
      );
    });

    const diaryBackButton = screen.getByLabelText("social.backToFeed");
    expect(diaryBackButton).toHaveAttribute("title", "social.backToFeed");
    await user.click(diaryBackButton);
    expect(pushMock).toHaveBeenCalledWith("/social");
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
