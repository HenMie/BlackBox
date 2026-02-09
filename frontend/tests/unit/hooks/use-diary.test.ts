import { describe, it, expect, beforeEach } from "vitest";
import { renderHook, waitFor, act } from "@testing-library/react";
import { useDiaryEntry, useDiaryDates } from "@/hooks/use-diary";

describe("useDiaryEntry", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("fetches a diary entry by date", async () => {
    const { result } = renderHook(() =>
      useDiaryEntry("00000000-0000-0000-0000-000000000002")
    );

    await act(async () => {
      await result.current.fetchEntry("2026-01-15");
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.entry).not.toBeNull();
    expect(result.current.entry!.content).toBe("Today was a good day.");
    expect(result.current.entry!.entry_date).toBe("2026-01-15");
    expect(result.current.error).toBeNull();
  });

  it("sets entry to null for non-existent date (404)", async () => {
    const { result } = renderHook(() =>
      useDiaryEntry("00000000-0000-0000-0000-000000000002")
    );

    await act(async () => {
      await result.current.fetchEntry("2026-12-31");
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.entry).toBeNull();
    // 404 is not treated as an error for diary entries
    expect(result.current.error).toBeNull();
  });

  it("does not fetch when characterId is null", async () => {
    const { result } = renderHook(() => useDiaryEntry(null));

    await act(async () => {
      await result.current.fetchEntry("2026-01-15");
    });

    expect(result.current.entry).toBeNull();
    expect(result.current.loading).toBe(false);
  });

  it("starts with no entry and no error", () => {
    const { result } = renderHook(() =>
      useDiaryEntry("00000000-0000-0000-0000-000000000002")
    );

    expect(result.current.entry).toBeNull();
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
  });
});

describe("useDiaryDates", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("fetches diary dates for a given month", async () => {
    const { result } = renderHook(() =>
      useDiaryDates("00000000-0000-0000-0000-000000000002")
    );

    await act(async () => {
      await result.current.fetchDates(2026, 1);
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.dates).toEqual(["2026-01-15", "2026-01-20"]);
  });

  it("does not fetch when characterId is null", async () => {
    const { result } = renderHook(() => useDiaryDates(null));

    await act(async () => {
      await result.current.fetchDates(2026, 1);
    });

    expect(result.current.dates).toEqual([]);
    expect(result.current.loading).toBe(false);
  });

  it("starts with empty dates", () => {
    const { result } = renderHook(() =>
      useDiaryDates("00000000-0000-0000-0000-000000000002")
    );

    expect(result.current.dates).toEqual([]);
    expect(result.current.loading).toBe(false);
  });
});
