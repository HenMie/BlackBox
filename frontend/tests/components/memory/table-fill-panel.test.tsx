import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { TableFillPanel } from "@/components/memory/table-fill-panel";
import type { AutoFillConfig, AutoFillConfigUpsert } from "@/hooks/use-auto-fill-config";
import type { TableFillScheme } from "@/hooks/use-table-fill";
import type { TableScheme } from "@/hooks/use-table-scheme";

const saveMock = vi.fn<(body: AutoFillConfigUpsert) => Promise<AutoFillConfig>>();

let mockConfig: AutoFillConfig | null = null;
let mockTableFillSchemes: TableFillScheme[] = [];
let mockTableSchemes: TableScheme[] = [];

vi.mock("@/hooks/use-auto-fill-config", async (importOriginal) => {
  const mod = await importOriginal<typeof import("@/hooks/use-auto-fill-config")>();
  return {
    ...mod,
    useAutoFillConfig: () => ({
      config: mockConfig,
      loading: false,
      saving: false,
      refresh: vi.fn(),
      save: saveMock,
    }),
  };
});

vi.mock("@/hooks/use-table-fill", async (importOriginal) => {
  const mod = await importOriginal<typeof import("@/hooks/use-table-fill")>();
  return {
    ...mod,
    useTableFillSchemes: () => ({
      schemes: mockTableFillSchemes,
      loading: false,
      error: null,
      refresh: vi.fn(),
    }),
  };
});

vi.mock("@/hooks/use-table-scheme", async (importOriginal) => {
  const mod = await importOriginal<typeof import("@/hooks/use-table-scheme")>();
  return {
    ...mod,
    useTableSchemes: () => ({
      schemes: mockTableSchemes,
      loading: false,
      error: null,
      refresh: vi.fn(),
    }),
  };
});

function buildMockConfig(): AutoFillConfig {
  return {
    id: "cfg-1",
    user_id: "user-1",
    character_id: "char-1",
    enabled: true,
    scheme_id: "fill-scheme-1",
    table_scheme_id: "table-scheme-1",
    context_depth: 3,
    update_frequency: 2,
    table_configs: {
      chat_summaries: {
        enabled: false,
        context_depth: null,
        update_frequency: null,
      },
      tasks: {
        enabled: true,
        context_depth: 8,
        update_frequency: 4,
      },
    },
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
}

function buildMockTableScheme(): TableScheme {
  return {
    id: "table-scheme-1",
    user_id: "user-1",
    name: "Default Table Scheme",
    description: null,
    is_system: true,
    tables: {
      tasks: {
        display_name: "Tasks",
        description: "Task list",
        single_row: false,
        columns: [
          { key: "title", name: "Title", description: "", examples: [] },
          { key: "status", name: "Status", description: "", examples: [] },
        ],
        rules: { init: "", insert: "", update: "", delete: "" },
        checks: "",
      },
      chat_summaries: {
        display_name: "Chat Summaries",
        description: "Conversation summaries",
        single_row: false,
        columns: [
          { key: "summary", name: "Summary", description: "", examples: [] },
        ],
        rules: { init: "", insert: "", update: "", delete: "" },
        checks: "",
      },
    },
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
}

function buildMockFillScheme(): TableFillScheme {
  return {
    id: "fill-scheme-1",
    user_id: "user-1",
    name: "Default Fill",
    prompt_text: "",
    temperature: 0.7,
    is_default: true,
    blocks: [],
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
}

describe("TableFillPanel", () => {
  beforeEach(() => {
    mockConfig = buildMockConfig();
    mockTableSchemes = [buildMockTableScheme()];
    mockTableFillSchemes = [buildMockFillScheme()];
    saveMock.mockReset();
    saveMock.mockImplementation(async (body) => ({
      ...buildMockConfig(),
      ...body,
      table_configs: body.table_configs,
    }));
  });

  it("defaults global auto-fill switch to enabled when config is missing", async () => {
    mockConfig = null;

    render(<TableFillPanel characterId="char-1" />);

    await screen.findByText("autoFillEnabled");

    const globalSwitch = screen.getAllByRole("switch")[0];
    expect(globalSwitch).toHaveAttribute("aria-checked", "true");
  });

  it("respects server config for global auto-fill switch", async () => {
    mockConfig = {
      ...buildMockConfig(),
      enabled: false,
    };

    render(<TableFillPanel characterId="char-1" />);

    await screen.findByText("autoFillEnabled");

    const globalSwitch = screen.getAllByRole("switch")[0];
    expect(globalSwitch).toHaveAttribute("aria-checked", "false");
  });

  it("locks chat_summaries toggle and shows required hint", async () => {
    render(<TableFillPanel characterId="char-1" />);

    await screen.findByText("Chat Summaries");

    const row = screen.getByText("Chat Summaries").closest("div.rounded-md");
    expect(row).not.toBeNull();

    const switchEl = within(row as HTMLElement).getByRole("switch");
    expect(switchEl).toBeDisabled();
    expect(switchEl).toHaveAttribute("aria-checked", "true");
    expect(screen.getByText("chatSummariesRequiredHint")).toBeInTheDocument();
  });

  it("forces chat_summaries enabled in save payload", async () => {
    render(<TableFillPanel characterId="char-1" />);

    await screen.findByText("Chat Summaries");

    const switches = screen.getAllByRole("switch");
    fireEvent.click(switches[0]);

    const saveButton = await screen.findByRole("button", { name: "saveAutoFillConfig" });
    fireEvent.click(saveButton);

    await waitFor(() => {
      expect(saveMock).toHaveBeenCalledTimes(1);
    });

    const payload = saveMock.mock.calls[0][0];
    expect(payload.table_configs.chat_summaries.enabled).toBe(true);
  });
});
