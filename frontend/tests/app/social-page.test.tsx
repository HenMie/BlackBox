import type { ReactNode } from "react";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const apiMock = vi.hoisted(() => vi.fn());
const pushMock = vi.hoisted(() => vi.fn());
const momentsFeedMountMock = vi.hoisted(() => vi.fn());
const toastSuccessMock = vi.hoisted(() => vi.fn());
const toastErrorMock = vi.hoisted(() => vi.fn());
const characterHookState = vi.hoisted(() => ({
  characters: [
    { id: "char-1", name: "Alice", avatar_url: null },
    { id: "char-2", name: "Bob", avatar_url: null },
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

vi.mock("@/hooks/use-auth-guard", () => ({ useAuthGuard: () => true }));
vi.mock("@/hooks/use-characters", () => ({
  useCharacters: () => ({ characters: characterHookState.characters }),
}));
vi.mock("@/lib/api", () => ({ api: (...args: unknown[]) => apiMock(...args) }));
vi.mock("sonner", () => ({
  toast: { success: toastSuccessMock, error: toastErrorMock },
}));
vi.mock("@/components/app-layout", () => ({
  AppLayout: ({ children, leftPanel }: { children: ReactNode; leftPanel?: ReactNode }) => (
    <div>
      {leftPanel}
      {children}
    </div>
  ),
}));
vi.mock("@/components/moments-feed", async () => {
  const React = await import("react");
  return {
    MomentsFeed: ({
      characterId,
      showContextHeader,
    }: {
      characterId?: string | null;
      showContextHeader?: boolean;
    }) => {
      const [mountCharacterId] = React.useState(characterId ?? null);
      React.useEffect(() => {
        momentsFeedMountMock(mountCharacterId);
      }, [mountCharacterId]);
      return (
        <div
          data-character-id={characterId ?? "all"}
          data-context-header={String(showContextHeader)}
          data-testid="moments-feed"
        />
      );
    },
  };
});

import SocialPage from "@/app/social/page";

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((promiseResolve) => {
    resolve = promiseResolve;
  });
  return { promise, resolve };
}

async function openActions(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getAllByRole("button", { name: "social.discoveryActions" })[0]);
}

async function selectCharacter(
  user: ReturnType<typeof userEvent.setup>,
  name: string,
) {
  await openActions(user);
  await user.click(screen.getByRole("menuitemradio", { name }));
}

describe("SocialPage", () => {
  beforeEach(() => {
    characterHookState.characters = [
      { id: "char-1", name: "Alice", avatar_url: null },
      { id: "char-2", name: "Bob", avatar_url: null },
    ];
    apiMock.mockReset();
    pushMock.mockReset();
    momentsFeedMountMock.mockReset();
    toastSuccessMock.mockReset();
    toastErrorMock.mockReset();
  });

  it("renders discovery navigation, filters the feed, and exposes real routes", async () => {
    const user = userEvent.setup();
    render(<SocialPage />);

    expect(screen.getByRole("heading", { level: 1, name: "social.moments" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 2, name: "social.discoveryTitle" })).toBeInTheDocument();
    expect(screen.getByText("social.headerDescAll")).toBeInTheDocument();
    expect(screen.getByTestId("moments-feed")).toHaveAttribute("data-context-header", "false");

    await selectCharacter(user, "Alice");
    expect(screen.getByTestId("moments-feed")).toHaveAttribute("data-character-id", "char-1");
    expect(screen.getByText("social.headerDescSelected")).toBeInTheDocument();

    await user.click(screen.getAllByRole("button", { name: "social.diary" })[0]);
    expect(pushMock).toHaveBeenCalledWith("/social/diary");

    await openActions(user);
    await user.click(screen.getByRole("menuitem", { name: "social.calendarEntry" }));
    expect(pushMock).toHaveBeenCalledWith("/social/calendar");
  });

  it("generates for the selected character and refreshes only the active feed", async () => {
    const user = userEvent.setup();
    apiMock.mockResolvedValueOnce({
      id: "task-1",
      kind: "moment",
      status: "completed",
      result_id: "moment-1",
      error_code: null,
      error_message: null,
      retryable: false,
    });
    render(<SocialPage />);

    await selectCharacter(user, "Alice");
    await openActions(user);
    await user.click(screen.getByRole("menuitem", { name: "social.generateMoment" }));

    await waitFor(() => {
      expect(apiMock).toHaveBeenCalledWith("/v1/moments/generate", {
        method: "POST",
        body: JSON.stringify({ character_id: "char-1" }),
        headers: expect.objectContaining({ "Idempotency-Key": expect.any(String) }),
      });
      expect(toastSuccessMock).toHaveBeenCalledWith("social.generateSuccess");
      expect(momentsFeedMountMock).toHaveBeenCalledTimes(2);
    });
    expect(screen.getByTestId("moments-feed")).toHaveAttribute("data-character-id", "char-1");
  });

  it("ignores a generation response after the selected character changes", async () => {
    const user = userEvent.setup();
    const pendingGenerate = createDeferred<unknown>();
    apiMock.mockReturnValueOnce(pendingGenerate.promise);
    render(<SocialPage />);

    await selectCharacter(user, "Alice");
    await openActions(user);
    await user.click(screen.getByRole("menuitem", { name: "social.generateMoment" }));
    await selectCharacter(user, "Bob");

    await act(async () => {
      pendingGenerate.resolve({});
      await pendingGenerate.promise;
    });

    expect(toastSuccessMock).not.toHaveBeenCalled();
    expect(toastErrorMock).not.toHaveBeenCalled();
    expect(momentsFeedMountMock).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId("moments-feed")).toHaveAttribute("data-character-id", "char-2");
  });

  it("returns to the combined feed when the selected character disappears", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<SocialPage />);
    await selectCharacter(user, "Alice");

    characterHookState.characters = [{ id: "char-2", name: "Bob", avatar_url: null }];
    rerender(<SocialPage />);

    await waitFor(() => {
      expect(screen.getByTestId("moments-feed")).toHaveAttribute("data-character-id", "all");
    });
    await openActions(user);
    expect(screen.getByRole("menuitemradio", { name: "social.allCharacters" })).toHaveAttribute(
      "data-state",
      "checked",
    );
  });
});
