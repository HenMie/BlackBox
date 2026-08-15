import { beforeEach, describe, expect, it, vi } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { useMemoryHealth } from "@/hooks/use-memory-health";

vi.mock("@/lib/api", () => ({
  api: vi.fn(),
}));

import { api } from "@/lib/api";

const mockedApi = api as ReturnType<typeof vi.fn>;

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

describe("useMemoryHealth", () => {
  beforeEach(() => {
    mockedApi.mockReset();
  });

  it("loads memory health for the current character", async () => {
    mockedApi.mockResolvedValueOnce({
      character_id: "char-1",
      is_stale: true,
      stale_tables: ["world_anchor"],
      tables: [],
    });

    const { result } = renderHook(() => useMemoryHealth("char-1"));

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(mockedApi).toHaveBeenCalledWith("/v1/memory/health/char-1");
    expect(result.current.health?.is_stale).toBe(true);
  });

  it("exposes fetch failure explicitly", async () => {
    mockedApi.mockRejectedValueOnce(new Error("boom"));

    const { result } = renderHook(() => useMemoryHealth("char-1"));

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.health).toBeNull();
    expect(result.current.error).toBe("boom");
  });

  it("keeps previous health visible when refresh fails", async () => {
    mockedApi
      .mockResolvedValueOnce({
        character_id: "char-1",
        is_stale: false,
        stale_tables: [],
        tables: [],
      })
      .mockRejectedValueOnce(new Error("health endpoint unavailable"));

    const { result } = renderHook(() => useMemoryHealth("char-1"));

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });
    expect(result.current.health?.is_stale).toBe(false);

    await act(async () => {
      await result.current.fetchHealth();
    });

    expect(result.current.health?.is_stale).toBe(false);
    expect(result.current.error).toBe("health endpoint unavailable");
  });

  it("keeps a fetch error visible while retrying and clears it only after success", async () => {
    const retryResponse = createDeferred<{
      character_id: string;
      is_stale: boolean;
      stale_tables: string[];
      tables: [];
    }>();
    mockedApi
      .mockRejectedValueOnce(new Error("health endpoint unavailable"))
      .mockReturnValueOnce(retryResponse.promise);

    const { result } = renderHook(() => useMemoryHealth("char-1"));

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });
    expect(result.current.error).toBe("health endpoint unavailable");

    let retryPromise: Promise<unknown> | undefined;
    act(() => {
      retryPromise = result.current.fetchHealth();
    });

    expect(result.current.loading).toBe(true);
    expect(result.current.error).toBe("health endpoint unavailable");

    await act(async () => {
      retryResponse.resolve({
        character_id: "char-1",
        is_stale: false,
        stale_tables: [],
        tables: [],
      });
      await retryPromise;
    });

    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("ignores delayed health from a previous character", async () => {
    const charOneResponse = createDeferred<{
      character_id: string;
      is_stale: boolean;
      stale_tables: string[];
      tables: [];
    }>();
    const charTwoResponse = createDeferred<{
      character_id: string;
      is_stale: boolean;
      stale_tables: string[];
      tables: [];
    }>();
    mockedApi.mockImplementation((path: string) =>
      path.endsWith("/char-1") ? charOneResponse.promise : charTwoResponse.promise,
    );

    const { result, rerender } = renderHook(
      ({ characterId }: { characterId: string | null }) =>
        useMemoryHealth(characterId),
      { initialProps: { characterId: "char-1" } },
    );

    await waitFor(() => {
      expect(mockedApi).toHaveBeenCalledWith("/v1/memory/health/char-1");
    });

    rerender({ characterId: "char-2" });

    await waitFor(() => {
      expect(mockedApi).toHaveBeenCalledWith("/v1/memory/health/char-2");
    });

    charTwoResponse.resolve({
      character_id: "char-2",
      is_stale: false,
      stale_tables: [],
      tables: [],
    });

    await waitFor(() => {
      expect(result.current.health?.character_id).toBe("char-2");
    });

    charOneResponse.resolve({
      character_id: "char-1",
      is_stale: true,
      stale_tables: ["world_anchor"],
      tables: [],
    });

    await act(async () => {
      await charOneResponse.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.health?.character_id).toBe("char-2");
    expect(result.current.health?.is_stale).toBe(false);
  });

  it("invalidates delayed health when characterId becomes null", async () => {
    const charOneResponse = createDeferred<{
      character_id: string;
      is_stale: boolean;
      stale_tables: string[];
      tables: [];
    }>();
    mockedApi.mockReturnValue(charOneResponse.promise);

    const { result, rerender } = renderHook(
      ({ characterId }: { characterId: string | null }) =>
        useMemoryHealth(characterId),
      { initialProps: { characterId: "char-1" } },
    );

    await waitFor(() => {
      expect(mockedApi).toHaveBeenCalledWith("/v1/memory/health/char-1");
    });

    rerender({ characterId: null });

    expect(result.current.health).toBeNull();
    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(false);

    charOneResponse.resolve({
      character_id: "char-1",
      is_stale: true,
      stale_tables: ["world_anchor"],
      tables: [],
    });

    await act(async () => {
      await charOneResponse.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.health).toBeNull();
    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(false);
  });
});
