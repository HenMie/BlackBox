import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const refreshCharacters = vi.fn();
const apiMock = vi.fn();

vi.mock("next-intl", () => ({
  useTranslations: (ns: string) => (key: string) => `${ns}.${key}`,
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

describe("SocialPage", () => {
  beforeEach(() => {
    apiMock.mockReset();
    refreshCharacters.mockReset();
  });

  it("surfaces save failures when festival preference update fails", async () => {
    apiMock.mockRejectedValueOnce(new Error("save failed"));

    const user = userEvent.setup();
    render(<SocialPage />);

    await user.click(screen.getByRole("tab", { name: "social.calendar" }));
    await user.click(screen.getByRole("button", { name: "toggle-festivals" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("save failed");
    });
    expect(refreshCharacters).not.toHaveBeenCalled();
  });
});
