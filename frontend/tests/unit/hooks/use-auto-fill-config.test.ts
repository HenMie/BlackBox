import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  type AutoFillConfig,
  type AutoFillConfigUpsert,
  useAutoFillConfig,
} from "@/hooks/use-auto-fill-config";
import { api } from "@/lib/api";
import {
  advanceSessionEpoch,
  AuthSessionChangedError,
  runSessionResets,
} from "@/lib/session-reset";

vi.mock("@/lib/api", () => ({ api: vi.fn() }));

const mockApi = vi.mocked(api);

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((promiseResolve, promiseReject) => {
    resolve = promiseResolve;
    reject = promiseReject;
  });
  return { promise, resolve, reject };
}

function autoFillConfig(id: string, userId: string): AutoFillConfig {
  return {
    id,
    user_id: userId,
    character_id: "shared-character",
    enabled: true,
    scheme_id: null,
    table_scheme_id: null,
    context_depth: 24,
    update_frequency: 6,
    table_configs: {},
    created_at: "2026-08-11T00:00:00Z",
    updated_at: "2026-08-11T00:00:00Z",
  };
}

const saveBody: AutoFillConfigUpsert = {
  enabled: true,
  context_depth: 24,
  update_frequency: 6,
  table_configs: {},
};

describe("useAutoFillConfig", () => {
  beforeEach(() => {
    mockApi.mockReset();
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "account-a-token");
  });

  it("ignores a previous account refresh and reloads the current account", async () => {
    const previousRequest = createDeferred<AutoFillConfig | null>();
    const currentRequest = createDeferred<AutoFillConfig | null>();
    mockApi
      .mockReturnValueOnce(previousRequest.promise)
      .mockReturnValueOnce(currentRequest.promise);

    const view = renderHook(() => useAutoFillConfig("shared-character"));
    await waitFor(() => expect(mockApi).toHaveBeenCalledTimes(1));

    localStorage.setItem("blackbox_access_token", "account-b-token");
    act(() => {
      advanceSessionEpoch();
      runSessionResets();
    });

    expect(view.result.current.config).toBeNull();
    expect(view.result.current.loading).toBe(true);
    await waitFor(() => expect(mockApi).toHaveBeenCalledTimes(2));

    await act(async () => {
      previousRequest.resolve(autoFillConfig("account-a-config", "account-a"));
      await previousRequest.promise;
    });
    expect(view.result.current.config).toBeNull();
    expect(view.result.current.loading).toBe(true);

    await act(async () => {
      currentRequest.resolve(autoFillConfig("account-b-config", "account-b"));
      await currentRequest.promise;
    });
    await waitFor(() => {
      expect(view.result.current.config?.id).toBe("account-b-config");
      expect(view.result.current.loading).toBe(false);
    });
  });

  it("rejects a save that completes after the authenticated session changes", async () => {
    const previousSave = createDeferred<AutoFillConfig>();
    const currentRequest = createDeferred<AutoFillConfig | null>();
    mockApi
      .mockResolvedValueOnce(autoFillConfig("account-a-config", "account-a"))
      .mockReturnValueOnce(previousSave.promise)
      .mockReturnValueOnce(currentRequest.promise);

    const view = renderHook(() => useAutoFillConfig("shared-character"));
    await waitFor(() => {
      expect(view.result.current.config?.id).toBe("account-a-config");
    });

    let savePromise!: ReturnType<typeof view.result.current.save>;
    act(() => {
      savePromise = view.result.current.save(saveBody);
    });
    await waitFor(() => expect(view.result.current.saving).toBe(true));

    localStorage.setItem("blackbox_access_token", "account-b-token");
    act(() => {
      advanceSessionEpoch();
      runSessionResets();
    });

    expect(view.result.current.config).toBeNull();
    expect(view.result.current.saving).toBe(false);
    await waitFor(() => expect(mockApi).toHaveBeenCalledTimes(3));

    const staleSaveRejection = expect(savePromise).rejects.toBeInstanceOf(
      AuthSessionChangedError,
    );
    await act(async () => {
      previousSave.resolve(autoFillConfig("stale-account-a-save", "account-a"));
      await staleSaveRejection;
    });
    expect(view.result.current.config).toBeNull();

    await act(async () => {
      currentRequest.resolve(autoFillConfig("account-b-config", "account-b"));
      await currentRequest.promise;
    });
    await waitFor(() => {
      expect(view.result.current.config?.id).toBe("account-b-config");
    });
  });

  it("clears pending account data without reloading after logout", async () => {
    const previousRequest = createDeferred<AutoFillConfig | null>();
    mockApi.mockReturnValueOnce(previousRequest.promise);

    const view = renderHook(() => useAutoFillConfig("shared-character"));
    await waitFor(() => expect(mockApi).toHaveBeenCalledTimes(1));

    localStorage.removeItem("blackbox_access_token");
    act(() => {
      advanceSessionEpoch();
      runSessionResets();
    });

    expect(view.result.current.config).toBeNull();
    expect(view.result.current.loading).toBe(false);
    expect(view.result.current.error).toBeNull();
    expect(mockApi).toHaveBeenCalledTimes(1);

    await act(async () => {
      previousRequest.resolve(autoFillConfig("account-a-config", "account-a"));
      await previousRequest.promise;
    });

    expect(view.result.current.config).toBeNull();
    expect(view.result.current.loading).toBe(false);
  });
});
