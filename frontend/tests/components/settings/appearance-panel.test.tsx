import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  displaySettings: {
    font_scale: "md",
    chat_timestamp_format: "time_only",
    theme_preset: "warm_gold",
  },
  status: "idle_synced",
  lastError: null as string | null,
  isReady: true,
  retrySave: vi.fn(),
  updateDisplaySettings: vi.fn(),
}));

vi.mock("next-intl", () => ({
  useLocale: () => "en",
  useTranslations: () => (key: string, values?: Record<string, string>) => {
    if (!values) return key;
    return Object.entries(values).reduce(
      (text, [name, value]) => text.replace(`{${name}}`, value),
      key,
    );
  },
}));

vi.mock("@/components/settings/display-preferences-provider", () => ({
  FONT_SCALE_OPTIONS: ["sm", "md", "lg", "xl"],
  CHAT_TIMESTAMP_FORMAT_OPTIONS: ["time_only", "time_with_date", "relative"],
  THEME_PRESET_OPTIONS: ["warm_gold", "ink_amber", "moss_jade"],
  getDefaultDisplaySettings: () => ({
    font_scale: "md",
    chat_timestamp_format: "time_only",
    theme_preset: "warm_gold",
  }),
  useDisplayPreferences: () => ({
    displaySettings: mocks.displaySettings,
    status: mocks.status,
    lastError: mocks.lastError,
    isReady: mocks.isReady,
    retrySave: mocks.retrySave,
    updateDisplaySettings: mocks.updateDisplaySettings,
  }),
}));

import { AppearancePanel } from "@/components/settings/appearance-panel";

describe("AppearancePanel", () => {
  beforeEach(() => {
    mocks.displaySettings = { font_scale: "md", chat_timestamp_format: "time_only", theme_preset: "warm_gold" };
    mocks.status = "idle_synced";
    mocks.lastError = null;
    mocks.isReady = true;
    mocks.retrySave.mockReset();
    mocks.updateDisplaySettings.mockReset();
  });

  it("renders the appearance intro and live preview", () => {
    render(<AppearancePanel />);

    expect(screen.getByText("appearancePanel")).toBeInTheDocument();
    expect(screen.getByText("appearancePreviewTitle")).toBeInTheDocument();
    expect(screen.getByText("themePresetTitle")).toBeInTheDocument();
    expect(
      screen.getByText("appearancePreviewConversation"),
    ).toBeInTheDocument();
    expect(screen.queryByText("appearanceSyncTitle")).not.toBeInTheDocument();
    expect(screen.queryByText("idle_synced")).not.toBeInTheDocument();
  });

  it("updates font scale through provider state", async () => {
    const user = userEvent.setup();
    render(<AppearancePanel />);

    await user.click(screen.getByRole("button", { name: "fontScaleOption_lg" }));

    expect(mocks.updateDisplaySettings).toHaveBeenCalledWith({
      font_scale: "lg",
      chat_timestamp_format: "time_only",
      theme_preset: "warm_gold",
    });
  });

  it("updates timestamp format through provider state", async () => {
    const user = userEvent.setup();
    render(<AppearancePanel />);

    await user.click(
      screen.getByRole("radio", { name: /timestampOption_relative/i }),
    );

    expect(mocks.updateDisplaySettings).toHaveBeenCalledWith({
      font_scale: "md",
      chat_timestamp_format: "relative",
      theme_preset: "warm_gold",
    });
  });

  it("updates theme preset through provider state and uses themed preview surface", async () => {
    const user = userEvent.setup();
    render(<AppearancePanel />);

    await user.click(screen.getByRole("radio", { name: /themePreset_ink_amber/i }));

    expect(mocks.updateDisplaySettings).toHaveBeenCalledWith({
      font_scale: "md",
      chat_timestamp_format: "time_only",
      theme_preset: "ink_amber",
    });
    expect(document.querySelector(".theme-appearance-preset-preview-surface")).not.toBeNull();
  });

  it("keeps the preview focused on one themed owned bubble plus one neutral reading bubble", () => {
    const { container } = render(<AppearancePanel />);

    const previewSurface = container.querySelector(
      ".theme-appearance-preset-preview-surface.overflow-hidden",
    );
    expect(previewSurface).not.toBeNull();
    expect(screen.getByText("appearancePreviewConversation")).toBeInTheDocument();

    const themedBubble = container.querySelector(".bg-primary.text-primary-foreground");
    expect(themedBubble).not.toBeNull();

    const neutralBubble = container.querySelector(
      ".border.border-border\\/50.bg-background\\/90",
    );
    expect(neutralBubble).not.toBeNull();
  });

  it("shows retry action when save is unsynced", async () => {
    const user = userEvent.setup();
    mocks.status = "save_error_unsynced";
    mocks.lastError = "Backend refused display settings";

    render(<AppearancePanel />);

    const alert = screen.getByRole("alert", { name: "appearanceSaveErrorTitle" });
    expect(alert).toHaveAccessibleDescription("Backend refused display settings");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(alert).toHaveTextContent("Backend refused display settings");

    await user.click(screen.getByRole("button", { name: /retryAppearanceSave/i }));
    expect(mocks.retrySave).toHaveBeenCalledTimes(1);
  });
});
