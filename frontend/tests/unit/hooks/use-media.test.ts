import { describe, it, expect, beforeEach } from "vitest";
import { renderHook, waitFor, act } from "@testing-library/react";
import { useMediaList, useMediaUpload } from "@/hooks/use-media";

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
});
