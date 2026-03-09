import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { useBackups } from "@/hooks/use-backup";

describe("useBackups", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("fetches backups list on mount", async () => {
    const { result } = renderHook(() => useBackups());

    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    // MSW handler returns { backups: [] }
    expect(result.current.backups).toEqual([]);
  });

  it("starts with loading true", () => {
    const { result } = renderHook(() => useBackups());

    expect(result.current.loading).toBe(true);
    expect(result.current.backups).toEqual([]);
  });

  it("refresh reloads backups", async () => {
    const { result } = renderHook(() => useBackups());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    await act(async () => {
      await result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.backups).toEqual([]);
  });

  it("exposes restore, startExport, getJobStatus, importData callbacks", async () => {
    const { result } = renderHook(() => useBackups());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(typeof result.current.restore).toBe("function");
    expect(typeof result.current.startExport).toBe("function");
    expect(typeof result.current.getJobStatus).toBe("function");
    expect(typeof result.current.importData).toBe("function");
  });
});
