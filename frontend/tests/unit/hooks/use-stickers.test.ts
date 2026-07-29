import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import {
  invalidateStickerCache,
  useStickerPackDetail,
  useStickerPacks,
  useStickerSearch,
  type Sticker,
  type StickerPackWithStickers,
} from "@/hooks/use-stickers";
import { runSessionResets } from "@/lib/session-reset";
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
    invalidateStickerCache();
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

  it("keeps a successful same-session create when a refresh overlaps", async () => {
    const createResponse = createDeferred<void>();
    let createRequests = 0;
    server.use(
      http.get("/api/v1/stickers/packs", () => HttpResponse.json([])),
      http.post("/api/v1/stickers/packs", async () => {
        createRequests += 1;
        await createResponse.promise;
        return HttpResponse.json(buildStickerPack("created-pack"));
      }),
    );
    const view = renderHook(() => useStickerPacks());
    await waitFor(() => expect(view.result.current.loading).toBe(false));

    let createPromise!: Promise<ReturnType<typeof buildStickerPack>>;
    act(() => {
      createPromise = view.result.current.createPack("Created pack");
    });
    await waitFor(() => expect(createRequests).toBe(1));

    await act(async () => {
      await view.result.current.refresh();
    });
    expect(view.result.current.packs).toEqual([]);

    await act(async () => {
      createResponse.resolve();
      await createPromise;
    });
    expect(view.result.current.packs[0]?.id).toBe("created-pack");
  });

  it("does not let an older refresh erase a completed create", async () => {
    const view = renderHook(() => useStickerPacks());
    await waitFor(() => expect(view.result.current.loading).toBe(false));

    const refreshResponse = createDeferred<void>();
    let refreshRequests = 0;
    server.use(
      http.get("/api/v1/stickers/packs", async () => {
        refreshRequests += 1;
        await refreshResponse.promise;
        return HttpResponse.json([]);
      }),
      http.post("/api/v1/stickers/packs", () =>
        HttpResponse.json(buildStickerPack("created-pack")),
      ),
    );

    let refreshPromise!: Promise<void>;
    act(() => {
      refreshPromise = view.result.current.refresh();
    });
    await waitFor(() => expect(refreshRequests).toBe(1));

    await act(async () => {
      await view.result.current.createPack("Created pack");
    });
    expect(view.result.current.packs[0]?.id).toBe("created-pack");
    expect(view.result.current.loading).toBe(false);

    await act(async () => {
      refreshResponse.resolve();
      await refreshPromise;
    });
    expect(view.result.current.packs[0]?.id).toBe("created-pack");
    expect(view.result.current.loading).toBe(false);
  });

  it("reloads the authoritative pack list when create finishes before initial load", async () => {
    const initialResponse = createDeferred<void>();
    let listRequests = 0;
    server.use(
      http.get("/api/v1/stickers/packs", async () => {
        listRequests += 1;
        if (listRequests === 1) {
          await initialResponse.promise;
          return HttpResponse.json([buildStickerPack("existing-pack")]);
        }
        return HttpResponse.json([
          buildStickerPack("existing-pack"),
          buildStickerPack("created-pack"),
        ]);
      }),
      http.post("/api/v1/stickers/packs", () =>
        HttpResponse.json(buildStickerPack("created-pack")),
      ),
    );
    const view = renderHook(() => useStickerPacks());
    await waitFor(() => expect(listRequests).toBe(1));

    await act(async () => {
      await view.result.current.createPack("Created pack");
    });
    expect(view.result.current.packs.map((pack) => pack.id)).toEqual([
      "existing-pack",
      "created-pack",
    ]);
    expect(view.result.current.loading).toBe(false);

    await act(async () => {
      initialResponse.resolve();
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(view.result.current.packs.map((pack) => pack.id)).toEqual([
      "existing-pack",
      "created-pack",
    ]);
  });
});

