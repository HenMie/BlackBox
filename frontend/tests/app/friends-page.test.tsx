import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { Character } from "@/hooks/use-characters";

const alice = {
  id: "char-1",
  name: "Alice",
  avatar_url: null,
} as Character;

const mocks = vi.hoisted(() => ({ compactViewport: false }));

vi.mock("@/hooks/use-auth-guard", () => ({
  useAuthGuard: () => true,
}));

vi.mock("@/hooks/use-media-query", () => ({
  MEDIUM_VIEWPORT_QUERY: "medium",
  useMediaQuery: () => mocks.compactViewport,
}));

vi.mock("framer-motion", () => ({
  AnimatePresence: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  motion: {
    div: ({
      children,
      initial: _initial,
      animate: _animate,
      exit: _exit,
      transition: _transition,
      ...props
    }: React.ComponentProps<"div"> & {
      initial?: unknown;
      animate?: unknown;
      exit?: unknown;
      transition?: unknown;
    }) => {
      void _initial;
      void _animate;
      void _exit;
      void _transition;
      return <div {...props}>{children}</div>;
    },
  },
}));

vi.mock("@/components/app-layout", () => ({
  AppLayout: ({
    children,
    leftPanel,
    mobileShowChat,
    mobileTitle,
    onMobileBack,
  }: {
    children: React.ReactNode;
    leftPanel: React.ReactNode;
    mobileShowChat: boolean;
    mobileTitle: string;
    onMobileBack: () => void;
  }) => (
    <div data-testid="friends-layout" data-show-detail={String(mobileShowChat)}>
      <span>{mobileTitle}</span>
      <div>{leftPanel}</div>
      <button type="button" onClick={onMobileBack}>mobile-back</button>
      <main>{children}</main>
    </div>
  ),
}));

vi.mock("@/components/character-sidebar", () => ({
  CharacterSidebar: ({
    onSelect,
    onCharactersChange,
  }: {
    onSelect: (character: Character) => void;
    onCharactersChange?: (characters: readonly Character[]) => void;
  }) => {
    React.useEffect(() => onCharactersChange?.([alice]), [onCharactersChange]);
    return <button type="button" onClick={() => onSelect(alice)}>select-alice</button>;
  },
}));

vi.mock("@/components/character-settings-panel", () => ({
  CharacterSettingsPanel: ({ characterId }: { characterId: string }) => (
    <div data-testid="friend-settings">{characterId}</div>
  ),
}));

import FriendsPage from "@/app/friends/page";

describe("FriendsPage", () => {
  it("selects the first friend on desktop and keeps a manual close stable", async () => {
    const user = userEvent.setup();
    mocks.compactViewport = false;
    render(<FriendsPage />);

    await waitFor(() => expect(screen.getByTestId("friend-settings")).toHaveTextContent("char-1"));
    expect(screen.getByTestId("friends-layout")).toHaveAttribute("data-show-detail", "true");
    expect(screen.getByText("Alice")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "mobile-back" }));
    expect(screen.getByText("selectFriend")).toBeInTheDocument();
    expect(screen.getByTestId("friends-layout")).toHaveAttribute("data-show-detail", "false");
  });

  it("keeps the friend list as the initial mobile screen", () => {
    mocks.compactViewport = true;
    render(<FriendsPage />);

    expect(screen.getByText("selectFriend")).toBeInTheDocument();
    expect(screen.getByTestId("friends-layout")).toHaveAttribute("data-show-detail", "false");
  });
});
