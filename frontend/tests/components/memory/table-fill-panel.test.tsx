import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { TableFillPanel } from "@/components/memory/table-fill-panel";
import type { AutoFillConfig, AutoFillConfigUpsert } from "@/hooks/use-auto-fill-config";
import type { ApplyResult, FillResponse, TableFillScheme } from "@/hooks/use-table-fill";
import type { TableScheme } from "@/hooks/use-table-scheme";

const saveMock = vi.fn<(body: AutoFillConfigUpsert) => Promise<AutoFillConfig>>();
const refreshAutoFillConfigMock = vi.fn();
const generateMock = vi.fn();
const applyMock = vi.fn();
const resetMock = vi.fn();
const toastErrorMock = vi.fn();

let mockConfig: AutoFillConfig | null = null;
let mockAutoFillConfigLoading = false;
let mockAutoFillConfigError: string | null = null;
let mockAutoFillConfigSaving = false;
let mockTableFillSchemes: TableFillScheme[] = [];
let mockTableFillSchemesLoading = false;
let mockTableFillSchemesError: string | null = null;
let mockTableSchemes: TableScheme[] = [];
let mockTableSchemesLoading = false;
let mockTableSchemesError: string | null = null;
let mockTableFillState: {
  generating: boolean;
  applying: boolean;
  response: FillResponse | null;
  applyResult: ApplyResult | null;
  error: string | null;
  generate: typeof generateMock;
  apply: typeof applyMock;
  reset: typeof resetMock;
};

vi.mock("sonner", () => ({
  toast: {
    error: (...args: unknown[]) => toastErrorMock(...args),
  },
}));

vi.mock("@/hooks/use-auto-fill-config", async (importOriginal) => {
  const mod = await importOriginal<typeof import("@/hooks/use-auto-fill-config")>();
  return {
    ...mod,
    useAutoFillConfig: () => ({
      config: mockConfig,
      loading: mockAutoFillConfigLoading,
      saving: mockAutoFillConfigSaving,
      error: mockAutoFillConfigError,
      refresh: refreshAutoFillConfigMock,
      save: saveMock,
    }),
  };
});