describe("useStickerPackDetail", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
    invalidateStickerCache();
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

  it("does not add an old-session sticker after the same pack id reloads", async () => {
    const addResponse = createDeferred<void>();
    let account = "account-a";
    let addRequests = 0;
    server.use(
      http.get("/api/v1/stickers/packs/:packId", ({ params }) =>
        HttpResponse.json({
          ...buildStickerPack(String(params.packId), [{
            id: `${account}-existing`,
            pack_id: String(params.packId),
            media_asset_id: `${account}-asset`,
            tags: account,
            created_at: "2026-01-01T00:00:00Z",
          }]),
          name: account,
        }),
      ),
      http.post("/api/v1/stickers/packs/:packId/stickers", async ({ params }) => {
        addRequests += 1;
        await addResponse.promise;
        return HttpResponse.json({
          id: "account-a-late-sticker",
          pack_id: String(params.packId),
          media_asset_id: "account-a-late-asset",
          tags: "account-a-late",
          created_at: "2026-01-01T00:00:00Z",
        });
      }),
    );

    const view = renderHook(
      ({ packId }) => useStickerPackDetail(packId),
      { initialProps: { packId: "shared-pack" as string | null } },
    );
    await waitFor(() => expect(view.result.current.pack?.name).toBe("account-a"));

    let addPromise!: Promise<Sticker>;
    act(() => {
      addPromise = view.result.current.addStickerToPack(
        "shared-pack",
        "account-a-late-asset",
        "account-a-late",
      );
    });
    await waitFor(() => expect(addRequests).toBe(1));

    account = "account-b";
    act(() => runSessionResets());
    expect(view.result.current.pack).toBeNull();
    await act(async () => {
      view.rerender({ packId: null });
      await Promise.resolve();
    });
    view.rerender({ packId: "shared-pack" });
    await waitFor(() => expect(view.result.current.pack?.name).toBe("account-b"));

    await act(async () => {
      addResponse.resolve();
      await addPromise;
    });
    expect(view.result.current.pack?.name).toBe("account-b");
    expect(view.result.current.pack?.stickers.map((sticker) => sticker.id)).toEqual([
      "account-b-existing",
    ]);
  });

  it("reloads authoritative detail when add finishes before initial load", async () => {
    const initialResponse = createDeferred<void>();
    const existingSticker: Sticker = {
      id: "existing-sticker",
      pack_id: "pack-current",
      media_asset_id: "existing-asset",
      tags: "existing",
      created_at: "2026-01-01T00:00:00Z",
    };
    const createdSticker: Sticker = {
      id: "created-sticker",
      pack_id: "pack-current",
      media_asset_id: "created-asset",
      tags: "created",
      created_at: "2026-01-01T00:00:00Z",
    };
    let detailRequests = 0;
    server.use(
      http.get("/api/v1/stickers/packs/:packId", async () => {
        detailRequests += 1;
        if (detailRequests === 1) {
          await initialResponse.promise;
          return HttpResponse.json(buildStickerPack("pack-current", [existingSticker]));
        }
        return HttpResponse.json(
          buildStickerPack("pack-current", [existingSticker, createdSticker]),
        );
      }),
      http.post("/api/v1/stickers/packs/:packId/stickers", () =>
        HttpResponse.json(createdSticker),
      ),
    );
    const view = renderHook(() => useStickerPackDetail("pack-current"));
    await waitFor(() => expect(detailRequests).toBe(1));

    await act(async () => {
      await view.result.current.addStickerToPack(
        "pack-current",
        "created-asset",
        "created",
      );
    });
    expect(view.result.current.pack?.stickers.map((sticker) => sticker.id)).toEqual([
      "existing-sticker",
      "created-sticker",
    ]);
    expect(view.result.current.loading).toBe(false);

    await act(async () => {
      initialResponse.resolve();
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(view.result.current.pack?.stickers.map((sticker) => sticker.id)).toEqual([
      "existing-sticker",
      "created-sticker",
    ]);
  });
});

describe("useStickerSearch", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
    invalidateStickerCache();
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

  it("reloads packs but waits for new detail and search context after session reset", async () => {
    let account = "account-a";
    let packListRequests = 0;
    let detailRequests = 0;
    let searchRequests = 0;
    server.use(
      http.get("/api/v1/stickers/packs", () => {
        packListRequests += 1;
        return HttpResponse.json([buildStickerPack(`${account}-pack`)]);
      }),
      http.get("/api/v1/stickers/packs/:packId", ({ params }) => {
        detailRequests += 1;
        return HttpResponse.json(buildStickerPack(String(params.packId)));
      }),
      http.get("/api/v1/stickers/search", () => {
        searchRequests += 1;
        return HttpResponse.json([{
          id: `${account}-sticker`,
          pack_id: `${account}-pack`,
          media_asset_id: `${account}-asset`,
          tags: account,
          created_at: "2026-01-01T00:00:00Z",
        }]);
      }),
    );

    const views = renderHook(
      ({ packId }) => ({
        packs: useStickerPacks(),
        detail: useStickerPackDetail(packId),
        search: useStickerSearch(),
      }),
      { initialProps: { packId: "account-a-pack" } },
    );
    await act(async () => {
      await views.result.current.search.search("wave");
    });
    await waitFor(() => {
      expect(views.result.current.packs.packs[0]?.id).toBe("account-a-pack");
      expect(views.result.current.detail.pack?.id).toBe("account-a-pack");
      expect(views.result.current.search.results[0]?.id).toBe("account-a-sticker");
    });

    account = "account-b";
    act(() => runSessionResets());
    expect(views.result.current.packs.packs).toEqual([]);
    expect(views.result.current.detail.pack).toBeNull();
    expect(views.result.current.search.results).toEqual([]);
    expect(views.result.current.detail.loading).toBe(false);
    expect(views.result.current.search.searching).toBe(false);
    expect(detailRequests).toBe(1);
    expect(searchRequests).toBe(1);

    await waitFor(() => {
      expect(views.result.current.packs.packs[0]?.id).toBe("account-b-pack");
    });
    expect(packListRequests).toBe(2);

    views.rerender({ packId: "account-b-pack" });
    await act(async () => {
      await views.result.current.search.search("wave");
    });
    await waitFor(() => {
      expect(views.result.current.detail.pack?.id).toBe("account-b-pack");
      expect(views.result.current.search.results[0]?.id).toBe("account-b-sticker");
    });

    const requestsBeforeLogout = {
      packListRequests,
      detailRequests,
      searchRequests,
    };
    localStorage.removeItem("blackbox_access_token");
    act(() => runSessionResets());
    expect(views.result.current.packs.packs).toEqual([]);
    expect(views.result.current.packs.loading).toBe(false);
    expect(views.result.current.detail.pack).toBeNull();
    expect(views.result.current.search.results).toEqual([]);
    await act(async () => {
      await Promise.resolve();
    });
    expect({ packListRequests, detailRequests, searchRequests }).toEqual(
      requestsBeforeLogout,
    );
  });
});
