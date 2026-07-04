import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const refreshCharacters = vi.fn();
const apiMock = vi.fn();
const pushMock = vi.fn();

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
    ],
    refresh: refreshCharacters,
  }),
}));

vi.mock("@/hooks/use-diary", () => ({
  useDiaryEntry: () => ({
    entry: null,
    loading: false,
    fetchEntry: vi.fn(),
  }),
  useDiaryDates: () => ({
    dates: [],
    fetchDates: vi.fn(),
  }),
}));

vi.mock("@/lib/api", () => ({
  api: (...args: unknown[]) => apiMock(...args),
}));

vi.mock("@/components/app-layout", () => ({
  AppLayout: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

vi.mock("@/components/motion", () => ({
  TabTransition: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

vi.mock("@/components/moments-feed", () => ({
  MomentsFeed: () => <div>moments</div>,
}));

vi.mock("@/components/diary", () => ({
  DiaryCalendar: () => <div>diary-calendar</div>,
  DiaryEntryView: () => <div>diary-entry</div>,
}));

vi.mock("@/components/anniversary-calendar", () => ({
  AnniversaryCalendar: ({
    onFestivalsEnabledChange,
  }: {
    onFestivalsEnabledChange: (enabled: boolean) => void;
  }) => (
    <button onClick={() => onFestivalsEnabledChange(false)}>
      toggle-festivals
    </button>
  ),
}));

import SocialPage from "@/app/social/page";
import CalendarPage from "@/app/social/calendar/page";

describe("SocialPage", () => {
  beforeEach(() => {
    apiMock.mockReset();
    refreshCharacters.mockReset();
    pushMock.mockReset();
  });

  it("renders scrapbook landing chrome with distinct archive framing and header navigation", async () => {
    const user = userEvent.setup();
    render(<SocialPage />);

    expect(screen.getByRole("heading", { name: "social.title" })).toBeInTheDocument();
    const themedHeader = screen.getByRole("heading", { name: "social.title" }).closest("header");
    expect(themedHeader).toHaveClass("theme-social-header-surface");
    expect(document.querySelector(".theme-social-stories-surface")).not.toBeNull();
    expect(screen.getByText("social.headerDescAll")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "social.allCharacters" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Alice" })).toHaveAttribute("aria-pressed", "false");
    expect(screen.queryByRole("button", { name: "social.generateMoment" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Alice" }));
    expect(screen.getByRole("button", { name: "Alice" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("social.headerDescSelected")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "social.generateMoment" })).toBeInTheDocument();

    const diaryEntryButton = screen.getByRole("button", { name: "social.diaryEntry" });
    const calendarEntryButton = screen.getByRole("button", { name: "social.calendarEntry" });
    expect(diaryEntryButton).toHaveAttribute("title", "social.diaryEntry");
    expect(calendarEntryButton).toHaveAttribute("title", "social.calendarEntry");

    await user.click(diaryEntryButton);
    await user.click(calendarEntryButton);

    expect(pushMock).toHaveBeenNthCalledWith(1, "/social/diary");
    expect(pushMock).toHaveBeenNthCalledWith(2, "/social/calendar");
  });
});

describe("CalendarPage", () => {
  beforeEach(() => {
    apiMock.mockReset();
    refreshCharacters.mockReset();
    pushMock.mockReset();
  });

  it("surfaces save failures when festival preference update fails", async () => {
    apiMock.mockRejectedValueOnce(new Error("save failed"));

    const user = userEvent.setup();
    render(<CalendarPage />);

    await user.click(screen.getByRole("button", { name: "toggle-festivals" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("save failed");
    });
    expect(refreshCharacters).not.toHaveBeenCalled();
  });
});
