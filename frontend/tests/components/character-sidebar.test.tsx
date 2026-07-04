import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { CharacterSidebar } from "@/components/character-sidebar";
import type { Character } from "@/hooks/use-characters";
import { mockCharacter } from "../mocks/handlers";

const useCharactersMock = vi.hoisted(() => vi.fn());
const apiMock = vi.hoisted(() => vi.fn());

vi.mock("@/hooks/use-characters", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/hooks/use-characters")>();
  return {
    ...actual,
    useCharacters: useCharactersMock,
  };
});

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...actual,
    api: apiMock,
  };
});

const character = mockCharacter as Character;

describe("CharacterSidebar", () => {
  beforeEach(() => {
    useCharactersMock.mockReset();
    apiMock.mockReset();
  });

  it("shows a retryable load failure instead of the empty-character state", async () => {
    const user = userEvent.setup();
    const refresh = vi.fn();
    useCharactersMock.mockReturnValue({
      characters: [],
      loading: false,
      error: "character index offline",
      refresh,
    });

    render(<CharacterSidebar selectedId={null} onSelect={vi.fn()} />);

    expect(screen.getByRole("alert")).toHaveTextContent("character index offline");
    expect(screen.getByRole("alert")).toHaveTextContent("loadCharactersFailed");
    expect(screen.queryByText("noCharacters")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "retryLoad" }));

    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("keeps existing characters visible while surfacing refresh errors", () => {
    useCharactersMock.mockReturnValue({
      characters: [character],
      loading: false,
      error: "character refresh unavailable",
      refresh: vi.fn(),
    });

    render(<CharacterSidebar selectedId={character.id} onSelect={vi.fn()} />);

    expect(screen.getByText("Test Character")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("character refresh unavailable");
  });

  it("shows the concrete delete error instead of swallowing it", async () => {
    const user = userEvent.setup();
    const refresh = vi.fn();
    apiMock.mockRejectedValueOnce(new Error("character is locked"));
    useCharactersMock.mockReturnValue({
      characters: [character],
      loading: false,
      error: null,
      refresh,
    });

    render(<CharacterSidebar selectedId={null} onSelect={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "deleteCharacter" }));
    await user.type(screen.getByLabelText("typeNameToConfirm"), "Test Character");
    await user.click(screen.getByRole("button", { name: "confirmDelete" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("character is locked");
    });
    expect(refresh).not.toHaveBeenCalled();
  });
});
