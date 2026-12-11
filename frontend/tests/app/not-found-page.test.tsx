import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("next-intl/server", () => ({
  getTranslations: vi.fn(async () => (key: string) => key),
}));

import NotFound from "@/app/not-found";

describe("NotFound", () => {
  it("renders localized missing-page notice aligned with the admin panel CTA", async () => {
    render(await NotFound());

    expect(screen.getByText("subtitle")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "title" })).toBeInTheDocument();
    expect(screen.getByText("description")).toBeInTheDocument();
    expect(screen.getByText("hint")).toBeInTheDocument();

    const adminLink = screen.getByRole("link", { name: "action" });
    expect(adminLink).toHaveAttribute("href", "/admin");
  });
});
