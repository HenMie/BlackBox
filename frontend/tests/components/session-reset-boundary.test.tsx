import { describe, expect, it, vi } from "vitest";
import { render } from "@testing-library/react";
import { SessionResetBoundary } from "@/components/session-reset-boundary";
import { setRefreshedTokens, setTokens } from "@/lib/auth";
import {
  getSessionEpoch,
  registerSessionReset,
} from "@/lib/session-reset";

describe("SessionResetBoundary", () => {
  it("resets on identity establishment but not same-session token rotation", () => {
    localStorage.clear();
    const reset = vi.fn();
    const unregister = registerSessionReset(reset);
    const view = render(
      <SessionResetBoundary>
        <div>content</div>
      </SessionResetBoundary>,
    );

    setTokens("access-a", "refresh-a");
    expect(reset).toHaveBeenCalledTimes(1);

    const epoch = getSessionEpoch();
    expect(setRefreshedTokens("access-a-2", "refresh-a-2", epoch, "refresh-a")).toBe(true);
    expect(reset).toHaveBeenCalledTimes(1);

    view.unmount();
    unregister();
  });

  it("does not reset for a same-account cross-tab token rotation", () => {
    localStorage.clear();
    const token = (subject: string, version: number) =>
      `header.${btoa(JSON.stringify({ sub: subject, version }))}.signature`;
    const reset = vi.fn();
    const unregister = registerSessionReset(reset);
    const view = render(
      <SessionResetBoundary>
        <div>content</div>
      </SessionResetBoundary>,
    );

    window.dispatchEvent(
      new StorageEvent("storage", {
        key: "blackbox_access_token",
        oldValue: token("account-a", 1),
        newValue: token("account-a", 2),
      }),
    );
    expect(reset).not.toHaveBeenCalled();

    window.dispatchEvent(
      new StorageEvent("storage", {
        key: "blackbox_access_token",
        oldValue: token("account-a", 2),
        newValue: token("account-b", 1),
      }),
    );
    expect(reset).toHaveBeenCalledTimes(1);

    view.unmount();
    unregister();
  });
});
