import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ThemeToggle } from "@/components/theme-toggle";

describe("ThemeToggle", () => {
  it("names the next theme action", () => {
    render(<ThemeToggle />);

    expect(screen.getByRole("button", { name: "switchToLightTheme" })).toBeInTheDocument();
  });
});