vi.mock("@/hooks/use-table-fill", async (importOriginal) => {
  const mod = await importOriginal<typeof import("@/hooks/use-table-fill")>();
  return {
    ...mod,
    useTableFill: () => mockTableFillState,
    useTableFillSchemes: () => ({
      schemes: mockTableFillSchemes,
      loading: mockTableFillSchemesLoading,
      error: mockTableFillSchemesError,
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
      loading: mockTableSchemesLoading,
      error: mockTableSchemesError,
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

function setMockSchemeCatalogsWithAlternatives() {
  mockTableFillSchemes = [
    buildMockFillScheme(),
    {
      ...buildMockFillScheme(),
      id: "fill-scheme-2",
      name: "Custom Fill",
      is_default: false,
    },
  ];
  mockTableSchemes = [
    buildMockTableScheme(),
    {
      ...buildMockTableScheme(),
      id: "table-scheme-2",
      name: "Custom Table Scheme",
      is_system: false,
    },
  ];
}

function switchToManualFillTab() {
  fireEvent.click(screen.getByRole("tab", { name: "manualFill" }));
}

describe("TableFillPanel", () => {
  beforeEach(() => {
    mockConfig = buildMockConfig();
    mockAutoFillConfigLoading = false;
    mockAutoFillConfigError = null;
    mockAutoFillConfigSaving = false;
    mockTableSchemes = [buildMockTableScheme()];
    mockTableSchemesLoading = false;
    mockTableSchemesError = null;
    mockTableFillSchemes = [buildMockFillScheme()];
    mockTableFillSchemesLoading = false;
    mockTableFillSchemesError = null;
    mockTableFillState = {
      generating: false,
      applying: false,
      response: null,
      applyResult: null,
      error: null,
      generate: generateMock,
      apply: applyMock,
      reset: resetMock,
    };
    saveMock.mockReset();
    refreshAutoFillConfigMock.mockReset();
    generateMock.mockReset();
    applyMock.mockReset();
    resetMock.mockReset();
    toastErrorMock.mockReset();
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

    const globalSwitch = screen.getByRole("switch", { name: "autoFillEnabled" });
    expect(globalSwitch).toHaveAttribute("aria-checked", "true");
    expect(globalSwitch).toHaveAccessibleDescription("autoFillEnabledDesc");
  });

  it("announces auto-fill config loading state", () => {
    mockAutoFillConfigLoading = true;

    render(<TableFillPanel characterId="char-1" />);

    const loadingStatus = screen.getByRole("status");
    expect(loadingStatus).toHaveAttribute("aria-live", "polite");
    expect(loadingStatus).toHaveAttribute("aria-busy", "true");
    expect(loadingStatus).toHaveTextContent("loading");
    expect(loadingStatus.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });

  it("shows a retryable load failure instead of a blank auto-fill config", async () => {
    mockConfig = null;
    mockAutoFillConfigError = "auto-fill config store offline";

    render(<TableFillPanel characterId="char-1" />);

    const alert = await screen.findByRole("alert", { name: "loadAutoFillConfigError" });
    expect(alert).toHaveAccessibleDescription("auto-fill config store offline");
    expect(alert).toHaveTextContent("auto-fill config store offline");
    expect(screen.queryByRole("button", { name: "saveAutoFillConfig" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "retryLoad" }));

    expect(refreshAutoFillConfigMock).toHaveBeenCalledTimes(1);
  });

  it("keeps visible auto-fill config while surfacing refresh failures", async () => {
    mockAutoFillConfigError = "auto-fill config temporarily unavailable";

    render(<TableFillPanel characterId="char-1" />);

    await screen.findByText("autoFillEnabled");

    const alert = screen.getByRole("alert", { name: "loadAutoFillConfigError" });
    expect(alert).toHaveAccessibleDescription("auto-fill config temporarily unavailable");
    expect(alert).toHaveTextContent("auto-fill config temporarily unavailable");
    expect(screen.getByRole("switch", { name: "autoFillEnabled" })).toBeInTheDocument();
  });

  it("respects server config for global auto-fill switch", async () => {
    mockConfig = {
      ...buildMockConfig(),
      enabled: false,
    };

    render(<TableFillPanel characterId="char-1" />);

    await screen.findByText("autoFillEnabled");

    const globalSwitch = screen.getByRole("switch", { name: "autoFillEnabled" });
    expect(globalSwitch).toHaveAttribute("aria-checked", "false");
  });

  it("exposes auto-fill scheme selections as pressed buttons", async () => {
    setMockSchemeCatalogsWithAlternatives();

    render(<TableFillPanel characterId="char-1" />);

    await screen.findByText("autoFillEnabled");

    const fillSchemeGroup = screen.getByRole("group", { name: "fillScheme" });
    const tableSchemeGroup = screen.getByRole("group", { name: "tsEditor" });

    expect(
      within(fillSchemeGroup).getByRole("button", { name: "Default Fill" }),
    ).toHaveAttribute("aria-pressed", "true");
    expect(
      within(fillSchemeGroup).getByRole("button", { name: "Custom Fill" }),
    ).toHaveAttribute("aria-pressed", "false");
    expect(
      within(tableSchemeGroup).getByRole("button", { name: "Default Table Scheme" }),
    ).toHaveAttribute("aria-pressed", "true");
    expect(
      within(tableSchemeGroup).getByRole("button", { name: "Custom Table Scheme" }),
    ).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(within(fillSchemeGroup).getByRole("button", { name: "Custom Fill" }));
    fireEvent.click(within(tableSchemeGroup).getByRole("button", { name: "Custom Table Scheme" }));

    expect(
      within(fillSchemeGroup).getByRole("button", { name: "Custom Fill" }),
    ).toHaveAttribute("aria-pressed", "true");
    expect(
      within(tableSchemeGroup).getByRole("button", { name: "Custom Table Scheme" }),
    ).toHaveAttribute("aria-pressed", "true");
  });

  it("announces auto-fill scheme catalog loading states", async () => {
    mockTableFillSchemesLoading = true;
    mockTableSchemesLoading = true;

    render(<TableFillPanel characterId="char-1" />);

    await screen.findByText("autoFillEnabled");

    const fillSchemeLoading = screen.getByRole("status", { name: "fillScheme loading" });
    expect(fillSchemeLoading).toHaveAttribute("aria-live", "polite");
    expect(fillSchemeLoading).toHaveAttribute("aria-busy", "true");
    expect(fillSchemeLoading).toHaveTextContent("loading");
    expect(fillSchemeLoading.querySelector("svg")).toHaveAttribute("aria-hidden", "true");

    const tableSchemeLoading = screen.getByRole("status", { name: "tsEditor loading" });
    expect(tableSchemeLoading).toHaveAttribute("aria-live", "polite");
    expect(tableSchemeLoading).toHaveAttribute("aria-busy", "true");
    expect(tableSchemeLoading).toHaveTextContent("loading");
    expect(tableSchemeLoading.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });

  it("exposes auto-fill configuration and manual fill as linked tabs", async () => {
    render(<TableFillPanel characterId="char-1" conversationId="conv-1" />);

    const tablist = screen.getByRole("tablist", { name: "autoFillConfig / manualFill" });
    const configTab = within(tablist).getByRole("tab", { name: "autoFillConfig" });
    const manualTab = within(tablist).getByRole("tab", { name: "manualFill" });

    expect(configTab).toHaveAttribute("aria-selected", "true");
    expect(configTab).toHaveAttribute("aria-controls", "table-fill-config-panel");
    expect(manualTab).toHaveAttribute("aria-selected", "false");
    expect(manualTab).toHaveAttribute("aria-controls", "table-fill-manual-panel");
    expect(screen.getByRole("tabpanel", { name: "autoFillConfig" })).toHaveAttribute(
      "id",
      "table-fill-config-panel",
    );

    fireEvent.keyDown(configTab, { key: "ArrowRight" });

    expect(manualTab).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel", { name: "manualFill" })).toHaveAttribute(
      "id",
      "table-fill-manual-panel",
    );

    fireEvent.keyDown(manualTab, { key: "Home" });

    expect(configTab).toHaveAttribute("aria-selected", "true");
  });

  it("locks chat_summaries toggle and shows required hint", async () => {
    render(<TableFillPanel characterId="char-1" />);

    await screen.findByText("Chat Summaries");

    const chatSummariesGroup = screen.getByRole("group", { name: "Chat Summaries" });

    const switchEl = within(chatSummariesGroup).getByRole("switch", {
      name: "Chat Summaries - autoFillEnabled",
    });
    expect(switchEl).toBeDisabled();
    expect(switchEl).toHaveAttribute("aria-checked", "true");
    expect(switchEl).toHaveAccessibleDescription("chatSummariesRequiredHint");
    expect(screen.getByText("chatSummariesRequiredHint")).toBeInTheDocument();
  });

  it("forces chat_summaries enabled in save payload", async () => {
    render(<TableFillPanel characterId="char-1" />);

    await screen.findByText("Chat Summaries");

    fireEvent.click(screen.getByRole("switch", { name: "autoFillEnabled" }));

    const saveButton = await screen.findByRole("button", { name: "saveAutoFillConfig" });
    fireEvent.click(saveButton);

    await waitFor(() => {
      expect(saveMock).toHaveBeenCalledTimes(1);
    });

    const payload = saveMock.mock.calls[0][0];
    expect(payload.table_configs.chat_summaries.enabled).toBe(true);
  });

  it("names auto-fill numeric controls and saves table-specific overrides", async () => {
    render(<TableFillPanel characterId="char-1" />);

    await screen.findByText("Chat Summaries");

    expect(screen.getByRole("spinbutton", { name: "fillContextDepth" })).toHaveAccessibleDescription(
      "roundUnitHint",
    );
    expect(screen.getByRole("spinbutton", { name: "updateFrequency" })).toHaveAccessibleDescription(
      "updateFrequencyDesc",
    );

    fireEvent.change(screen.getByRole("spinbutton", { name: "fillContextDepth" }), {
      target: { value: "5" },
    });
    fireEvent.change(screen.getByRole("spinbutton", { name: "updateFrequency" }), {
      target: { value: "3" },
    });
    const tasksGroup = screen.getByRole("group", { name: "Tasks" });
    expect(within(tasksGroup).getByRole("spinbutton", { name: "Tasks - fillContextDepth" })).toHaveAccessibleDescription(
      "roundUnit",
    );
    expect(within(tasksGroup).getByRole("spinbutton", { name: "Tasks - updateFrequency" })).toHaveAccessibleDescription(
      "roundUnit",
    );
    fireEvent.change(within(tasksGroup).getByRole("spinbutton", { name: "Tasks - fillContextDepth" }), {
      target: { value: "9" },
    });
    fireEvent.change(within(tasksGroup).getByRole("spinbutton", { name: "Tasks - updateFrequency" }), {
      target: { value: "6" },
    });
    fireEvent.click(await screen.findByRole("button", { name: "saveAutoFillConfig" }));

    await waitFor(() => {
      expect(saveMock).toHaveBeenCalledTimes(1);
    });

    const payload = saveMock.mock.calls[0][0];
    expect(payload.context_depth).toBe(5);
    expect(payload.update_frequency).toBe(3);
    expect(payload.table_configs.tasks.context_depth).toBe(9);
    expect(payload.table_configs.tasks.update_frequency).toBe(6);
  });

  it("announces auto-fill config save while saving", async () => {
    const { rerender } = render(<TableFillPanel characterId="char-1" />);

    await screen.findByText("Chat Summaries");
    fireEvent.click(screen.getByRole("switch", { name: "autoFillEnabled" }));

    mockAutoFillConfigSaving = true;
    rerender(<TableFillPanel characterId="char-1" />);

    const saveButton = await screen.findByRole("button", { name: "saving" });
    expect(saveButton).toBeDisabled();
    expect(saveButton).toHaveAttribute("aria-busy", "true");
    expect(saveButton).toHaveAttribute("aria-live", "polite");
    expect(saveButton).toHaveAttribute("aria-atomic", "true");
    expect(saveButton.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });

  it("locks auto-fill config controls while saving", async () => {
    setMockSchemeCatalogsWithAlternatives();

    const { rerender } = render(<TableFillPanel characterId="char-1" />);

    await screen.findByText("Chat Summaries");

    fireEvent.click(screen.getByRole("switch", { name: "autoFillEnabled" }));
    fireEvent.click(screen.getByRole("button", { name: "Custom Fill" }));
    fireEvent.click(screen.getByRole("button", { name: "Custom Table Scheme" }));

    mockAutoFillConfigSaving = true;
    rerender(<TableFillPanel characterId="char-1" />);

    const globalSwitch = screen.getByRole("switch", { name: "autoFillEnabled" });
    expect(globalSwitch).toBeDisabled();
    expect(globalSwitch).toHaveAttribute("aria-checked", "false");

    expect(screen.getByRole("button", { name: "Default Fill" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Custom Fill" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Default Table Scheme" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Custom Table Scheme" })).toBeDisabled();

    expect(screen.getByRole("spinbutton", { name: "fillContextDepth" })).toBeDisabled();
    expect(screen.getByRole("spinbutton", { name: "updateFrequency" })).toBeDisabled();

    const tasksGroup = screen.getByRole("group", { name: "Tasks" });
    expect(within(tasksGroup).getByRole("switch", { name: "Tasks - autoFillEnabled" })).toBeDisabled();
    expect(within(tasksGroup).getByRole("spinbutton", { name: "Tasks - fillContextDepth" })).toBeDisabled();
    expect(within(tasksGroup).getByRole("spinbutton", { name: "Tasks - updateFrequency" })).toBeDisabled();

    fireEvent.click(globalSwitch);
    fireEvent.click(screen.getByRole("button", { name: "Default Fill" }));

    expect(globalSwitch).toHaveAttribute("aria-checked", "false");
    expect(screen.getByRole("button", { name: "Custom Fill" })).toHaveAttribute("aria-pressed", "true");
  });

  it("shows the concrete save failure when auto-fill config save is rejected", async () => {
    saveMock.mockRejectedValue(new Error("auto-fill config rejected"));

    render(<TableFillPanel characterId="char-1" />);

    await screen.findByText("Chat Summaries");
    fireEvent.click(screen.getByRole("switch", { name: "autoFillEnabled" }));
    fireEvent.click(await screen.findByRole("button", { name: "saveAutoFillConfig" }));

    await waitFor(() => {
      expect(toastErrorMock).toHaveBeenCalledWith("auto-fill config rejected");
    });
  });

  it("describes fill scheme load failures while keeping auto-fill config visible", async () => {
    mockTableFillSchemesError = "fill scheme catalog offline";

    render(<TableFillPanel characterId="char-1" />);

    await screen.findByText("autoFillEnabled");

    const alert = screen.getByRole("alert", { name: "schemeLoadFailed" });
    expect(alert).toHaveAccessibleDescription("fill scheme catalog offline");
    expect(alert).toHaveTextContent("fill scheme catalog offline");
    expect(screen.getByRole("button", { name: "Default Fill" })).toBeInTheDocument();
  });

  it("describes table scheme load failures while keeping auto-fill config visible", async () => {
    mockTableSchemesError = "table scheme catalog offline";

    render(<TableFillPanel characterId="char-1" />);

    await screen.findByText("autoFillEnabled");

    const alert = screen.getByRole("alert", { name: "tsLoadFailed" });
    expect(alert).toHaveAccessibleDescription("table scheme catalog offline");
    expect(alert).toHaveTextContent("table scheme catalog offline");
    expect(screen.getByRole("button", { name: "Default Table Scheme" })).toBeInTheDocument();
  });

  it("names manual fill context depth and sends it to generation", async () => {
    render(<TableFillPanel characterId="char-1" conversationId="conv-1" />);

    switchToManualFillTab();
    const contextDepthInput = screen.getByRole("spinbutton", { name: "fillContextDepth" });
    expect(contextDepthInput).toHaveAccessibleDescription("roundUnitHint");

    fireEvent.change(contextDepthInput, {
      target: { value: "7" },
    });
    fireEvent.click(screen.getByRole("button", { name: "fillGenerate" }));

    expect(generateMock).toHaveBeenCalledWith({
      conversationId: "conv-1",
      tableNames: ["tasks", "chat_summaries"],
      schemeId: "fill-scheme-1",
      tableSchemeId: "table-scheme-1",
      contextDepth: 7,
    });
  });

  it("exposes manual fill scheme selections as pressed buttons", async () => {
    setMockSchemeCatalogsWithAlternatives();

    render(<TableFillPanel characterId="char-1" conversationId="conv-1" />);

    switchToManualFillTab();

    const fillSchemeGroup = screen.getByRole("group", { name: "fillScheme" });
    const tableSchemeGroup = screen.getByRole("group", { name: "tsEditor" });

    expect(
      within(fillSchemeGroup).getByRole("button", { name: "Default Fill" }),
    ).toHaveAttribute("aria-pressed", "true");
    expect(
      within(fillSchemeGroup).getByRole("button", { name: "Custom Fill" }),
    ).toHaveAttribute("aria-pressed", "false");
    expect(
      within(tableSchemeGroup).getByRole("button", { name: "Default Table Scheme" }),
    ).toHaveAttribute("aria-pressed", "true");
    expect(
      within(tableSchemeGroup).getByRole("button", { name: "Custom Table Scheme" }),
    ).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(within(fillSchemeGroup).getByRole("button", { name: "Custom Fill" }));
    fireEvent.click(within(tableSchemeGroup).getByRole("button", { name: "Custom Table Scheme" }));

    expect(
      within(fillSchemeGroup).getByRole("button", { name: "Custom Fill" }),
    ).toHaveAttribute("aria-pressed", "true");
    expect(
      within(tableSchemeGroup).getByRole("button", { name: "Custom Table Scheme" }),
    ).toHaveAttribute("aria-pressed", "true");
  });

  it("announces manual fill scheme catalog loading states", () => {
    mockTableFillSchemesLoading = true;
    mockTableSchemesLoading = true;

    render(<TableFillPanel characterId="char-1" conversationId="conv-1" />);

    switchToManualFillTab();

    const fillSchemeLoading = screen.getByRole("status", { name: "fillScheme loading" });
    expect(fillSchemeLoading).toHaveAttribute("aria-live", "polite");
    expect(fillSchemeLoading).toHaveAttribute("aria-busy", "true");
    expect(fillSchemeLoading).toHaveTextContent("loading");
    expect(fillSchemeLoading.querySelector("svg")).toHaveAttribute("aria-hidden", "true");

    const tableSchemeLoading = screen.getByRole("status", { name: "tsEditor loading" });
    expect(tableSchemeLoading).toHaveAttribute("aria-live", "polite");
    expect(tableSchemeLoading).toHaveAttribute("aria-busy", "true");
    expect(tableSchemeLoading).toHaveTextContent("loading");
    expect(tableSchemeLoading.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });

  it("names manual fill table selectors as checkboxes", async () => {
    render(<TableFillPanel characterId="char-1" conversationId="conv-1" />);

    switchToManualFillTab();

    const tableGroup = screen.getByRole("group", { name: "fillStepTables" });
    const tasksSelector = within(tableGroup).getByRole("checkbox", { name: "Tasks" });
    expect(tasksSelector).toHaveAttribute("title", "Tasks");
    expect(tasksSelector).toHaveAttribute("aria-checked", "true");

    fireEvent.click(tasksSelector);

    expect(within(tableGroup).getByRole("checkbox", { name: "Tasks" })).toHaveAttribute(
      "aria-checked",
      "false",
    );
  });

  it("explains why manual fill generation is disabled when no table is selected", async () => {
    render(<TableFillPanel characterId="char-1" conversationId="conv-1" />);

    switchToManualFillTab();

    fireEvent.click(screen.getByRole("button", { name: "fillDeselectAll" }));

    const generateButton = screen.getByRole("button", { name: "fillGenerate" });
    expect(generateButton).toBeDisabled();
    expect(generateButton).toHaveAccessibleDescription("fillSelectTableRequired");
    expect(screen.getByText("fillSelectTableRequired")).toBeInTheDocument();

    fireEvent.click(generateButton);

    expect(generateMock).not.toHaveBeenCalled();
  });

  it("announces manual fill generation progress", async () => {
    mockTableFillState = {
      ...mockTableFillState,
      generating: true,
    };

    render(<TableFillPanel characterId="char-1" conversationId="conv-1" />);

    switchToManualFillTab();

    const progress = screen.getByRole("status");
    expect(progress).toHaveAttribute("aria-live", "polite");
    expect(progress).toHaveAttribute("aria-busy", "true");
    expect(progress).toHaveTextContent("fillAnalyzing");
    expect(screen.queryByRole("button", { name: "fillGenerate" })).not.toBeInTheDocument();
  });

  it("locks manual fill generation source controls while analyzing", async () => {
    setMockSchemeCatalogsWithAlternatives();
    mockTableFillState = {
      ...mockTableFillState,
      generating: true,
    };

    render(<TableFillPanel characterId="char-1" conversationId="conv-1" />);

    switchToManualFillTab();

    const tableGroup = screen.getByRole("group", { name: "fillStepTables" });
    const tasksSelector = within(tableGroup).getByRole("checkbox", { name: "Tasks" });
    expect(tasksSelector).toBeDisabled();
    expect(screen.getByRole("button", { name: "fillDeselectAll" })).toBeDisabled();

    const fillSchemeGroup = screen.getByRole("group", { name: "fillScheme" });
    const tableSchemeGroup = screen.getByRole("group", { name: "tsEditor" });
    expect(within(fillSchemeGroup).getByRole("button", { name: "Custom Fill" })).toBeDisabled();
    expect(
      within(tableSchemeGroup).getByRole("button", { name: "Custom Table Scheme" }),
    ).toBeDisabled();
    expect(screen.getByRole("spinbutton", { name: "fillContextDepth" })).toBeDisabled();

    fireEvent.click(tasksSelector);

    expect(tasksSelector).toHaveAttribute("aria-checked", "true");
  });

  it("announces empty manual fill results", async () => {
    mockTableFillState = {
      ...mockTableFillState,
      response: {
        instructions: [],
        token_usage_recorded: false,
        warnings: ["token_usage_ledger_write_failed"],
      },
    };

    render(<TableFillPanel characterId="char-1" conversationId="conv-1" />);

    switchToManualFillTab();

    const ledgerWarning = screen.getByRole("status", {
      name: "tableFillGenerationWarning",
    });
    expect(ledgerWarning).toHaveAccessibleDescription("tableFillTokenUsageWarning");

    const emptyResult = screen.getByText("noSuggestions").closest('[role="status"]');
    expect(emptyResult).not.toBeNull();
    expect(emptyResult).toHaveAttribute("aria-live", "polite");
    expect(emptyResult).toHaveTextContent("noSuggestions");
    expect(screen.getByRole("button", { name: "fillGenerate" })).toBeInTheDocument();
  });

  it("keeps manual fill suggestions actionable when usage recording fails", async () => {
    mockTableFillState = {
      ...mockTableFillState,
      response: {
        instructions: [
          {
            op: "insert",
            table: "tasks",
            data: { title: "Follow up" },
          },
        ],
        token_usage_recorded: false,
        warnings: ["token_usage_ledger_write_failed"],
      },
    };

    render(<TableFillPanel characterId="char-1" conversationId="conv-1" />);

    switchToManualFillTab();

    const ledgerWarning = screen.getByRole("status", {
      name: "tableFillGenerationWarning",
    });
    expect(ledgerWarning).toHaveAccessibleDescription("tableFillTokenUsageWarning");
    expect(screen.getByText("Follow up")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "fillApplySelected" })).toBeEnabled();
  });

  it("explains why manual fill apply is disabled when no suggestion is selected", async () => {
    mockTableFillState = {
      ...mockTableFillState,
      response: {
        instructions: [
          {
            op: "insert",
            table: "tasks",
            data: { title: "Follow up" },
          },
        ],
      },
    };

    render(<TableFillPanel characterId="char-1" conversationId="conv-1" />);

    switchToManualFillTab();

    const suggestionSelector = screen.getByRole("checkbox", {
      name: "Tasks opInsert fillSuggestionSelection 1",
    });
    expect(suggestionSelector).toHaveAttribute("aria-checked", "true");

    fireEvent.click(suggestionSelector);

    const applyButton = screen.getByRole("button", { name: "fillApplySelected" });
    expect(applyButton).toBeDisabled();
    expect(applyButton).toHaveAccessibleDescription("fillSelectInstructionRequired");
    expect(screen.getByText("fillSelectInstructionRequired")).toBeInTheDocument();

    fireEvent.click(applyButton);

    expect(applyMock).not.toHaveBeenCalled();
  });

  it("groups generated manual fill suggestions by table name", async () => {
    mockTableFillState = {
      ...mockTableFillState,
      response: {
        instructions: [
          {
            op: "insert",
            table: "tasks",
            data: { title: "Follow up" },
          },
          {
            op: "update",
            table: "chat_summaries",
            record_id: "summary-123456",
            data: { summary: "Met today" },
          },
        ],
      },
    };

    render(<TableFillPanel characterId="char-1" conversationId="conv-1" />);

    switchToManualFillTab();

    const tasksGroup = screen.getByRole("group", { name: "Tasks" });
    const summariesGroup = screen.getByRole("group", { name: "Chat Summaries" });

    expect(
      within(tasksGroup).getByRole("checkbox", {
        name: "Tasks opInsert fillSuggestionSelection 1",
      }),
    ).toHaveAttribute("aria-checked", "true");
    expect(
      within(summariesGroup).getByRole("checkbox", {
        name: "Chat Summaries opUpdate fillSuggestionSelection 2",
      }),
    ).toHaveAttribute("aria-checked", "true");
  });

  it("announces manual fill apply while selected suggestions are applying", async () => {
    mockTableFillState = {
      ...mockTableFillState,
      applying: true,
      response: {
        instructions: [
          {
            op: "insert",
            table: "tasks",
            data: { title: "Follow up" },
          },
        ],
      },
    };

    render(<TableFillPanel characterId="char-1" conversationId="conv-1" />);

    switchToManualFillTab();

    const applyButton = screen.getByRole("button", { name: "applying" });
    expect(applyButton).toBeDisabled();
    expect(applyButton).toHaveAttribute("aria-busy", "true");
    expect(applyButton).toHaveAttribute("aria-live", "polite");
    expect(applyButton).toHaveAttribute("aria-atomic", "true");
    expect(applyButton.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });

  it("locks manual fill pending controls while selected suggestions are applying", async () => {
    mockTableFillState = {
      ...mockTableFillState,
      applying: true,
      response: {
        instructions: [
          {
            op: "insert",
            table: "tasks",
            data: { title: "Follow up" },
          },
        ],
      },
    };

    render(<TableFillPanel characterId="char-1" conversationId="conv-1" />);

    switchToManualFillTab();

    const suggestionSelector = screen.getByRole("checkbox", {
      name: "Tasks opInsert fillSuggestionSelection 1",
    });
    expect(suggestionSelector).toBeDisabled();
    expect(suggestionSelector).toHaveAttribute("aria-checked", "true");

    const cancelButton = screen.getByRole("button", { name: "cancelChanges" });
    expect(cancelButton).toBeDisabled();

    fireEvent.click(cancelButton);

    expect(resetMock).not.toHaveBeenCalled();
  });

  it("describes manual fill scheme load failures without hiding generation controls", async () => {
    mockTableFillSchemesError = "manual fill schemes temporarily unavailable";

    render(<TableFillPanel characterId="char-1" conversationId="conv-1" />);

    switchToManualFillTab();

    const alert = screen.getByRole("alert", { name: "schemeLoadFailed" });
    expect(alert).toHaveAccessibleDescription("manual fill schemes temporarily unavailable");
    expect(alert).toHaveTextContent("manual fill schemes temporarily unavailable");
    expect(screen.getByRole("button", { name: "fillGenerate" })).toBeInTheDocument();
  });

  it("describes manual table scheme load failures without hiding generation controls", async () => {
    mockTableSchemesError = "manual table schemes temporarily unavailable";

    render(<TableFillPanel characterId="char-1" conversationId="conv-1" />);

    switchToManualFillTab();

    const alert = screen.getByRole("alert", { name: "tsLoadFailed" });
    expect(alert).toHaveAccessibleDescription("manual table schemes temporarily unavailable");
    expect(alert).toHaveTextContent("manual table schemes temporarily unavailable");
    expect(screen.getByRole("button", { name: "fillGenerate" })).toBeInTheDocument();
  });

  it("shows a concrete manual fill apply failure while keeping suggestions visible", async () => {
    mockTableFillState = {
      ...mockTableFillState,
      response: {
        instructions: [
          {
            op: "insert",
            table: "tasks",
            data: { title: "Follow up" },
          },
        ],
      },
      error: "apply transaction rejected",
    };

    render(<TableFillPanel characterId="char-1" />);

    switchToManualFillTab();

    const alert = await screen.findByRole("alert", { name: "tableFillError" });
    expect(alert).toHaveAccessibleDescription("apply transaction rejected");
    expect(alert).toHaveTextContent("apply transaction rejected");
    expect(screen.getByText("Follow up")).toBeInTheDocument();
  });

  it("announces failed manual fill instruction results", async () => {
    mockTableFillState = {
      ...mockTableFillState,
      response: {
        instructions: [
          {
            op: "update",
            table: "tasks",
            record_id: "task-123456",
            data: { status: "done" },
          },
        ],
      },
    };

    const { rerender } = render(<TableFillPanel characterId="char-1" />);

    switchToManualFillTab();
    fireEvent.click(screen.getByRole("button", { name: "fillApplySelected" }));

    expect(applyMock).toHaveBeenCalledWith([
      {
        op: "update",
        table: "tasks",
        record_id: "task-123456",
        data: { status: "done" },
      },
    ]);

    mockTableFillState = {
      ...mockTableFillState,
      applyResult: {
        status: "partial_error",
        results: [{ index: 0, success: false, error: "row locked" }],
        embedding_results: [],
      },
    };

    rerender(<TableFillPanel characterId="char-1" />);

    const summary = screen.getByRole("status");
    expect(summary).toHaveAttribute("aria-live", "polite");
    expect(summary).toHaveTextContent("fillPartialFail");

    const alert = screen.getByRole("alert", { name: "tableFillRowError" });
    expect(alert).toHaveAccessibleDescription("row locked");
    expect(alert).toHaveTextContent("row locked");
  });

  it("keeps a saved manual fill visible when its embedding fails", async () => {
    mockTableFillState = {
      ...mockTableFillState,
      response: {
        instructions: [
          {
            op: "insert",
            table: "tasks",
            data: { title: "Ignore this" },
          },
          {
            op: "insert",
            table: "tasks",
            data: { title: "Follow up" },
          },
        ],
      },
    };

    const { rerender } = render(<TableFillPanel characterId="char-1" />);
    switchToManualFillTab();
    fireEvent.click(
      screen.getByRole("checkbox", {
        name: "Tasks opInsert fillSuggestionSelection 1",
      }),
    );
    fireEvent.click(screen.getByRole("button", { name: "fillApplySelected" }));

    expect(applyMock).toHaveBeenCalledWith([
      {
        op: "insert",
        table: "tasks",
        data: { title: "Follow up" },
      },
    ]);

    mockTableFillState = {
      ...mockTableFillState,
      applyResult: {
        status: "partial_error",
        results: [{ index: 0, success: true, record_id: "task-123456" }],
        embedding_results: [
          {
            index: 0,
            table: "tasks",
            record_id: "task-123456",
            status: "embedding_error",
            embedding_dim: null,
            token_usage_recorded: false,
            embedding_written: false,
            error: "embedding provider unavailable",
            warnings: [],
          },
        ],
      },
    };

    rerender(<TableFillPanel characterId="char-1" />);

    expect(screen.getByRole("status")).toHaveTextContent("tableFillEmbeddingPartialFail");
    const alert = screen.getByRole("alert", { name: "tableFillEmbeddingError" });
    expect(alert).toHaveAccessibleDescription("embedding provider unavailable");
    expect(screen.getByText("Follow up").closest(".rounded-md")).toContainElement(alert);
    expect(screen.getByText("Ignore this").closest(".rounded-md")).not.toContainElement(alert);
  });
});
