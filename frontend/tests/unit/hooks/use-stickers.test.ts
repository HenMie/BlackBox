import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import {
  useStickerPackDetail,
  useStickerPacks,
  useStickerSearch,
  type Sticker,
  type StickerPackWithStickers,
} from "@/hooks/use-stickers";
import { server } from "../../mocks/server";

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

function buildStickerPack(
  packId: string,
  stickers: Sticker[] = [],
): StickerPackWithStickers {
  return {
    id: packId,
    name: `${packId} name`,
    cover_url: null,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    stickers,
  };
}

describe("useStickerPacks", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("fetches sticker packs on mount", async () => {
    const { result } = renderHook(() => useStickerPacks());

    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    // MSW handler returns empty array for sticker packs
    expect(result.current.packs).toEqual([]);
    expect(result.current.error).toBeNull();
  });

  it("starts with loading true and empty packs", () => {
    const { result } = renderHook(() => useStickerPacks());

    expect(result.current.loading).toBe(true);
    expect(result.current.packs).toEqual([]);
  });

  it("transitions from loading to loaded", async () => {
    const { result } = renderHook(() => useStickerPacks());

    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.loading).toBe(false);
  });

  it("refresh reloads packs", async () => {
    const { result } = renderHook(() => useStickerPacks());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    await act(async () => {
      await result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.packs).toEqual([]);
  });

  it("exposes createPack and deletePack callbacks", async () => {
    const { result } = renderHook(() => useStickerPacks());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(typeof result.current.createPack).toBe("function");
    expect(typeof result.current.deletePack).toBe("function");
  });
});

