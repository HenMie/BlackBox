import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { StoriesBar } from "@/components/social/stories-bar";

vi.mock("next-intl", () => ({
  useTranslations: () => (key: string) => `social.${key}`,
}));

const characters = [
  {
    id: "char-1",
    name: "Alice",
    avatar_url: null,
  },
  {
    id: "char-2",
    name: "Bob",
    avatar_url: null,
  },
];

describe("StoriesBar", () => {
  it("shows the all option by default and lets users clear the selection", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();

    render(
      <StoriesBar
        characters={characters}
        selectedCharacterId="char-1"
        onSelect={onSelect}
      />,
    );

    await user.click(screen.getByRole("button", { name: /social\.allCharacters/i }));
    await user.click(screen.getByRole("button", { name: /Alice/i }));

    expect(onSelect).toHaveBeenNthCalledWith(1, null);
    expect(onSelect).toHaveBeenNthCalledWith(2, null);
  });

  it("hides the all option and keeps character selection sticky when disabled", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();

    render(
      <StoriesBar
        characters={characters}
        selectedCharacterId="char-1"
        onSelect={onSelect}
        showAllOption={false}
      />,
    );

    expect(
      screen.queryByRole("button", { name: /social\.allCharacters/i }),
    ).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Alice/i }));

    expect(onSelect).toHaveBeenCalledTimes(1);
    expect(onSelect).toHaveBeenCalledWith("char-1");
  });
});
