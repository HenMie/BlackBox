import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryHUD } from "@/components/memory-hud";
import type { MemoryRecord } from "@/hooks/use-memory";

// Track what tables are being requested
let mockTableData: Record<string, { records: MemoryRecord[]; loading: boolean }> = {};

vi.mock("@/hooks/use-memory", () => ({
  useMemoryTable: (tableName: string, _characterId: string) => {
    return mockTableData[tableName] || { records: [], loading: false };
  },
}));

describe("MemoryHUD", () => {
  it("returns null when characterId is null", () => {
    const { container } = render(<MemoryHUD characterId={null} />);
    expect(container.innerHTML).toBe("");
  });

  it("renders memory badges for world anchor and mental state", () => {
    mockTableData = {
      world_anchor: {
        records: [
          {
            id: "rec-1",
            user_id: "user-1",
            character_id: "char-1",
            content: { location: "Tokyo", time: "evening", weather: "rainy" },
            version: 1,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: null,
          },
        ],
        loading: false,
      },
      mental_state: {
        records: [
          {
            id: "rec-2",
            user_id: "user-1",
            character_id: "char-1",
            content: { mood: "happy", energy: "high" },
            version: 1,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: null,
          },
        ],
        loading: false,
      },
    };

    render(<MemoryHUD characterId="char-1" />);

    // t("world") => "world", t("mental") => "mental"
    // World anchor should show preview of keys: "location, time, weather"
    expect(screen.getByText(/world.*location, time, weather/)).toBeInTheDocument();
    // Mental state should show "mood, energy"
    expect(screen.getByText(/mental.*mood, energy/)).toBeInTheDocument();
  });

  it("shows preview of memory content (truncated at 3 keys)", () => {
    mockTableData = {
      world_anchor: {
        records: [
          {
            id: "rec-1",
            user_id: "user-1",
            character_id: "char-1",
            content: { a: 1, b: 2, c: 3, d: 4, e: 5 },
            version: 1,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: null,
          },
        ],
        loading: false,
      },
      mental_state: {
        records: [],
        loading: false,
      },
    };

    render(<MemoryHUD characterId="char-1" />);

    // Should show first 3 keys + "..." (since there are >3 keys)
    expect(screen.getByText(/world.*a, b, c\.\.\./)).toBeInTheDocument();
    // Mental state has no records, should show "empty"
    expect(screen.getByText(/mental.*empty/)).toBeInTheDocument();
  });

  it("shows loading indicator when loading", () => {
    mockTableData = {
      world_anchor: { records: [], loading: true },
      mental_state: { records: [], loading: true },
    };

    render(<MemoryHUD characterId="char-1" />);

    // When loading, each badge shows "...", so "world: ..." and "mental: ..."
    const badges = screen.getAllByText(/\.\.\./);
    expect(badges.length).toBeGreaterThanOrEqual(2);
  });
});
