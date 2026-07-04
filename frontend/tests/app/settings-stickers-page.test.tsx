import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { ReactNode } from "react";

import StickerSettingsPage from "@/app/settings/stickers/page";

vi.mock("@/hooks/use-auth-guard", () => ({
  useAuthGuard: () => true,
}));

vi.mock("@/components/app-layout", () => ({
  AppLayout: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));

vi.mock("@/components/sticker-grid", () => ({
  StickerGrid: () => <div data-testid="sticker-grid" />,
}));

describe("StickerSettingsPage", () => {
  it("exposes the settings return action as a named link", () => {
    render(<StickerSettingsPage />);

    expect(screen.getByRole("link", { name: "back" })).toHaveAttribute("href", "/settings");
    expect(screen.getByTestId("sticker-grid")).toBeInTheDocument();
  });
});
