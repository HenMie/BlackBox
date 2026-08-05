import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const refreshCharacters = vi.hoisted(() => vi.fn());
const apiMock = vi.hoisted(() => vi.fn());
const pushMock = vi.hoisted(() => vi.fn());
const momentsFeedMountMock = vi.hoisted(() => vi.fn());
const toastSuccessMock = vi.hoisted(() => vi.fn());
const toastErrorMock = vi.hoisted(() => vi.fn());
const characterHookState = vi.hoisted(() => ({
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
      festivals_enabled: true,
    },
  ],
}));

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
    characters: characterHookState.characters,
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

vi.mock("sonner", () => ({
  toast: {
    success: toastSuccessMock,
    error: toastErrorMock,
  },
}));

vi.mock("@/components/app-layout", () => ({
  AppLayout: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

vi.mock("@/components/motion", () => ({
  TabTransition: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

vi.mock("@/components/moments-feed", async () => {
  const React = await import("react");

  return {
    MomentsFeed: ({ characterId }: { characterId?: string | null }) => {
      const [mountCharacterId] = React.useState(characterId ?? null);
      React.useEffect(() => {
        momentsFeedMountMock(mountCharacterId);
      }, [mountCharacterId]);

      return (
        <div data-character-id={characterId ?? "all"} data-testid="moments-feed">
          moments
        </div>
      );
    },
  };
});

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

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

describe("SocialPage", () => {
  beforeEach(() => {
    characterHookState.characters = [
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
        festivals_enabled: true,
      },
    ];
    apiMock.mockReset();
    refreshCharacters.mockReset();
    pushMock.mockReset();
    momentsFeedMountMock.mockReset();
    toastSuccessMock.mockReset();
    toastErrorMock.mockReset();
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
    expect(
      screen.getByRole("button", { name: "social.chooseCharacterToGenerate" }),
    ).toBeInTheDocument();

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

  it("generates from the mixed feed without changing its filter", async () => {
    const user = userEvent.setup();
    apiMock.mockResolvedValueOnce({});

    render(<SocialPage />);

    await waitFor(() => {
      expect(momentsFeedMountMock).toHaveBeenCalledTimes(1);
    });

    await user.click(
      screen.getByRole("button", { name: "social.chooseCharacterToGenerate" }),
    );
    await user.click(screen.getByRole("menuitem", { name: "Alice" }));

    await waitFor(() => {
      expect(apiMock).toHaveBeenCalledWith("/v1/moments/generate", {
        method: "POST",
        body: JSON.stringify({ character_id: "char-1" }),
      });
      expect(momentsFeedMountMock).toHaveBeenCalledTimes(2);
    });
    expect(screen.getByTestId("moments-feed")).toHaveAttribute(
      "data-character-id",
      "all",
    );
    expect(screen.getByRole("button", { name: "social.allCharacters" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  it("does not toast or refresh when a previous character generation finishes", async () => {
    const user = userEvent.setup();
    const pendingGenerate = createDeferred<unknown>();
    apiMock.mockReturnValueOnce(pendingGenerate.promise);

    render(<SocialPage />);

    await waitFor(() => {
      expect(momentsFeedMountMock).toHaveBeenCalledTimes(1);
    });

    await user.click(screen.getByRole("button", { name: "Alice" }));
    await user.click(screen.getByRole("button", { name: "social.generateMoment" }));

    await waitFor(() => {
      expect(apiMock).toHaveBeenCalledWith("/v1/moments/generate", {
        method: "POST",
        body: JSON.stringify({ character_id: "char-1" }),
      });
    });

    await user.click(screen.getByRole("button", { name: "Bob" }));

    await act(async () => {
      pendingGenerate.resolve({});
      await pendingGenerate.promise;
    });

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "social.generateMoment" })).not.toBeDisabled();
    });
    expect(toastSuccessMock).not.toHaveBeenCalled();
    expect(toastErrorMock).not.toHaveBeenCalled();
    expect(momentsFeedMountMock).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId("moments-feed")).toHaveAttribute("data-character-id", "char-2");
  });

  it("clears a selected timeline when that character disappears", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<SocialPage />);

    await user.click(screen.getByRole("button", { name: "Alice" }));
    expect(screen.getByTestId("moments-feed")).toHaveAttribute("data-character-id", "char-1");
    expect(screen.getByRole("button", { name: "social.generateMoment" })).toBeInTheDocument();

    characterHookState.characters = [
      {
        id: "char-2",
        name: "Bob",
        avatar_url: null,
        festivals_enabled: true,
      },
    ];
    rerender(<SocialPage />);

    await waitFor(() => {
      expect(screen.getByTestId("moments-feed")).toHaveAttribute("data-character-id", "all");
    });
    expect(screen.getByRole("button", { name: "social.allCharacters" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: "social.chooseCharacterToGenerate" }),
      ).toBeInTheDocument();
    });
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
