import { beforeEach, describe, it, expect, vi } from "vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryHUD } from "@/components/memory-hud";
import { SessionResetBoundary } from "@/components/session-reset-boundary";
import { setTokens } from "@/lib/auth";
import type { MemoryRecord } from "@/hooks/use-memory";

// Track what tables are being requested
let mockTableData: Record<string, {
  records: MemoryRecord[];
  loading: boolean;
  error?: string | null;
  hasLoaded?: boolean;
}> = {};
let mockSchemeLoading = false;
let mockSchemeError: string | null = null;
const mockRefreshSchemes = vi.fn();
const mockRefreshTable = vi.fn();

vi.mock("@/hooks/use-memory", () => ({
  useMemoryTable: (tableName: string) => {
    return {
      records: [],
      loading: false,
      error: null,
      hasLoaded: true,
      refresh: mockRefreshTable,
      ...mockTableData[tableName],
    };
  },
}));

// Mock useTableSchemes – the component now dynamically loads table definitions
const defaultMockSchemes = [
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
let mockSchemes = defaultMockSchemes;

function accessTokenFor(subject: string) {
  return `header.${btoa(JSON.stringify({ sub: subject }))}.signature`;
}

vi.mock("@/hooks/use-table-scheme", () => ({
  useTableSchemes: () => ({
    schemes: mockSchemes,
    loading: mockSchemeLoading,
    error: mockSchemeError,
    refresh: mockRefreshSchemes,
  }),
}));

vi.mock("@/stores/chat-store", () => ({
  useChatStore: (selector: (s: Record<string, unknown>) => unknown) =>
    selector({ memoryVersion: 0 }),
}));

describe("MemoryHUD", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", accessTokenFor("account-a"));
    mockTableData = {};
    mockSchemes = defaultMockSchemes;
    mockSchemeLoading = false;
    mockSchemeError = null;
    mockRefreshSchemes.mockClear();
    mockRefreshTable.mockClear();
  });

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

  it("opens pinned memory details from the keyboard", async () => {
    const user = userEvent.setup();
    mockTableData = {
      world_anchor: {
        records: [
          {
            id: "rec-1",
            user_id: "user-1",
            character_id: "char-1",
            content: { location: "Tokyo" },
            version: 1,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: null,
          },
        ],
        loading: false,
      },
      mental_state: { records: [], loading: false },
    };

    render(<MemoryHUD characterId="char-1" />);

    const trigger = screen.getByRole("button", { name: "World" });
    trigger.focus();
    await user.keyboard("{Enter}");

    expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Location")).toBeInTheDocument();
    expect(screen.getByText("Tokyo")).toBeInTheDocument();
  });

  it("keeps stale table data visible and exposes a retry when refresh fails", async () => {
    const user = userEvent.setup();
    mockTableData = {
      world_anchor: {
        records: [
          {
            id: "rec-1",
            user_id: "user-1",
            character_id: "char-1",
            content: { location: "Tokyo" },
            version: 1,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: null,
          },
        ],
        loading: false,
        error: "memory index unavailable",
      },
      mental_state: { records: [], loading: false },
    };

    render(<MemoryHUD characterId="char-1" />);

    const trigger = screen.getByRole("button", { name: "World" });
    expect(trigger).toHaveAttribute("title", "World: hudTableLoadFailed");
    await user.click(trigger);

    expect(screen.getByText("Tokyo")).toBeInTheDocument();
    expect(screen.getByRole("alert", { name: "hudTableLoadFailed" })).toHaveAccessibleDescription(
      "memory index unavailable",
    );

    await user.click(screen.getByRole("button", {
      name: "hudRetryTable: memory index unavailable",
    }));
    expect(mockRefreshTable).toHaveBeenCalledWith({ force: true });
  });

  it("names the pinned-table settings control", () => {
    mockTableData = {
      world_anchor: { records: [], loading: false },
      mental_state: { records: [], loading: false },
    };

    render(<MemoryHUD characterId="char-1" />);

    expect(screen.getByRole("button", { name: "hudPinnedTables" })).toBeInTheDocument();
  });

  it("shows loading indicators until the initial table reads are verified", () => {
    mockTableData = {
      world_anchor: { records: [], loading: false, hasLoaded: false },
      mental_state: { records: [], loading: false, hasLoaded: false },
    };

    render(<MemoryHUD characterId="char-1" />);

    // When loading, HUDItem renders Badge with a Skeleton element + displayName
    const skeletons = document.querySelectorAll("[data-slot='skeleton']");
    expect(skeletons.length).toBeGreaterThanOrEqual(2);
  });

  it("keeps a visible loading state while table schemes load", () => {
    mockSchemes = [];
    mockSchemeLoading = true;

    render(<MemoryHUD characterId="char-1" compact />);

    expect(screen.getByRole("status", { name: "hudLoading" })).toHaveTextContent(
      "hudLoading",
    );
    expect(mockRefreshSchemes).not.toHaveBeenCalled();
  });

  it("keeps a visible retry state when table schemes fail to load", () => {
    mockSchemeError = "backend unavailable";
    mockSchemes = [];

    render(<MemoryHUD characterId="char-1" compact />);

    const retryButton = screen.getByRole("button", {
      name: "hudRetryLoadSchemes: backend unavailable",
    });
    expect(screen.getByRole("alert", { name: "hudLoadFailed" })).toHaveAccessibleDescription(
      "backend unavailable",
    );
    expect(retryButton).toHaveTextContent("hudLoadFailed");

    fireEvent.click(retryButton);

    expect(mockRefreshSchemes).toHaveBeenCalledWith({ force: true });
  });

  it("keeps pinned-table changes visible as unsaved when local storage fails", () => {
    const setItemSpy = vi.spyOn(localStorage, "setItem").mockImplementation(() => {
      throw new Error("storage locked");
    });

    try {
      render(<MemoryHUD characterId="char-1" />);

      fireEvent.click(screen.getByRole("button", { name: "hudPinnedTables" }));
      const worldSwitch = screen.getByRole("switch", { name: "World" });

      expect(worldSwitch).toBeChecked();

      fireEvent.click(worldSwitch);

      expect(worldSwitch).toBeChecked();
      expect(screen.getByRole("alert", { name: "hudPinnedSaveFailed" })).toHaveAccessibleDescription(
        "storage locked",
      );
    } finally {
      setItemSpy.mockRestore();
    }
  });

  it("keeps pinned tables isolated by authenticated account", () => {
    mockSchemes = [
      {
        ...defaultMockSchemes[0],
        tables: {
          ...defaultMockSchemes[0].tables,
          profile_note: {
            display_name: "Profile",
            description: "Profile note",
            single_row: true,
            columns: [],
            rules: { init: "", insert: "", update: "", delete: "" },
            checks: "",
          },
        },
      },
    ];

    render(
      <SessionResetBoundary>
        <MemoryHUD characterId="char-1" />
      </SessionResetBoundary>,
    );

    fireEvent.click(screen.getByRole("button", { name: "hudPinnedTables" }));
    fireEvent.click(screen.getByRole("switch", { name: "Profile" }));
    expect(screen.getAllByText("Profile").length).toBeGreaterThanOrEqual(1);
    expect(
      JSON.parse(
        localStorage.getItem("memory-hud-pinned:v2:account-a:char-1") ?? "null",
      ),
    ).toEqual(["world_anchor", "mental_state", "profile_note"]);

    act(() => {
      setTokens(accessTokenFor("account-b"), "refresh-b");
    });
    expect(screen.queryByText("Profile")).not.toBeInTheDocument();
    expect(
      localStorage.getItem("memory-hud-pinned:v2:account-b:char-1"),
    ).toBeNull();

    act(() => {
      setTokens(accessTokenFor("account-a"), "refresh-a");
    });
    expect(screen.getByText("Profile")).toBeInTheDocument();
  });

  it("discards ownerless legacy pinned preferences", () => {
    localStorage.setItem(
      "memory-hud-pinned",
      JSON.stringify({ "char-1": ["profile_note"] }),
    );

    render(<MemoryHUD characterId="char-1" />);

    expect(localStorage.getItem("memory-hud-pinned")).toBeNull();
    expect(screen.getByText("World")).toBeInTheDocument();
    expect(screen.getByText("Mental")).toBeInTheDocument();
  });

  it("surfaces pinned-table preference load failures", () => {
    const getItemSpy = vi.spyOn(localStorage, "getItem").mockImplementation((key) => {
      if (key.startsWith("memory-hud-pinned")) {
        throw new Error("storage blocked");
      }
      if (key === "blackbox_access_token") {
        return accessTokenFor("account-a");
      }
      return null;
    });

    try {
      render(<MemoryHUD characterId="char-1" />);

      const settingsButton = screen.getByRole("button", {
        name: "hudPinnedTables: storage blocked",
      });

      expect(screen.getByText("World")).toBeInTheDocument();
      expect(screen.getByText("Mental")).toBeInTheDocument();

      fireEvent.click(settingsButton);

      expect(screen.getByRole("alert", { name: "hudPinnedLoadFailed" })).toHaveAccessibleDescription(
        "storage blocked",
      );
    } finally {
      getItemSpy.mockRestore();
    }
  });
});
