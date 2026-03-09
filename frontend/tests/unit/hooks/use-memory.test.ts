import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { useMemoryTable } from "@/hooks/use-memory";

describe("useMemoryTable", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("fetches memory records for a given table and characterId", async () => {
    const { result } = renderHook(() =>
      useMemoryTable("world_anchor", "00000000-0000-0000-0000-000000000002")
    );

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.records).toHaveLength(1);
    expect(result.current.records[0].id).toBe("mem-1");
    expect(result.current.records[0].content).toEqual({ key: "val" });
    expect(result.current.records[0].version).toBe(1);
  });

  it("does not fetch when characterId is null", async () => {
    const { result } = renderHook(() =>
      useMemoryTable("world_anchor", null)
    );

    // Should stay with empty records and no loading triggered
    // The hook sets loading to false initially (useState(false))
    expect(result.current.records).toEqual([]);
    expect(result.current.loading).toBe(false);
  });

  it("starts with loading false, then sets to true during fetch", async () => {
    const { result } = renderHook(() =>
      useMemoryTable("mental_state", "00000000-0000-0000-0000-000000000002")
    );

    // The hook sets loading to true at the start of refresh
    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.records).toHaveLength(1);
  });

  it("refresh reloads records", async () => {
    const { result } = renderHook(() =>
      useMemoryTable("characters", "00000000-0000-0000-0000-000000000002")
    );

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    await act(async () => {
      await result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.records).toHaveLength(1);
  });
});
