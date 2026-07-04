import { describe, it, expect, beforeEach } from "vitest";
import { renderHook, waitFor, act } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import {
  useMediaList,
  useMediaUpload,
  type MediaAsset,
  type MediaUploadResult,
} from "@/hooks/use-media";
import { server } from "../../mocks/server";

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

function buildMediaAsset(id: string, filename: string): MediaAsset {
  return {
    id,
    filename,
    mime_type: "image/jpeg",
    file_size: 1024,
    checksum: `${id}-checksum`,
    width: 640,
    height: 480,
    created_at: "2026-07-04T00:00:00Z",
  };
}

describe("useMediaList", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("fetches media assets on refresh", async () => {
    const { result } = renderHook(() => useMediaList());

    // Call refresh to trigger fetch (hook does not auto-fetch on mount)
    await act(async () => {
      await result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.assets).toHaveLength(1);
    expect(result.current.assets[0].filename).toBe("photo.jpg");
    expect(result.current.assets[0].mime_type).toBe("image/jpeg");
    expect(result.current.error).toBeNull();
  });

  it("starts with empty assets", () => {
    const { result } = renderHook(() => useMediaList());

    expect(result.current.assets).toEqual([]);
    expect(result.current.loading).toBe(false);
  });

  it("sets loading state during fetch", async () => {
    const { result } = renderHook(() => useMediaList());

    const refreshPromise = act(async () => {
      await result.current.refresh();
    });

    await refreshPromise;

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.assets).toHaveLength(1);
  });

  it("keeps the concrete API error when media list loading fails", async () => {
    server.use(
      http.get("/api/v1/media", () =>
        HttpResponse.json(
          { detail: "media catalog offline" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() => useMediaList());

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.assets).toEqual([]);
    expect(result.current.error).toBe("media catalog offline");
  });

  it("keeps existing media assets visible when refresh fails", async () => {
    const { result } = renderHook(() => useMediaList());

    await act(async () => {
      await result.current.refresh();
    });

    server.use(
      http.get("/api/v1/media", () =>
        HttpResponse.json(
          { detail: "media refresh unavailable" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.assets[0]?.filename).toBe("photo.jpg");
    expect(result.current.error).toBe("media refresh unavailable");
  });

  it("does not restore a deleted asset when an older refresh completes", async () => {
    const refreshRelease = createDeferred<void>();
    let refreshRequests = 0;

    server.use(
      http.get("/api/v1/media", () => {
        refreshRequests += 1;
        return refreshRelease.promise.then(() =>
          HttpResponse.json([buildMediaAsset("asset-deleted", "deleted.jpg")]),
        );
      }),
      http.delete("/api/v1/media/:id", () => new HttpResponse(null, { status: 204 })),
    );

    const { result } = renderHook(() => useMediaList());

    let refreshPromise: Promise<void> = Promise.resolve();
    act(() => {
      refreshPromise = result.current.refresh();
    });

    await waitFor(() => {
      expect(refreshRequests).toBe(1);
    });

    await act(async () => {
      await result.current.deleteAsset("asset-deleted");
    });

    refreshRelease.resolve();

    await act(async () => {
      await refreshPromise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.assets).toEqual([]);
    expect(result.current.loading).toBe(false);
  });
});

describe("useMediaUpload", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("uploads a file and returns the media asset", async () => {
    const { result } = renderHook(() => useMediaUpload());

    const file = new File(["test content"], "test.jpg", {
      type: "image/jpeg",
    });

    let asset: unknown;
    await act(async () => {
      asset = await result.current.upload(file);
    });

    expect(asset).not.toBeNull();
    expect((asset as { filename: string }).filename).toBe("photo.jpg");
    expect(result.current.uploading).toBe(false);
    expect(result.current.progress).toBe(100);
    expect(result.current.error).toBeNull();
  });

  it("starts with uploading false and no error", () => {
    const { result } = renderHook(() => useMediaUpload());

    expect(result.current.uploading).toBe(false);
    expect(result.current.progress).toBe(0);
    expect(result.current.error).toBeNull();
  });

  it("keeps the concrete API error when upload fails", async () => {
    server.use(
      http.post("/api/v1/media/upload", () =>
        HttpResponse.json(
          { detail: "media upload rejected" },
          { status: 413 },
        ),
      ),
    );
    const { result } = renderHook(() => useMediaUpload());
    const file = new File(["test content"], "test.jpg", {
      type: "image/jpeg",
    });

    let asset: unknown;
    await act(async () => {
      asset = await result.current.upload(file);
    });

    expect(asset).toBeNull();
    expect(result.current.uploading).toBe(false);
    expect(result.current.error).toBe("media upload rejected");
  });

  it("returns an explicit failure result with the concrete upload error", async () => {
    server.use(
      http.post("/api/v1/media/upload", () =>
        HttpResponse.json(
          { detail: "avatar file too large" },
          { status: 413 },
        ),
      ),
    );
    const { result } = renderHook(() => useMediaUpload());
    const file = new File(["test content"], "test.jpg", {
      type: "image/jpeg",
    });

    let uploadResult: unknown;
    await act(async () => {
      uploadResult = await result.current.uploadWithResult(file);
    });

    expect(uploadResult).toEqual({
      ok: false,
      error: "avatar file too large",
    });
    expect(result.current.error).toBe("avatar file too large");
  });

  it("does not let an older upload failure overwrite a newer upload success", async () => {
    const firstRelease = createDeferred<void>();
    const secondRelease = createDeferred<void>();
    let uploadRequests = 0;

    server.use(
      http.post("/api/v1/media/upload", () => {
        uploadRequests += 1;
        if (uploadRequests === 1) {
          return firstRelease.promise.then(() =>
            HttpResponse.json(
              { detail: "first upload rejected" },
              { status: 413 },
            ),
          );
        }
        return secondRelease.promise.then(() =>
          HttpResponse.json(buildMediaAsset("asset-second", "second.jpg")),
        );
      }),
    );

    const { result } = renderHook(() => useMediaUpload());
    const firstFile = new File(["first"], "first.jpg", { type: "image/jpeg" });
    const secondFile = new File(["second"], "second.jpg", { type: "image/jpeg" });

    let firstUpload: Promise<MediaUploadResult> = Promise.resolve({
      ok: false,
      error: "not started",
    });
    act(() => {
      firstUpload = result.current.uploadWithResult(firstFile);
    });

    await waitFor(() => {
      expect(uploadRequests).toBe(1);
    });

    let secondUpload: Promise<MediaUploadResult> = Promise.resolve({
      ok: false,
      error: "not started",
    });
    act(() => {
      secondUpload = result.current.uploadWithResult(secondFile);
    });

    await waitFor(() => {
      expect(uploadRequests).toBe(2);
    });

    secondRelease.resolve();

    let secondResult: MediaUploadResult | null = null;
    await act(async () => {
      secondResult = await secondUpload;
    });

    expect(secondResult).toMatchObject({
      ok: true,
      asset: { id: "asset-second" },
    });
    expect(result.current.uploading).toBe(false);
    expect(result.current.progress).toBe(100);
    expect(result.current.error).toBeNull();

    firstRelease.resolve();

    let firstResult: MediaUploadResult | null = null;
    await act(async () => {
      firstResult = await firstUpload;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(firstResult).toEqual({
      ok: false,
      error: "first upload rejected",
    });
    expect(result.current.uploading).toBe(false);
    expect(result.current.progress).toBe(100);
    expect(result.current.error).toBeNull();
  });
});
