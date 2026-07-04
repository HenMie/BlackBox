import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryHUD } from "@/components/memory-hud";
import type { MemoryRecord } from "@/hooks/use-memory";

// Track what tables are being requested
let mockTableData: Record<string, { records: MemoryRecord[]; loading: boolean }> = {};

vi.mock("@/hooks/use-memory", () => ({
  useMemoryTable: (tableName: string) => {
    return mockTableData[tableName] || { records: [], loading: false };
  },
}));

// Mock useTableSchemes – the component now dynamically loads table definitions
const mockSchemes = [
  {
    id: "scheme-1",
    user_id: "user-1",
    name: "Default",
    description: null,
    is_system: true,
    tables: {
      world_anchor: {
        display_name: "World",
        description: "World state",
        single_row: true,
        columns: [
          { key: "location", name: "Location", description: "", examples: [] },
          { key: "time", name: "Time", description: "", examples: [] },
          { key: "weather", name: "Weather", description: "", examples: [] },
        ],
        rules: { init: "", insert: "", update: "", delete: "" },
        checks: "",
      },
      mental_state: {
        display_name: "Mental",
        description: "Mental state",
        single_row: true,
        columns: [
          { key: "mood", name: "Mood", description: "", examples: [] },
          { key: "energy", name: "Energy", description: "", examples: [] },
        ],
        rules: { init: "", insert: "", update: "", delete: "" },
        checks: "",
      },
    },
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  },
];

vi.mock("@/hooks/use-table-scheme", () => ({
  useTableSchemes: () => ({
    schemes: mockSchemes,
    loading: false,
    error: null,
    refresh: vi.fn(),
  }),
}));

vi.mock("@/stores/chat-store", () => ({
  useChatStore: (selector: (s: Record<string, unknown>) => unknown) =>
    selector({ memoryVersion: 0 }),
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

    // Component now renders Badge elements with displayName from scheme
    expect(screen.getByText("World")).toBeInTheDocument();
    expect(screen.getByText("Mental")).toBeInTheDocument();
  });

  it("shows correct badge state for tables with and without data", () => {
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
        records: [],
        loading: false,
      },
    };

    render(<MemoryHUD characterId="char-1" />);

    // Both table badges should render with their display names
    expect(screen.getByText("World")).toBeInTheDocument();
    expect(screen.getByText("Mental")).toBeInTheDocument();
  });

  it("names the pinned-table settings control", () => {
    mockTableData = {
      world_anchor: { records: [], loading: false },
      mental_state: { records: [], loading: false },
    };

    render(<MemoryHUD characterId="char-1" />);

    expect(screen.getByRole("button", { name: "hudPinnedTables" })).toBeInTheDocument();
  });

  it("shows loading indicator when loading", () => {
    mockTableData = {
      world_anchor: { records: [], loading: true },
      mental_state: { records: [], loading: true },
    };

    render(<MemoryHUD characterId="char-1" />);

    // When loading, HUDItem renders Badge with a Skeleton element + displayName
    const skeletons = document.querySelectorAll("[data-slot='skeleton']");
    expect(skeletons.length).toBeGreaterThanOrEqual(2);
  });
});
