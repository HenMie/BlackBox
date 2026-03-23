import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  theme: "system",
  setTheme: vi.fn(),
  api: vi.fn(),
}));

vi.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => "en",
}));

vi.mock("next-themes", () => ({
  useTheme: () => ({
    theme: mocks.theme,
    setTheme: mocks.setTheme,
  }),
}));

vi.mock("@/lib/api", () => ({
  ApiError: class ApiError extends Error {
    constructor(public status: number, message: string) {
      super(message);
      this.name = "ApiError";
    }
  },
  api: (...args: unknown[]) => mocks.api(...args),
}));

import { PreferencesPanel } from "@/components/settings/preferences-panel";

describe("PreferencesPanel", () => {
  beforeEach(() => {
    mocks.theme = "system";
    mocks.setTheme.mockReset();
    mocks.api.mockReset().mockResolvedValue({ timezone: "Asia/Shanghai" });
  });

  it("shows only light dark system controls and separates mode from tone", async () => {
    render(<PreferencesPanel />);

    expect(await screen.findByText("themeModeToneHint")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "themeLight" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "themeDark" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "themeSystem" })).toBeInTheDocument();
    expect(screen.queryByText("themePresetTitle")).not.toBeInTheDocument();
    expect(screen.queryByText("themePreset_warm_gold")).not.toBeInTheDocument();
  });
});
