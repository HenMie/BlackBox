import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { CharacterSidebar } from "@/components/character-sidebar";
import type { Character } from "@/hooks/use-characters";
import { mockCharacter } from "../mocks/handlers";

const useCharactersMock = vi.hoisted(() => vi.fn());
const apiMock = vi.hoisted(() => vi.fn());

vi.mock("next-intl", () => ({
  useTranslations: () => {
    const t = (key: string, values?: Record<string, unknown>) => {
      if (
        ["editCharacterFor", "deleteCharacterFor", "confirmDeleteFor", "friendActions"].includes(key) &&
        typeof values?.name === "string"
      ) {
        return `${key}:${values.name}`;
      }
      return key;
    };
    t.rich = (key: string) => key;
    t.raw = (key: string) => key;
    return t;
  },
}));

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

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("CharacterSidebar", () => {
  beforeEach(() => {
    useCharactersMock.mockReset();
    apiMock.mockReset();
  });

  it("announces loading state while characters are loading", () => {
    useCharactersMock.mockReturnValue({
      characters: [],
      loading: true,
      error: null,
      refresh: vi.fn(),
    });

    render(<CharacterSidebar selectedId={null} onSelect={vi.fn()} />);

    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("loading");
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(status).toHaveAttribute("aria-busy", "true");
  });

  it("offers a direct create action from the empty state", () => {
    useCharactersMock.mockReturnValue({
      characters: [],
      loading: false,
      error: null,
      refresh: vi.fn(),
    });

    render(<CharacterSidebar selectedId={null} onSelect={vi.fn()} />);

    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("emptyTitle");
    expect(status).toHaveTextContent("emptyDescription");
    expect(status).toHaveAttribute("aria-live", "polite");
    const createButtons = screen.getAllByRole("button", { name: "newCharacter" });
    expect(createButtons).toHaveLength(2);
    expect(createButtons[1]).toHaveAttribute("title", "newCharacter");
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

    const alert = screen.getByRole("alert", { name: "loadCharactersFailed" });
    expect(alert).toHaveAccessibleDescription("character index offline");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(alert).toHaveTextContent("character index offline");
    expect(alert).toHaveTextContent("loadCharactersFailed");
    expect(screen.queryByText("noCharacters")).not.toBeInTheDocument();

    const retryButton = screen.getByRole("button", { name: "retryLoad" });
    expect(retryButton).toHaveAttribute("title", "retryLoad");
    await user.click(retryButton);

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

    expect(screen.getByRole("button", { name: "newCharacter" })).toHaveAttribute(
      "title",
      "newCharacter",
    );
    const selectButton = screen.getByRole("button", { name: "Test Character" });
    expect(selectButton).toHaveAttribute("title", "Test Character");
    expect(selectButton).toHaveAttribute("aria-current", "true");
    expect(screen.getByRole("button", { name: "friendActions:Test Character" })).toHaveAttribute(
      "title",
      "friendActions:Test Character",
    );
    const alert = screen.getByRole("alert", { name: "loadCharactersFailed" });
    expect(alert).toHaveAccessibleDescription("character refresh unavailable");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(alert).toHaveTextContent("character refresh unavailable");
  });

  it("selects characters through a real button", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    useCharactersMock.mockReturnValue({
      characters: [character],
      loading: false,
      error: null,
      refresh: vi.fn(),
    });

    render(<CharacterSidebar selectedId={null} onSelect={onSelect} />);

    const selectButton = screen.getByRole("button", { name: "Test Character" });
    expect(selectButton).toHaveAttribute("title", "Test Character");
    expect(selectButton).not.toHaveAttribute("aria-current");

    await user.click(selectButton);

    expect(onSelect).toHaveBeenCalledWith(character);
  });

  it("shows the concrete delete error instead of swallowing it", async () => {
    const user = userEvent.setup();
    const refresh = vi.fn();
    const deleteRequest = createDeferred<unknown>();
    apiMock.mockReturnValueOnce(deleteRequest.promise);
    useCharactersMock.mockReturnValue({
      characters: [character],
      loading: false,
      error: null,
      refresh,
    });

    render(<CharacterSidebar selectedId={null} onSelect={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "friendActions:Test Character" }));
    await user.click(screen.getByRole("menuitem", { name: "deleteCharacter" }));
    expect(
      screen.getByRole("alertdialog", { name: "deleteCharacterFor:Test Character" }),
    ).toBeInTheDocument();
    await user.type(screen.getByLabelText("typeNameToConfirm"), "Test Character");
    await user.click(screen.getByRole("button", { name: "confirmDeleteFor:Test Character" }));

    const deletingButton = await screen.findByRole("button", { name: "deleting" });
    expect(deletingButton).toHaveAttribute("aria-busy", "true");

    deleteRequest.reject(new Error("character is locked"));

    await waitFor(() => {
      const alert = screen.getByRole("alert", { name: "deleteFailed" });
      expect(alert).toHaveAccessibleDescription("character is locked");
      expect(alert).toHaveAttribute("aria-live", "assertive");
      expect(alert).toHaveTextContent("character is locked");
    });
    expect(refresh).not.toHaveBeenCalled();
  });

  it("filters friends by name and reports an explicit no-result state", async () => {
    const user = userEvent.setup();
    const secondCharacter = { ...character, id: "character-2", name: "Mira" };
    useCharactersMock.mockReturnValue({
      characters: [character, secondCharacter],
      loading: false,
      error: null,
      refresh: vi.fn(),
    });

    render(<CharacterSidebar selectedId={null} onSelect={vi.fn()} />);
    const search = screen.getByRole("searchbox", { name: "searchLabel" });

    await user.type(search, "mira");
    expect(screen.queryByRole("button", { name: "Test Character" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Mira" })).toBeInTheDocument();

    await user.clear(search);
    await user.type(search, "nobody");
    expect(screen.getByRole("status")).toHaveTextContent("noSearchResults");
  });

  it("notifies the page when the character collection changes", () => {
    const onCharactersChange = vi.fn();
    useCharactersMock.mockReturnValue({
      characters: [character],
      loading: false,
      error: null,
      refresh: vi.fn(),
    });

    render(
      <CharacterSidebar
        selectedId={null}
        onSelect={vi.fn()}
        onCharactersChange={onCharactersChange}
      />,
    );

    expect(onCharactersChange).toHaveBeenCalledWith([character]);
  });
});
