import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { useMemoryHealth } from "@/hooks/use-memory-health";

vi.mock("@/lib/api", () => ({
  api: vi.fn(),
}));

import { api } from "@/lib/api";

const mockedApi = api as ReturnType<typeof vi.fn>;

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
    expect(result.current.error).toBe("Failed to fetch memory health");
  });
});
