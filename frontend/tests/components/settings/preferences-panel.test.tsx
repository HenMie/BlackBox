import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  theme: "system",
  setTheme: vi.fn(),
  api: vi.fn(),
}));
const translate = vi.hoisted(() => (key: string) => key);

vi.mock("next-intl", () => ({
  useTranslations: () => translate,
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

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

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

  it("shows the concrete timezone load failure", async () => {
    mocks.api.mockRejectedValueOnce(new Error("timezone profile offline"));

    render(<PreferencesPanel />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "timezone profile offline",
    );
    expect(screen.getByLabelText("timezone")).toHaveValue("Asia/Shanghai");
  });

  it("shows the concrete timezone save failure", async () => {
    const user = userEvent.setup();
    const saveRequest = createDeferred<unknown>();
    mocks.api
      .mockResolvedValueOnce({ timezone: "UTC" })
      .mockReturnValueOnce(saveRequest.promise);

    render(<PreferencesPanel />);

    const input = await screen.findByRole("combobox", { name: "timezone" });
    expect(input).toHaveValue("UTC");
    await user.clear(input);
    await user.type(input, "Europe/London");
    await user.click(screen.getByRole("button", { name: "save" }));

    const savingButton = await screen.findByRole("button", { name: "saving" });
    expect(savingButton).toBeDisabled();
    expect(savingButton).toHaveAttribute("aria-busy", "true");
    expect(savingButton).toHaveAttribute("aria-live", "polite");
    expect(savingButton).toHaveAttribute("aria-atomic", "true");
    expect(savingButton.querySelector(".animate-spin")).toHaveAttribute("aria-hidden", "true");

    saveRequest.reject(new Error("timezone write denied"));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "timezone write denied",
    );
    expect(input).toHaveValue("Europe/London");
  });
});
