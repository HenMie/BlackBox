import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  api: vi.fn(),
  getAccessToken: vi.fn(),
  onAuthStateChanged: vi.fn(),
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

vi.mock("@/lib/auth", () => ({
  getAccessToken: () => mocks.getAccessToken(),
  onAuthStateChanged: (listener: () => void) => mocks.onAuthStateChanged(listener),
}));

import {
  DisplayPreferencesProvider,
  useDisplayPreferences,
} from "@/components/settings/display-preferences-provider";
import { SessionResetBoundary } from "@/components/session-reset-boundary";
import { advanceSessionEpoch } from "@/lib/session-reset";

function Harness() {
  const {
    displaySettings,
    status,
    lastError,
    updateDisplaySettings,
    retrySave,
  } = useDisplayPreferences();

  return (
    <div>
      <div data-testid="font-scale">{displaySettings.font_scale}</div>
      <div data-testid="timestamp-format">{displaySettings.chat_timestamp_format}</div>
      <div data-testid="sync-state">{status}</div>
      <div data-testid="error-message">{lastError ?? ""}</div>
      <button
        type="button"
        onClick={() =>
          updateDisplaySettings({
            font_scale: "xl",
            chat_timestamp_format: "relative",
            theme_preset: "moss_jade",
          })
        }
      >
        update
      </button>
      <button type="button" onClick={retrySave}>
        retry
      </button>
    </div>
  );
}

function renderProvider() {
  return render(
    <SessionResetBoundary>
      <DisplayPreferencesProvider>
        <Harness />
      </DisplayPreferencesProvider>
    </SessionResetBoundary>,
  );
}

function emitSessionChange(accessToken: string | null) {
  mocks.getAccessToken.mockReturnValue(accessToken);
  advanceSessionEpoch();
  const listeners = mocks.onAuthStateChanged.mock.calls.map(
    ([listener]) => listener as () => void,
  );
  act(() => {
    listeners.forEach((listener) => listener());
  });
}

