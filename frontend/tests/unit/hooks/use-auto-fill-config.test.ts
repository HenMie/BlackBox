import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  type AutoFillConfig,
  type AutoFillConfigUpsert,
  resetAutoFillConfigSession,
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
    localStorage.clear();
    resetAutoFillConfigSession();
    mockApi.mockReset();
    localStorage.setItem("blackbox_access_token", "account-a-token");
  });

  it("shares one initial read across consumers", async () => {
    const response = createDeferred<AutoFillConfig | null>();
    mockApi.mockReturnValueOnce(response.promise);

    const view = renderHook(() => ({
      first: useAutoFillConfig("shared-character"),
      second: useAutoFillConfig("shared-character"),
    }));
    await waitFor(() => expect(mockApi).toHaveBeenCalledTimes(1));
    expect(view.result.current.first.loading).toBe(true);
    expect(view.result.current.second.loading).toBe(true);

    await act(async () => {
      response.resolve(autoFillConfig("shared-config", "account-a"));
      await response.promise;
    });

    await waitFor(() => {
      expect(view.result.current.first.config?.id).toBe("shared-config");
      expect(view.result.current.second.config?.id).toBe("shared-config");
    });
    expect(view.result.current.first.loading).toBe(false);
    expect(view.result.current.second.loading).toBe(false);
    expect(mockApi).toHaveBeenCalledTimes(1);
  });

  it("broadcasts a saved config to sibling consumers", async () => {
    const initialConfig = autoFillConfig("initial-config", "account-a");
    const savedConfig = {
      ...autoFillConfig("saved-config", "account-a"),
      table_scheme_id: "table-scheme-b",
      updated_at: "2026-08-11T00:01:00Z",
    };
    mockApi
      .mockResolvedValueOnce(initialConfig)
      .mockResolvedValueOnce(savedConfig);

    const view = renderHook(() => ({
      editor: useAutoFillConfig("shared-character"),
      navigation: useAutoFillConfig("shared-character"),
    }));
    await waitFor(() => {
      expect(view.result.current.editor.config?.id).toBe("initial-config");
      expect(view.result.current.navigation.config?.id).toBe("initial-config");
    });

    await act(async () => {
      await view.result.current.editor.save(saveBody);
    });

    expect(view.result.current.editor.config?.id).toBe("saved-config");
    expect(view.result.current.navigation.config?.id).toBe("saved-config");
    expect(view.result.current.navigation.config?.table_scheme_id).toBe("table-scheme-b");
    expect(view.result.current.navigation.saving).toBe(false);
    expect(mockApi).toHaveBeenCalledTimes(2);
    expect(mockApi).toHaveBeenLastCalledWith(
      "/v1/memory/table-fill/auto-config/shared-character",
      expect.objectContaining({ method: "PUT" }),
    );
  });

  it("does not let a shared stale read overwrite a saved config", async () => {
    const staleRead = createDeferred<AutoFillConfig | null>();
    const savedConfig = autoFillConfig("saved-config", "account-a");
    mockApi
      .mockReturnValueOnce(staleRead.promise)
      .mockResolvedValueOnce(savedConfig);

    const view = renderHook(() => ({
      editor: useAutoFillConfig("shared-character"),
      navigation: useAutoFillConfig("shared-character"),
    }));
    await waitFor(() => expect(mockApi).toHaveBeenCalledTimes(1));

    let sharedRead!: Promise<void>;
    act(() => {
      sharedRead = view.result.current.navigation.refresh();
    });
    expect(mockApi).toHaveBeenCalledTimes(1);

    await act(async () => {
      await view.result.current.editor.save(saveBody);
    });
    expect(view.result.current.editor.config?.id).toBe("saved-config");
    expect(view.result.current.navigation.config?.id).toBe("saved-config");

    await act(async () => {
      staleRead.resolve(autoFillConfig("stale-config", "account-a"));
      await sharedRead;
    });
    expect(view.result.current.editor.config?.id).toBe("saved-config");
    expect(view.result.current.navigation.config?.id).toBe("saved-config");
  });

  it("ignores an older save response from a sibling consumer", async () => {
    const firstSave = createDeferred<AutoFillConfig>();
    const secondSave = createDeferred<AutoFillConfig>();
    mockApi
      .mockResolvedValueOnce(autoFillConfig("initial-config", "account-a"))
      .mockReturnValueOnce(firstSave.promise)
      .mockReturnValueOnce(secondSave.promise);

    const view = renderHook(() => ({
      first: useAutoFillConfig("shared-character"),
      second: useAutoFillConfig("shared-character"),
    }));
    await waitFor(() => {
      expect(view.result.current.first.config?.id).toBe("initial-config");
    });

    let firstSavePromise!: ReturnType<typeof view.result.current.first.save>;
    let secondSavePromise!: ReturnType<typeof view.result.current.second.save>;
    act(() => {
      firstSavePromise = view.result.current.first.save(saveBody);
      secondSavePromise = view.result.current.second.save(saveBody);
    });
    await waitFor(() => expect(mockApi).toHaveBeenCalledTimes(3));

    await act(async () => {
      secondSave.resolve(autoFillConfig("newer-save", "account-a"));
      await secondSavePromise;
    });
    expect(view.result.current.first.config?.id).toBe("newer-save");
    expect(view.result.current.second.config?.id).toBe("newer-save");

    await act(async () => {
      firstSave.resolve(autoFillConfig("older-save", "account-a"));
      await firstSavePromise;
    });
    expect(view.result.current.first.config?.id).toBe("newer-save");
    expect(view.result.current.second.config?.id).toBe("newer-save");
    expect(view.result.current.first.saving).toBe(false);
    expect(view.result.current.second.saving).toBe(false);
  });

  it("keeps a shared read valid when a save fails", async () => {
    const currentRead = createDeferred<AutoFillConfig | null>();
    mockApi
      .mockReturnValueOnce(currentRead.promise)
      .mockRejectedValueOnce(new Error("save rejected"));

    const view = renderHook(() => ({
      editor: useAutoFillConfig("shared-character"),
      navigation: useAutoFillConfig("shared-character"),
    }));
    await waitFor(() => expect(mockApi).toHaveBeenCalledTimes(1));

    let sharedRead!: Promise<void>;
    act(() => {
      sharedRead = view.result.current.navigation.refresh();
    });
    await act(async () => {
      await expect(view.result.current.editor.save(saveBody)).rejects.toThrow(
        "save rejected",
      );
    });

    await act(async () => {
      currentRead.resolve(autoFillConfig("current-config", "account-a"));
      await sharedRead;
    });
    expect(view.result.current.editor.config?.id).toBe("current-config");
    expect(view.result.current.navigation.config?.id).toBe("current-config");
    expect(view.result.current.editor.loading).toBe(false);
    expect(view.result.current.navigation.loading).toBe(false);
  });

  it("ignores a previous account refresh and reloads the current account", async () => {
    const previousRequest = createDeferred<AutoFillConfig | null>();
    const currentRequest = createDeferred<AutoFillConfig | null>();
    mockApi
      .mockReturnValueOnce(previousRequest.promise)
      .mockReturnValueOnce(currentRequest.promise);

    const view = renderHook(() => ({
      first: useAutoFillConfig("shared-character"),
      second: useAutoFillConfig("shared-character"),
    }));
    await waitFor(() => expect(mockApi).toHaveBeenCalledTimes(1));

    localStorage.setItem("blackbox_access_token", "account-b-token");
    act(() => {
      advanceSessionEpoch();
      runSessionResets();
    });

    expect(view.result.current.first.config).toBeNull();
    expect(view.result.current.second.config).toBeNull();
    expect(view.result.current.first.loading).toBe(true);
    expect(view.result.current.second.loading).toBe(true);
    await waitFor(() => expect(mockApi).toHaveBeenCalledTimes(2));

    await act(async () => {
      previousRequest.resolve(autoFillConfig("account-a-config", "account-a"));
      await previousRequest.promise;
    });
    expect(view.result.current.first.config).toBeNull();
    expect(view.result.current.second.config).toBeNull();
    expect(view.result.current.first.loading).toBe(true);
    expect(view.result.current.second.loading).toBe(true);

    await act(async () => {
      currentRequest.resolve(autoFillConfig("account-b-config", "account-b"));
      await currentRequest.promise;
    });
    await waitFor(() => {
      expect(view.result.current.first.config?.id).toBe("account-b-config");
      expect(view.result.current.second.config?.id).toBe("account-b-config");
      expect(view.result.current.first.loading).toBe(false);
      expect(view.result.current.second.loading).toBe(false);
    });
    expect(mockApi).toHaveBeenCalledTimes(2);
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