describe("useStickerPackDetail", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("adds a sticker to an explicit pack id", async () => {
    let capturedPackId = "";
    let capturedBody: unknown = null;
    server.use(
      http.get("/api/v1/stickers/packs/:packId", ({ params }) =>
        HttpResponse.json({
          id: params.packId,
          name: "Current pack",
          cover_url: null,
          created_at: "2026-01-01T00:00:00Z",
          updated_at: "2026-01-01T00:00:00Z",
          stickers: [],
        }),
      ),
      http.post("/api/v1/stickers/packs/:packId/stickers", async ({ params, request }) => {
        capturedPackId = String(params.packId);
        capturedBody = await request.json();
        return HttpResponse.json(
          {
            id: "sticker-1",
            pack_id: params.packId,
            media_asset_id: "asset-1",
            tags: "happy, wave",
            created_at: "2026-01-01T00:00:00Z",
          },
          { status: 201 },
        );
      }),
    );
    const { result } = renderHook(() => useStickerPackDetail("pack-current"));

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    let sticker: unknown;
    await act(async () => {
      sticker = await result.current.addStickerToPack(
        "pack-target",
        "asset-1",
        "happy, wave",
      );
    });

    expect(capturedPackId).toBe("pack-target");
    expect(capturedBody).toEqual({
      media_asset_id: "asset-1",
      tags: "happy, wave",
    });
    expect(sticker).toMatchObject({
      id: "sticker-1",
      pack_id: "pack-target",
    });
  });

  it("keeps existing pack detail visible when refresh fails", async () => {
    server.use(
      http.get("/api/v1/stickers/packs/:packId", ({ params }) =>
        HttpResponse.json({
          id: params.packId,
          name: "Current pack",
          cover_url: null,
          created_at: "2026-01-01T00:00:00Z",
          updated_at: "2026-01-01T00:00:00Z",
          stickers: [
            {
              id: "sticker-1",
              pack_id: params.packId,
              media_asset_id: "asset-1",
              tags: "happy, wave",
              created_at: "2026-01-01T00:00:00Z",
            },
          ],
        }),
      ),
    );
    const { result } = renderHook(() => useStickerPackDetail("pack-current"));

    await waitFor(() => {
      expect(result.current.pack?.name).toBe("Current pack");
    });

    server.use(
      http.get("/api/v1/stickers/packs/:packId", () =>
        HttpResponse.json(
          { detail: "pack detail offline" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.pack?.stickers[0]?.tags).toBe("happy, wave");
    expect(result.current.error).toBe("pack detail offline");
  });

  it("ignores delayed pack detail from a previous pack id", async () => {
    const firstPackResponse = createDeferred<StickerPackWithStickers>();
    const secondPackResponse = createDeferred<StickerPackWithStickers>();
    const requestedPackIds: string[] = [];

    server.use(
      http.get("/api/v1/stickers/packs/:packId", ({ params }) => {
        const packId = String(params.packId);
        requestedPackIds.push(packId);
        const response =
          packId === "pack-first" ? firstPackResponse : secondPackResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result, rerender } = renderHook(
      ({ packId }) => useStickerPackDetail(packId),
      { initialProps: { packId: "pack-first" } },
    );

    await waitFor(() => {
      expect(requestedPackIds).toContain("pack-first");
    });

    rerender({ packId: "pack-second" });

    await waitFor(() => {
      expect(requestedPackIds).toContain("pack-second");
    });

    secondPackResponse.resolve(buildStickerPack("pack-second"));

    await waitFor(() => {
      expect(result.current.pack?.id).toBe("pack-second");
    });

    firstPackResponse.resolve(buildStickerPack("pack-first"));

    await act(async () => {
      await firstPackResponse.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.pack?.id).toBe("pack-second");
  });

  it("does not remove stickers from the new active pack after an old delete completes", async () => {
    const oldDeleteResponse = createDeferred<void>();
    const sharedSticker: Sticker = {
      id: "sticker-shared",
      pack_id: "pack-current",
      media_asset_id: "asset-1",
      tags: "happy, wave",
      created_at: "2026-01-01T00:00:00Z",
    };

    server.use(
      http.get("/api/v1/stickers/packs/:packId", ({ params }) =>
        HttpResponse.json(
          buildStickerPack(String(params.packId), [
            { ...sharedSticker, pack_id: String(params.packId) },
          ]),
        ),
      ),
      http.delete("/api/v1/stickers/stickers/:stickerId", () =>
        oldDeleteResponse.promise.then(() => new HttpResponse(null, { status: 204 })),
      ),
    );

    const { result, rerender } = renderHook(
      ({ packId }) => useStickerPackDetail(packId),
      { initialProps: { packId: "pack-current" } },
    );

    await waitFor(() => {
      expect(result.current.pack?.id).toBe("pack-current");
    });

    let deletePromise: Promise<void> = Promise.resolve();
    act(() => {
      deletePromise = result.current.deleteSticker("sticker-shared");
    });

    rerender({ packId: "pack-next" });

    await waitFor(() => {
      expect(result.current.pack?.id).toBe("pack-next");
    });

    oldDeleteResponse.resolve();

    await act(async () => {
      await deletePromise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.pack?.id).toBe("pack-next");
    expect(result.current.pack?.stickers[0]?.id).toBe("sticker-shared");
  });
});

describe("useStickerSearch", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("keeps the concrete API error message when search fails", async () => {
    server.use(
      http.get("/api/v1/stickers/search", () =>
        HttpResponse.json(
          { detail: "search index offline" },
          { status: 503 },
        ),
      ),
    );
    const { result } = renderHook(() => useStickerSearch("search failed"));

    await act(async () => {
      await result.current.search("wave");
    });

    expect(result.current.searching).toBe(false);
    expect(result.current.results).toEqual([]);
    expect(result.current.error).toBe("search index offline");
  });

  it("keeps results for the same query when a retry fails", async () => {
    let shouldFail = false;
    server.use(
      http.get("/api/v1/stickers/search", () => {
        if (shouldFail) {
          return HttpResponse.json(
            { detail: "search index offline" },
            { status: 503 },
          );
        }
        return HttpResponse.json([
          {
            id: "sticker-1",
            pack_id: "pack-1",
            media_asset_id: "asset-1",
            tags: "happy, wave",
            created_at: "2026-01-01T00:00:00Z",
          },
        ]);
      }),
    );
    const { result } = renderHook(() => useStickerSearch("search failed"));

    await act(async () => {
      await result.current.search("wave");
    });
    expect(result.current.results[0]?.tags).toBe("happy, wave");

    shouldFail = true;
    await act(async () => {
      await result.current.search("wave");
    });

    expect(result.current.results[0]?.tags).toBe("happy, wave");
    expect(result.current.error).toBe("search index offline");
  });

  it("clears stale results when a different query fails", async () => {
    server.use(
      http.get("/api/v1/stickers/search", ({ request }) => {
        const query = new URL(request.url).searchParams.get("q");
        if (query === "wave") {
          return HttpResponse.json([
            {
              id: "sticker-1",
              pack_id: "pack-1",
              media_asset_id: "asset-1",
              tags: "happy, wave",
              created_at: "2026-01-01T00:00:00Z",
            },
          ]);
        }
        return HttpResponse.json(
          { detail: "search index offline" },
          { status: 503 },
        );
      }),
    );
    const { result } = renderHook(() => useStickerSearch("search failed"));

    await act(async () => {
      await result.current.search("wave");
    });
    expect(result.current.results[0]?.tags).toBe("happy, wave");

    await act(async () => {
      await result.current.search("shrug");
    });

    expect(result.current.results).toEqual([]);
    expect(result.current.error).toBe("search index offline");
  });

  it("ignores delayed results from a previous search query", async () => {
    const waveResponse = createDeferred<Sticker[]>();
    const shrugResponse = createDeferred<Sticker[]>();
    const requestedQueries: Array<string | null> = [];

    server.use(
      http.get("/api/v1/stickers/search", ({ request }) => {
        const query = new URL(request.url).searchParams.get("q");
        requestedQueries.push(query);
        const response = query === "wave" ? waveResponse : shrugResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result } = renderHook(() => useStickerSearch("search failed"));

    let wavePromise: Promise<void> = Promise.resolve();
    act(() => {
      wavePromise = result.current.search("wave");
    });

    await waitFor(() => {
      expect(requestedQueries).toContain("wave");
    });

    let shrugPromise: Promise<void> = Promise.resolve();
    act(() => {
      shrugPromise = result.current.search("shrug");
    });

    await waitFor(() => {
      expect(requestedQueries).toContain("shrug");
    });

    shrugResponse.resolve([
      {
        id: "sticker-shrug",
        pack_id: "pack-1",
        media_asset_id: "asset-shrug",
        tags: "shrug",
        created_at: "2026-01-01T00:00:00Z",
      },
    ]);

    await act(async () => {
      await shrugPromise;
    });

    expect(result.current.results[0]?.id).toBe("sticker-shrug");

    waveResponse.resolve([
      {
        id: "sticker-wave",
        pack_id: "pack-1",
        media_asset_id: "asset-wave",
        tags: "wave",
        created_at: "2026-01-01T00:00:00Z",
      },
    ]);

    await act(async () => {
      await wavePromise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.results[0]?.id).toBe("sticker-shrug");
  });
});