describe("DisplayPreferencesProvider", () => {
  beforeEach(() => {
    mocks.api.mockReset();
    mocks.getAccessToken.mockReset().mockReturnValue("token");
    mocks.onAuthStateChanged.mockReset().mockReturnValue(() => {});
    window.history.replaceState({}, "", "/settings");
    document.documentElement.style.removeProperty("--font-size-body");
    document.documentElement.style.removeProperty("--font-size-timestamp");
    document.documentElement.style.removeProperty("--chat-avatar-size");
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("bootstraps from /v1/auth/me and applies font tokens", async () => {
    mocks.api.mockResolvedValueOnce({
      display_settings: {
        font_scale: "lg",
        chat_timestamp_format: "time_with_date",
        theme_preset: "ink_amber",
      },
    });

    renderProvider();

    await waitFor(() => {
      expect(screen.getByTestId("font-scale")).toHaveTextContent("lg");
      expect(screen.getByTestId("sync-state")).toHaveTextContent("idle_synced");
      expect(document.documentElement.style.getPropertyValue("--font-size-body")).toBe("16px");
      expect(document.documentElement.style.getPropertyValue("--font-size-timestamp")).toBe("11px");
      expect(document.documentElement.style.getPropertyValue("--chat-avatar-size")).toBe("2.25rem");
      expect(document.documentElement).toHaveAttribute("data-theme-preset", "ink_amber");
    });
  });

  it("autosaves updated snapshot after debounce", async () => {
    mocks.api.mockResolvedValueOnce({
      display_settings: {
        font_scale: "md",
        chat_timestamp_format: "time_only",
        theme_preset: "warm_gold",
      },
    });
    mocks.api.mockResolvedValueOnce({});
    renderProvider();

    await waitFor(() => {
      expect(screen.getByTestId("sync-state")).toHaveTextContent("idle_synced");
    });

    fireEvent.click(screen.getByRole("button", { name: "update" }));
    expect(screen.getByTestId("font-scale")).toHaveTextContent("xl");
    expect(screen.getByTestId("sync-state")).toHaveTextContent("dirty_previewing");

    await waitFor(
      () => {
        expect(mocks.api).toHaveBeenLastCalledWith("/v1/auth/me", {
          method: "PATCH",
          body: JSON.stringify({
            display_settings: {
              font_scale: "xl",
              chat_timestamp_format: "relative",
              theme_preset: "moss_jade",
            },
          }),
        });
      },
      { timeout: 2000 },
    );
  });

  it("cancels a pending debounced save when the session logs out", async () => {
    mocks.api.mockResolvedValueOnce({
      display_settings: {
        font_scale: "md",
        chat_timestamp_format: "time_only",
        theme_preset: "warm_gold",
      },
    });
    renderProvider();
    await waitFor(() => {
      expect(screen.getByTestId("sync-state")).toHaveTextContent("idle_synced");
    });
    vi.useFakeTimers();

    fireEvent.click(screen.getByRole("button", { name: "update" }));
    expect(screen.getByTestId("sync-state")).toHaveTextContent("dirty_previewing");
    emitSessionChange(null);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(800);
    });

    expect(mocks.api).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId("font-scale")).toHaveTextContent("md");
    expect(screen.getByTestId("sync-state")).toHaveTextContent("idle_synced");
  });

  it("ignores a bootstrap response that resolves after logout", async () => {
    let resolveBootstrap!: (value: unknown) => void;
    mocks.api.mockReturnValueOnce(
      new Promise((resolve) => {
        resolveBootstrap = resolve;
      }),
    );
    renderProvider();
    await waitFor(() => expect(mocks.api).toHaveBeenCalledWith("/v1/auth/me"));

    emitSessionChange(null);
    await act(async () => {
      resolveBootstrap({
        display_settings: {
          font_scale: "xl",
          chat_timestamp_format: "relative",
          theme_preset: "moss_jade",
        },
      });
    });

    expect(screen.getByTestId("font-scale")).toHaveTextContent("md");
    expect(screen.getByTestId("timestamp-format")).toHaveTextContent("time_only");
    expect(screen.getByTestId("sync-state")).toHaveTextContent("idle_synced");
  });

  it("ignores a save failure that resolves after logout", async () => {
    mocks.api.mockResolvedValueOnce({
      display_settings: {
        font_scale: "md",
        chat_timestamp_format: "time_only",
        theme_preset: "warm_gold",
      },
    });
    let rejectSave!: (error: Error) => void;
    mocks.api.mockReturnValueOnce(
      new Promise((_resolve, reject) => {
        rejectSave = reject;
      }),
    );
    renderProvider();
    await waitFor(() => {
      expect(screen.getByTestId("sync-state")).toHaveTextContent("idle_synced");
    });
    vi.useFakeTimers();

    fireEvent.click(screen.getByRole("button", { name: "update" }));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(800);
    });
    expect(mocks.api).toHaveBeenCalledTimes(2);

    emitSessionChange(null);
    await act(async () => {
      rejectSave(new Error("previous account save failed"));
    });

    expect(screen.getByTestId("sync-state")).toHaveTextContent("idle_synced");
    expect(screen.getByTestId("error-message")).toHaveTextContent("");
    expect(screen.getByTestId("font-scale")).toHaveTextContent("md");
  });

  it("bootstraps display settings when a new session logs in", async () => {
    mocks.getAccessToken.mockReturnValue(null);
    renderProvider();
    expect(mocks.api).not.toHaveBeenCalled();

    mocks.api.mockResolvedValueOnce({
      display_settings: {
        font_scale: "lg",
        chat_timestamp_format: "time_with_date",
        theme_preset: "ink_amber",
      },
    });
    emitSessionChange("account-b-token");

    await waitFor(() => {
      expect(mocks.api).toHaveBeenCalledWith("/v1/auth/me");
      expect(screen.getByTestId("font-scale")).toHaveTextContent("lg");
      expect(screen.getByTestId("timestamp-format")).toHaveTextContent("time_with_date");
      expect(screen.getByTestId("sync-state")).toHaveTextContent("idle_synced");
    });
  });
});
