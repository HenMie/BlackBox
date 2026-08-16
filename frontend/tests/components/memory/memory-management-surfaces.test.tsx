import { beforeEach, describe, expect, it, vi } from "vitest";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryDrawer } from "@/components/memory-drawer";
import { MemoryAuditLog } from "@/components/memory/memory-audit-log";
import { MemoryTableView } from "@/components/memory/memory-table-view";
import { MemoryVisibilityConfig } from "@/components/memory/memory-visibility-config";
import type {
  AuditLogRecord,
  MemoryRecord,
  VisibilityConfig,
} from "@/hooks/use-memory";

const createMock = vi.fn<(data: Record<string, unknown>) => Promise<void>>();
const updateMock = vi.fn<(
  recordId: string,
  data: Record<string, unknown>,
) => Promise<void>>();
const removeMock = vi.fn<(recordId: string) => Promise<void>>();
const refreshMock = vi.fn();
const loadMoreMock = vi.fn<() => Promise<void>>();
const updateVisibilityMock = vi.fn<(
  tableName: string,
  data: { visible?: boolean },
) => Promise<void>>();

interface MemoryTableState {
  records: MemoryRecord[];
  total: number;
  loading: boolean;
  error: string | null;
  hasLoaded: boolean;
  refresh: typeof refreshMock;
  create: typeof createMock;
  update: typeof updateMock;
  remove: typeof removeMock;
}

interface AuditLogState {
  logs: AuditLogRecord[];
  loading: boolean;
  loadingMore: boolean;
  hasMore: boolean;
  error: string | null;
  refresh: typeof refreshMock;
  loadMore: typeof loadMoreMock;
}

interface VisibilityState {
  configs: VisibilityConfig[];
  loading: boolean;
  error: string | null;
  refresh: typeof refreshMock;
  updateVisibility: typeof updateVisibilityMock;
}

let memoryTableState: MemoryTableState;
let auditLogState: AuditLogState;
let visibilityState: VisibilityState;

const defaultMockTableSchemes = [
  {
    id: "scheme-1",
    user_id: "user-1",
    name: "Default",
    description: null,
    is_system: true,
    tables: {
      world_anchor: {
        display_name: "World Anchor",
        description: "World state",
        single_row: true,
        columns: [],
        rules: { init: "", insert: "", update: "", delete: "" },
        checks: "",
      },
      tasks: {
        display_name: "Tasks",
        description: "Task list",
        single_row: false,
        columns: [],
        rules: { init: "", insert: "", update: "", delete: "" },
        checks: "",
      },
    },
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  },
];
let mockTableSchemes = defaultMockTableSchemes;
let mockTableSchemesLoading = false;
let mockTableSchemesError: string | null = null;
const mockRefreshTableSchemes = vi.fn();
const mockUseTableSchemes = vi.fn((options?: { enabled?: boolean }) => ({
  schemes: mockTableSchemes,
  loading: mockTableSchemesLoading,
  error: mockTableSchemesError,
  refresh: mockRefreshTableSchemes,
  options,
}));
let mockAutoFillConfig: { table_scheme_id: string | null } | null = {
  table_scheme_id: "scheme-1",
};
let mockAutoFillConfigLoading = false;
let mockAutoFillConfigError: string | null = null;
const mockRefreshAutoFillConfig = vi.fn();
const mockUseAutoFillConfig = vi.fn(() => ({
  config: mockAutoFillConfig,
  loading: mockAutoFillConfigLoading,
  saving: false,
  error: mockAutoFillConfigError,
  refresh: mockRefreshAutoFillConfig,
  save: vi.fn(),
}));

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

vi.mock("@/hooks/use-memory", () => ({
  useMemoryTable: () => memoryTableState,
  useMemoryAuditLog: () => auditLogState,
  useMemoryVisibility: () => visibilityState,
}));

vi.mock("@/hooks/use-table-scheme", () => ({
  useTableSchemes: (options?: { enabled?: boolean }) => mockUseTableSchemes(options),
}));

vi.mock("@/hooks/use-auto-fill-config", () => ({
  useAutoFillConfig: () => mockUseAutoFillConfig(),
}));

vi.mock("@/components/memory/table-fill-panel", async () => {
  const { useState } = await import("react");
  return {
    TableFillPanel: ({ characterId }: { characterId: string }) => {
      const [activeTab, setActiveTab] = useState("config");
      return (
        <div data-testid="mock-table-fill-panel" data-character-id={characterId}>
          <button type="button" onClick={() => setActiveTab("fill")}>
            manualFill
          </button>
          <span data-testid="mock-table-fill-tab">{activeTab}</span>
        </div>
      );
    },
  };
});

vi.mock("@/components/memory/memory-vector-viewer", () => ({
  MemoryVectorViewer: ({ characterId }: { characterId: string }) => (
    <div data-testid="mock-memory-vector-viewer" data-character-id={characterId} />
  ),
}));

vi.mock("next-intl", () => ({
  useTranslations: () => {
    const t = (key: string, values?: Record<string, unknown>) => {
      if (typeof values?.name === "string") {
        return `${key}:${values.name}`;
      }
      return key;
    };
    t.rich = (key: string) => key;
    t.raw = (key: string) => key;
    return t;
  },
  useLocale: () => "zh-CN",
}));

vi.mock("@/components/memory/forms", () => ({
  getFormComponent: () =>
    function MockMemoryForm({
      onSave,
      onCancel,
      saving,
    }: {
      onSave: (data: Record<string, unknown>) => void;
      onCancel?: () => void;
      saving?: boolean;
    }) {
      return (
        <div>
          <button
            type="button"
            disabled={saving}
            onClick={() => onSave({ title: "Updated Task" })}
          >
            mockSave
          </button>
          {onCancel && (
            <button type="button" disabled={saving} onClick={onCancel}>
              mockCancel
            </button>
          )}
        </div>
      );
    },
}));

function buildTaskRecord(): MemoryRecord {
  return {
    id: "task-1",
    user_id: "user-1",
    character_id: "char-1",
    content: { title: "Existing Task" },
    version: 1,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: null,
    title: "Existing Task",
    status: "pending",
  };
}

describe("memory management surfaces", () => {
  beforeEach(() => {
    mockTableSchemes = defaultMockTableSchemes;
    mockTableSchemesLoading = false;
    mockTableSchemesError = null;
    mockAutoFillConfig = { table_scheme_id: "scheme-1" };
    mockAutoFillConfigLoading = false;
    mockAutoFillConfigError = null;
    mockRefreshAutoFillConfig.mockReset();
    mockUseAutoFillConfig.mockClear();
    mockRefreshTableSchemes.mockReset();
    mockUseTableSchemes.mockClear();
    createMock.mockReset();
    updateMock.mockReset();
    removeMock.mockReset();
    refreshMock.mockReset();
    loadMoreMock.mockReset();
    updateVisibilityMock.mockReset();

    createMock.mockResolvedValue(undefined);
    updateMock.mockResolvedValue(undefined);
    removeMock.mockResolvedValue(undefined);
    loadMoreMock.mockResolvedValue(undefined);
    updateVisibilityMock.mockResolvedValue(undefined);

    memoryTableState = {
      records: [buildTaskRecord()],
      total: 1,
      loading: false,
      error: null,
      hasLoaded: true,
      refresh: refreshMock,
      create: createMock,
      update: updateMock,
      remove: removeMock,
    };
    auditLogState = {
      logs: [
        {
          id: "audit-1",
          table_name: "tasks",
          record_id: "task-1",
          source: "user_manual",
          change_patch: { title: "Existing Task" },
          created_at: "2026-01-01T00:00:00Z",
        },
      ],
      loading: false,
      loadingMore: false,
      hasMore: false,
      error: null,
      refresh: refreshMock,
      loadMore: loadMoreMock,
    };
    visibilityState = {
      configs: [{ id: "visibility-1", table_name: "tasks", visible: true }],
      loading: false,
      error: null,
      refresh: refreshMock,
      updateVisibility: updateVisibilityMock,
    };
  });

  it("announces memory table initial loading state", () => {
    memoryTableState.records = [];
    memoryTableState.loading = true;
    memoryTableState.hasLoaded = false;

    render(<MemoryTableView tableName="tasks" characterId="char-1" />);

    const loadingStatus = screen.getByRole("status");
    expect(loadingStatus).toHaveAttribute("aria-live", "polite");
    expect(loadingStatus).toHaveAttribute("aria-busy", "true");
    expect(loadingStatus).toHaveAttribute("aria-atomic", "true");
    expect(loadingStatus).toHaveTextContent("loading");
  });

  it.each([
    ["tasks", false, "addRecord"],
    ["world_anchor", true, "mockSave"],
  ])(
    "blocks the %s table editor and retries when its initial load fails",
    async (tableName, singleRow, unsafeControlLabel) => {
      const user = userEvent.setup();
      memoryTableState.records = [];
      memoryTableState.total = 0;
      memoryTableState.error = "memory table read timed out";
      memoryTableState.hasLoaded = false;

      render(
        <MemoryTableView
          tableName={tableName}
          characterId="char-1"
          singleRow={singleRow}
        />,
      );

      expect(
        screen.getByRole("alert", { name: "memoryLoadFailed" }),
      ).toHaveAccessibleDescription("memory table read timed out");
      expect(screen.queryByRole("button", { name: unsafeControlLabel })).not.toBeInTheDocument();
      expect(screen.queryByText("noRecords")).not.toBeInTheDocument();

      await user.click(screen.getByRole("button", {
        name: "retryMemoryLoad: memory table read timed out",
      }));
      expect(refreshMock).toHaveBeenCalledWith({ force: true });
    },
  );

  it("keeps memory table records visible when refresh exposes a load error", () => {
    memoryTableState.error = "memory table read timed out";

    render(<MemoryTableView tableName="tasks" characterId="char-1" />);

    expect(
      screen.getByRole("alert", { name: "memoryLoadFailed" }),
    ).toHaveAccessibleDescription("memory table read timed out");
    expect(screen.getByText("Existing Task")).toBeInTheDocument();
  });

  it("keeps a successfully loaded empty table usable when its refresh fails", () => {
    memoryTableState.records = [];
    memoryTableState.total = 0;
    memoryTableState.error = "memory table refresh timed out";

    render(<MemoryTableView tableName="tasks" characterId="char-1" />);

    expect(
      screen.getByRole("alert", { name: "memoryLoadFailed" }),
    ).toHaveAccessibleDescription("memory table refresh timed out");
    expect(screen.getByText("noRecords")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "addRecord" })).not.toHaveLength(0);
  });

  it("names the memory table row edit, status, and delete controls", () => {
    render(<MemoryTableView tableName="tasks" characterId="char-1" />);

    expect(
      screen.getByRole("textbox", { name: "searchPlaceholder" }),
    ).toHaveAttribute("title", "searchPlaceholder");
    expect(
      screen.getByRole("button", { name: "editMemoryRecordFor:Existing Task" }),
    ).toHaveAttribute("title", "editMemoryRecordFor:Existing Task");
    expect(
      screen.getByRole("button", { name: "changeStatus: statusPending" }),
    ).toHaveAttribute("title", "changeStatus: statusPending");
    expect(
      screen.getByRole("button", { name: "deleteMemoryRecordFor:Existing Task" }),
    ).toHaveAttribute("title", "deleteMemoryRecordFor:Existing Task");
  });

  it("confirms memory table deletes in the product dialog with the record target", async () => {
    const user = userEvent.setup();
    const confirmSpy = vi.spyOn(window, "confirm").mockReturnValue(false);

    render(<MemoryTableView tableName="tasks" characterId="char-1" />);

    await user.click(
      screen.getByRole("button", { name: "deleteMemoryRecordFor:Existing Task" }),
    );

    expect(confirmSpy).not.toHaveBeenCalled();
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("deleteConfirmFor:Existing Task");

    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    expect(removeMock).toHaveBeenCalledWith("task-1");
    await waitFor(() => {
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    });

    confirmSpy.mockRestore();
  });

  it("cancels memory table deletes without touching the remove API", async () => {
    const user = userEvent.setup();

    render(<MemoryTableView tableName="tasks" characterId="char-1" />);

    await user.click(
      screen.getByRole("button", { name: "deleteMemoryRecordFor:Existing Task" }),
    );
    const dialog = await screen.findByRole("alertdialog");

    await user.click(within(dialog).getByRole("button", { name: "cancel" }));

    expect(removeMock).not.toHaveBeenCalled();
    await waitFor(() => {
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    });
  });

  it("announces memory table deletion while the confirmation request is running", async () => {
    const user = userEvent.setup();
    const removeDeferred = createDeferred<void>();
    removeMock.mockReturnValueOnce(removeDeferred.promise);

    render(<MemoryTableView tableName="tasks" characterId="char-1" />);

    await user.click(
      screen.getByRole("button", { name: "deleteMemoryRecordFor:Existing Task" }),
    );
    const dialog = await screen.findByRole("alertdialog");

    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    const deletingButton = within(dialog).getByRole("button", { name: "deleting" });
    expect(deletingButton).toBeDisabled();
    expect(deletingButton).toHaveAttribute("aria-busy", "true");
    expect(deletingButton).toHaveAttribute("aria-live", "polite");
    expect(deletingButton).toHaveAttribute("aria-atomic", "true");
    expect(within(dialog).getByRole("button", { name: "cancel" })).toBeDisabled();
    expect(removeMock).toHaveBeenCalledWith("task-1");
  });

  it("keeps the memory table delete dialog open with the concrete remove failure", async () => {
    const user = userEvent.setup();
    removeMock.mockRejectedValueOnce(new Error("memory table delete locked"));

    render(<MemoryTableView tableName="tasks" characterId="char-1" />);

    await user.click(
      screen.getByRole("button", { name: "deleteMemoryRecordFor:Existing Task" }),
    );
    const dialog = await screen.findByRole("alertdialog");

    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    expect(
      await within(dialog).findByRole("alert", { name: "memoryDeleteFailed" }),
    ).toHaveAccessibleDescription("memory table delete locked");
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(screen.getByText("Existing Task")).toBeInTheDocument();
    expect(removeMock).toHaveBeenCalledWith("task-1");
  });

  it("keeps the edit dialog open and shows the concrete table save failure", async () => {
    const user = userEvent.setup();
    updateMock.mockRejectedValueOnce(new Error("table write locked"));

    render(<MemoryTableView tableName="tasks" characterId="char-1" />);

    await user.click(screen.getByRole("button", { name: "editMemoryRecordFor:Existing Task" }));
    await user.click(screen.getByRole("button", { name: "mockSave" }));

    expect(
      await screen.findByRole("alert", { name: "memorySaveFailed" }),
    ).toHaveAccessibleDescription("table write locked");
    expect(screen.getByText("editRecord")).toBeInTheDocument();
  });

  it("locks the edit dialog close affordances while a table save is pending", async () => {
    const user = userEvent.setup();
    const pendingUpdate = createDeferred<void>();
    updateMock.mockReturnValueOnce(pendingUpdate.promise);

    render(<MemoryTableView tableName="tasks" characterId="char-1" />);

    await user.click(screen.getByRole("button", { name: "editMemoryRecordFor:Existing Task" }));
    const dialog = await screen.findByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "mockSave" }));

    expect(within(dialog).getByRole("button", { name: "mockSave" })).toBeDisabled();
    expect(within(dialog).getByRole("button", { name: "mockCancel" })).toBeDisabled();
    expect(within(dialog).queryByRole("button", { name: "close" })).not.toBeInTheDocument();

    await user.keyboard("{Escape}");

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(updateMock).toHaveBeenCalledWith("task-1", { title: "Updated Task" });

    await act(async () => {
      pendingUpdate.resolve();
      await pendingUpdate.promise;
    });

    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
  });

  it("announces audit log initial loading state", () => {
    auditLogState.logs = [];
    auditLogState.loading = true;

    render(<MemoryAuditLog characterId="char-1" />);

    const loadingStatus = screen.getByRole("status");
    expect(loadingStatus).toHaveAttribute("aria-live", "polite");
    expect(loadingStatus).toHaveAttribute("aria-busy", "true");
    expect(loadingStatus).toHaveAttribute("aria-atomic", "true");
    expect(loadingStatus).toHaveTextContent("loading");
  });

  it("loads the next audit-log page on demand", async () => {
    const user = userEvent.setup();
    auditLogState.hasMore = true;

    render(<MemoryAuditLog characterId="char-1" />);

    await user.click(screen.getByRole("button", { name: "auditLogLoadMore" }));
    expect(loadMoreMock).toHaveBeenCalledOnce();
  });

  it("exposes the audit-log pagination progress without allowing duplicate clicks", () => {
    auditLogState.hasMore = true;
    auditLogState.loadingMore = true;

    render(<MemoryAuditLog characterId="char-1" />);

    const loadMoreButton = screen.getByRole("button", {
      name: "auditLogLoadingMore",
    });
    expect(loadMoreButton).toBeDisabled();
    expect(loadMoreButton).toHaveAttribute("aria-busy", "true");
  });

  it("keeps audit logs visible and retries when audit refresh exposes a load error", async () => {
    const user = userEvent.setup();
    auditLogState.error = "audit log store unavailable";

    render(<MemoryAuditLog characterId="char-1" />);

    expect(
      screen.getByRole("alert", { name: "auditLogLoadFailed" }),
    ).toHaveAccessibleDescription("audit log store unavailable");
    expect(screen.getByText("sourceUserManual")).toBeInTheDocument();
    expect(screen.getByText("Tasks")).toBeInTheDocument();

    await user.click(screen.getByRole("button", {
      name: "retryAuditLog: audit log store unavailable",
    }));
    expect(refreshMock).toHaveBeenCalledOnce();
  });

  it("does not report an empty audit log when its initial request fails", () => {
    auditLogState.logs = [];
    auditLogState.error = "audit log store unavailable";

    render(<MemoryAuditLog characterId="char-1" />);

    expect(
      screen.getByRole("alert", { name: "auditLogLoadFailed" }),
    ).toHaveAccessibleDescription("audit log store unavailable");
    expect(screen.queryByText("noAuditLogs")).not.toBeInTheDocument();
  });

  it("names the audit log table filter and identifies its all-tables option", () => {
    render(<MemoryAuditLog characterId="char-1" />);

    const tableFilter = screen.getByRole("combobox", { name: "auditLog" });
    expect(tableFilter).toBeInTheDocument();
    expect(tableFilter).toHaveTextContent("allMemoryTables");
  });

  it("keeps observed historical tables available in the audit filter", async () => {
    const user = userEvent.setup();
    auditLogState.logs = [
      ...auditLogState.logs,
      {
        id: "audit-legacy",
        table_name: "legacy_notes",
        record_id: "legacy-1",
        source: "user_manual",
        change_patch: null,
        created_at: "2025-12-01T00:00:00Z",
      },
    ];

    render(<MemoryAuditLog characterId="char-1" />);

    await user.click(screen.getByRole("combobox", { name: "auditLog" }));
    expect(
      screen.getByRole("option", { name: "historicalTableName:legacy_notes" }),
    ).toBeInTheDocument();
  });

  it("links each audit change detail to its full record identity", async () => {
    const user = userEvent.setup();

    render(<MemoryAuditLog characterId="char-1" />);

    expect(screen.getByLabelText("recordId: task-1")).toHaveAttribute(
      "title",
      "task-1",
    );
    const detailButton = screen.getByRole("button", {
      name: "changePatch: recordId task-1",
    });
    expect(detailButton).toHaveAttribute("aria-expanded", "false");

    await user.click(detailButton);

    expect(detailButton).toHaveAttribute("aria-expanded", "true");
    expect(
      screen.getByRole("region", { name: "changePatch: recordId task-1" }),
    ).toHaveTextContent('"title": "Existing Task"');
  });

  it("identifies aggregate health events as character health instead of records", () => {
    auditLogState.logs = [
      {
        id: "audit-health",
        table_name: "world_anchor",
        record_id: "character-1",
        source: "message_delete_stale",
        change_patch: { status: "stale" },
        created_at: "2026-01-01T00:00:00Z",
      },
    ];

    render(<MemoryAuditLog characterId="character-1" />);

    expect(
      screen.getByLabelText("memoryHealthTarget: character-1"),
    ).toHaveTextContent("memoryHealthTarget characte");
    expect(
      screen.getByRole("button", {
        name: "changePatch: memoryHealthTarget character-1",
      }),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText("recordId: character-1")).not.toBeInTheDocument();
  });

  it("translates every audit source emitted by the memory services", () => {
    auditLogState.logs = [
      "ai_table_fill",
      "message_delete_stale",
      "rebuild_clear",
      "user_manual_create",
      "user_manual_delete",
      "future_source",
    ].map((source, index) => ({
      id: `audit-${index}`,
      table_name: "tasks",
      record_id: `task-${index}`,
      source,
      change_patch: null,
      created_at: "2026-01-01T00:00:00Z",
    }));

    render(<MemoryAuditLog characterId="char-1" />);

    expect(screen.getByText("sourceAiTableFill")).toBeInTheDocument();
    expect(screen.getByText("sourceMessageDeleteStale")).toBeInTheDocument();
    expect(screen.getByText("sourceRebuildClear")).toBeInTheDocument();
    expect(screen.getByText("sourceUserManualCreate")).toBeInTheDocument();
    expect(screen.getByText("sourceUserManualDelete")).toBeInTheDocument();
    expect(screen.getByText("future_source")).toBeInTheDocument();
  });

  it("lets the table-scheme hook own audit-log and visibility initial requests", () => {
    const audit = render(<MemoryAuditLog characterId="char-1" />);
    expect(mockRefreshTableSchemes).not.toHaveBeenCalled();

    audit.unmount();
    render(<MemoryVisibilityConfig characterId="char-1" />);
    expect(mockRefreshTableSchemes).not.toHaveBeenCalled();
  });

  it("announces visibility config initial loading state", () => {
    mockTableSchemes = [];
    visibilityState.configs = [];
    visibilityState.loading = true;

    render(<MemoryVisibilityConfig characterId="char-1" />);

    const loadingStatus = screen.getByRole("status");
    expect(loadingStatus).toHaveAttribute("aria-live", "polite");
    expect(loadingStatus).toHaveAttribute("aria-busy", "true");
    expect(loadingStatus).toHaveAttribute("aria-atomic", "true");
    expect(loadingStatus).toHaveTextContent("loading");
  });

  it("keeps configured visibility rows usable when table schemes fail to load", async () => {
    const user = userEvent.setup();
    mockTableSchemes = [];
    mockTableSchemesError = "table scheme store unavailable";

    render(<MemoryVisibilityConfig characterId="char-1" />);

    expect(
      screen.getByRole("alert", { name: "tableSchemesLoadFailed" }),
    ).toHaveAccessibleDescription("table scheme store unavailable");
    expect(screen.getByText("tasks")).toBeInTheDocument();

    const taskVisibilityRow = screen.getByText("tasks").closest("div");
    if (!taskVisibilityRow) throw new Error("Tasks visibility row missing");
    await user.click(
      within(taskVisibilityRow).getByRole("switch", {
        name: "visibilityToggleFor:tasks",
      }),
    );
    await user.click(
      within(taskVisibilityRow).getByRole("button", {
        name: "saveVisibilityFor:tasks",
      }),
    );
    expect(updateVisibilityMock).toHaveBeenCalledWith("tasks", { visible: false });

    await user.click(
      screen.getByRole("button", { name: "retryTableSchemes" }),
    );
    expect(mockRefreshTableSchemes).toHaveBeenCalledWith({ force: true });
  });

  it("shows scheme loading without hiding configured visibility rows", () => {
    mockTableSchemes = [];
    mockTableSchemesLoading = true;

    render(<MemoryVisibilityConfig characterId="char-1" />);

    expect(screen.getByText("tasks")).toBeInTheDocument();
    const loadingStatus = screen.getByRole("status");
    expect(loadingStatus).toHaveAttribute("aria-busy", "true");
    expect(loadingStatus).toHaveTextContent("tableSchemesLoading");
  });

  it("keeps configured visibility rows while the active config is loading", () => {
    mockAutoFillConfig = null;
    mockAutoFillConfigLoading = true;

    render(<MemoryVisibilityConfig characterId="char-1" />);

    expect(screen.getByText("tasks")).toBeInTheDocument();
    const loadingStatus = screen.getByRole("status");
    expect(loadingStatus).toHaveAttribute("aria-busy", "true");
    expect(loadingStatus).toHaveTextContent("autoFillConfigLoading");
  });

  it("keeps configured visibility rows and retries an active-config failure", async () => {
    const user = userEvent.setup();
    mockAutoFillConfig = null;
    mockAutoFillConfigError = "auto-fill config unavailable";

    render(<MemoryVisibilityConfig characterId="char-1" />);

    expect(
      screen.getByRole("alert", { name: "loadAutoFillConfigError" }),
    ).toHaveAccessibleDescription("auto-fill config unavailable");
    expect(screen.getByText("tasks")).toBeInTheDocument();

    await user.click(screen.getByRole("button", {
      name: "retryAutoFillConfig: auto-fill config unavailable",
    }));
    expect(mockRefreshAutoFillConfig).toHaveBeenCalledOnce();
  });

  it("retries a visibility read failure without hiding configured rows", async () => {
    const user = userEvent.setup();
    visibilityState.error = "visibility config unavailable";

    render(<MemoryVisibilityConfig characterId="char-1" />);

    expect(
      screen.getByRole("alert", { name: "memoryLoadFailed" }),
    ).toHaveAccessibleDescription("visibility config unavailable");
    expect(screen.getByText("Tasks")).toBeInTheDocument();

    await user.click(screen.getByRole("button", {
      name: "retryMemoryLoad: visibility config unavailable",
    }));
    expect(refreshMock).toHaveBeenCalledOnce();
  });

  it("shows the concrete visibility save failure without reverting the local row", async () => {
    const user = userEvent.setup();
    updateVisibilityMock.mockRejectedValueOnce(new Error("visibility write denied"));

    render(<MemoryVisibilityConfig characterId="char-1" />);

    const taskVisibilityRow = screen.getByText("Tasks").closest("div");
    if (!taskVisibilityRow) throw new Error("Tasks visibility row missing");
    await user.click(
      within(taskVisibilityRow).getByRole("button", {
        name: "saveVisibilityFor:Tasks",
      }),
    );

    expect(
      await screen.findByRole("alert", { name: "memorySaveFailedFor:Tasks" }),
    ).toHaveAccessibleDescription("visibility write denied");
    expect(screen.getByText("Tasks")).toBeInTheDocument();
  });

  it("keeps concurrent visibility saves owned by their table", async () => {
    const user = userEvent.setup();
    const taskSave = createDeferred<void>();
    const worldAnchorSave = createDeferred<void>();
    updateVisibilityMock.mockImplementation((tableName) => {
      if (tableName === "tasks") return taskSave.promise;
      if (tableName === "world_anchor") return worldAnchorSave.promise;
      throw new Error(`Unexpected visibility table: ${tableName}`);
    });

    render(<MemoryVisibilityConfig characterId="char-1" />);

    await user.click(
      screen.getByRole("button", { name: "saveVisibilityFor:Tasks" }),
    );
    await user.click(
      screen.getByRole("button", { name: "saveVisibilityFor:World Anchor" }),
    );
    expect(
      screen.getByRole("button", { name: "savingVisibilityFor:Tasks" }),
    ).toBeDisabled();
    expect(
      screen.getByRole("button", { name: "savingVisibilityFor:World Anchor" }),
    ).toBeDisabled();

    await act(async () => {
      taskSave.reject(new Error("tasks visibility write denied"));
      try {
        await taskSave.promise;
      } catch {
        // Expected rejection; the row must keep ownership of its error.
      }
    });

    expect(
      screen.getByRole("alert", { name: "memorySaveFailedFor:Tasks" }),
    ).toHaveAccessibleDescription("tasks visibility write denied");
    expect(
      screen.getByRole("button", { name: "saveVisibilityFor:Tasks" }),
    ).toBeEnabled();
    expect(
      screen.getByRole("button", { name: "savingVisibilityFor:World Anchor" }),
    ).toBeDisabled();

    await act(async () => {
      worldAnchorSave.resolve();
      await worldAnchorSave.promise;
    });
    expect(
      screen.getByRole("button", { name: "saveVisibilityFor:World Anchor" }),
    ).toBeEnabled();
    expect(screen.getByText("tasks visibility write denied")).toBeInTheDocument();
  });

  it("preserves an unsaved visibility row when another row refreshes", async () => {
    const user = userEvent.setup();
    const view = render(<MemoryVisibilityConfig characterId="char-1" />);

    const worldAnchorSwitch = screen.getByRole("switch", {
      name: "visibilityToggleFor:World Anchor",
    });
    await user.click(worldAnchorSwitch);
    expect(worldAnchorSwitch).not.toBeChecked();

    await user.click(
      screen.getByRole("button", { name: "saveVisibilityFor:Tasks" }),
    );
    visibilityState.configs = [
      { id: "visibility-1", table_name: "tasks", visible: true },
      { id: "visibility-2", table_name: "world_anchor", visible: true },
    ];
    view.rerender(<MemoryVisibilityConfig characterId="char-1" />);

    await waitFor(() => expect(worldAnchorSwitch).not.toBeChecked());
  });

  it("preserves a visibility edit made while the same row is saving", async () => {
    const user = userEvent.setup();
    const taskSave = createDeferred<void>();
    updateVisibilityMock.mockReturnValueOnce(taskSave.promise);
    const view = render(<MemoryVisibilityConfig characterId="char-1" />);
    const taskSwitch = screen.getByRole("switch", {
      name: "visibilityToggleFor:Tasks",
    });

    await user.click(taskSwitch);
    expect(taskSwitch).not.toBeChecked();
    await user.click(
      screen.getByRole("button", { name: "saveVisibilityFor:Tasks" }),
    );
    await user.click(taskSwitch);
    expect(taskSwitch).toBeChecked();

    await act(async () => {
      taskSave.resolve();
      await taskSave.promise;
    });
    visibilityState.configs = [
      { id: "visibility-1", table_name: "tasks", visible: false },
    ];
    view.rerender(<MemoryVisibilityConfig characterId="char-1" />);

    await waitFor(() => expect(taskSwitch).toBeChecked());
  });

  it("ignores stale visibility save failures after switching characters", async () => {
    const user = userEvent.setup();
    const pendingSave = createDeferred<void>();
    updateVisibilityMock.mockReturnValueOnce(pendingSave.promise);

    const { rerender } = render(<MemoryVisibilityConfig characterId="char-1" />);

    const oldTaskVisibilityRow = screen.getByText("Tasks").closest("div");
    if (!oldTaskVisibilityRow) throw new Error("Tasks visibility row missing");
    await user.click(
      within(oldTaskVisibilityRow).getByRole("button", {
        name: "saveVisibilityFor:Tasks",
      }),
    );
    expect(
      within(oldTaskVisibilityRow).getByRole("button", {
        name: "savingVisibilityFor:Tasks",
      }),
    ).toBeDisabled();

    rerender(<MemoryVisibilityConfig characterId="char-2" />);

    const newTaskVisibilityRow = screen.getByText("Tasks").closest("div");
    if (!newTaskVisibilityRow) throw new Error("Tasks visibility row missing");
    expect(
      within(newTaskVisibilityRow).getByRole("button", {
        name: "saveVisibilityFor:Tasks",
      }),
    ).toBeEnabled();

    await act(async () => {
      pendingSave.reject(new Error("old visibility save failed"));
      try {
        await pendingSave.promise;
      } catch {
        // Expected rejection; the stale save must not own the visible error.
      }
    });

    expect(screen.queryByText("old visibility save failed")).not.toBeInTheDocument();
    expect(
      within(newTaskVisibilityRow).getByRole("button", {
        name: "saveVisibilityFor:Tasks",
      }),
    ).toBeEnabled();
  });

  it("keeps the drawer delete confirmation open with the concrete remove failure", async () => {
    const user = userEvent.setup();
    removeMock.mockRejectedValueOnce(new Error("memory row delete locked"));

    render(<MemoryDrawer characterId="char-1" open initialView="tasks" />);

    await user.click(screen.getByRole("button", { name: "deleteMemoryRecordFor:Existing Task" }));
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("deleteConfirmFor:Existing Task");

    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    expect(
      await within(dialog).findByRole("alert", { name: "memoryDeleteFailed" }),
    ).toHaveAccessibleDescription("memory row delete locked");
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(screen.getByText("Existing Task")).toBeInTheDocument();
    expect(removeMock).toHaveBeenCalledWith("task-1");
  });

  it("disables table-scheme loading while the memory drawer is closed", () => {
    render(<MemoryDrawer characterId="char-1" open={false} />);

    expect(mockUseTableSchemes).toHaveBeenCalledWith({ enabled: false });
    expect(mockRefreshTableSchemes).not.toHaveBeenCalled();
  });

  it("lets the table-scheme hook own the memory drawer initial request", () => {
    render(<MemoryDrawer characterId="char-1" open />);

    expect(mockUseTableSchemes).toHaveBeenCalledWith({ enabled: true });
    expect(mockRefreshTableSchemes).not.toHaveBeenCalled();
  });

  it("announces table-scheme loading instead of rendering a blank drawer", () => {
    mockTableSchemes = [];
    mockTableSchemesLoading = true;

    render(<MemoryDrawer characterId="char-1" open />);

    const status = screen.getByRole("status", { name: "tableSchemesLoading" });
    expect(status).toHaveAttribute("aria-busy", "true");
    expect(status).toHaveTextContent("tableSchemesLoading");
  });

  it("shows a retryable table-scheme failure without exposing an unknown editor", async () => {
    const user = userEvent.setup();
    mockTableSchemes = [];
    mockTableSchemesError = "table scheme service unavailable";

    render(<MemoryDrawer characterId="char-1" open />);

    expect(
      screen.getByRole("alert", { name: "tableSchemesLoadFailed" }),
    ).toHaveAccessibleDescription("table scheme service unavailable");
    expect(screen.queryByRole("button", { name: "addRecord" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "mockSave" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", {
      name: "retryTableSchemes: table scheme service unavailable",
    }));
    expect(mockRefreshTableSchemes).toHaveBeenCalledWith({ force: true });
  });

  it("opens the table-scheme editor when the loaded catalog is empty", () => {
    mockTableSchemes = [];

    render(<MemoryDrawer characterId="char-1" open />);

    expect(screen.getByText("tsNoSchemes")).toBeInTheDocument();
  });

  it("keeps drawer records visible when table-scheme refresh fails", () => {
    mockTableSchemesError = "table scheme refresh unavailable";

    render(<MemoryDrawer characterId="char-1" open initialView="tasks" />);

    expect(
      screen.getByRole("alert", { name: "tableSchemesLoadFailed" }),
    ).toHaveAccessibleDescription("table scheme refresh unavailable");
    expect(screen.getByText("Existing Task")).toBeInTheDocument();
  });

  it("announces active-config loading instead of choosing an unverified scheme", () => {
    mockAutoFillConfig = null;
    mockAutoFillConfigLoading = true;

    render(<MemoryDrawer characterId="char-1" open initialView="tasks" />);

    const status = screen.getByRole("status", { name: "autoFillConfigLoading" });
    expect(status).toHaveAttribute("aria-busy", "true");
    expect(screen.queryByText("Existing Task")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "addRecord" })).not.toBeInTheDocument();
  });

  it("blocks an unverified table editor and retries the active-config failure", async () => {
    const user = userEvent.setup();
    mockAutoFillConfig = null;
    mockAutoFillConfigError = "auto-fill config unavailable";

    render(<MemoryDrawer characterId="char-1" open initialView="tasks" />);

    expect(
      screen.getByRole("alert", { name: "loadAutoFillConfigError" }),
    ).toHaveAccessibleDescription("auto-fill config unavailable");
    expect(screen.queryByText("Existing Task")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "addRecord" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", {
      name: "retryAutoFillConfig: auto-fill config unavailable",
    }));
    expect(mockRefreshAutoFillConfig).toHaveBeenCalledOnce();
  });

  it("keeps a verified table editor visible when active-config refresh fails", () => {
    mockAutoFillConfigError = "auto-fill config refresh unavailable";

    render(<MemoryDrawer characterId="char-1" open initialView="tasks" />);

    expect(
      screen.getByRole("alert", { name: "loadAutoFillConfigError" }),
    ).toHaveAccessibleDescription("auto-fill config refresh unavailable");
    expect(screen.getByText("Existing Task")).toBeInTheDocument();
  });

  it("keeps independent drawer views available when table schemes fail", () => {
    mockTableSchemes = [];
    mockTableSchemesError = "table scheme service unavailable";

    render(<MemoryDrawer characterId="char-1" open initialView="vectors" />);

    expect(
      screen.getByRole("alert", { name: "tableSchemesLoadFailed" }),
    ).toHaveAccessibleDescription("table scheme service unavailable");
    expect(screen.getByTestId("mock-memory-vector-viewer")).toHaveAttribute(
      "data-character-id",
      "char-1",
    );
  });

  it("exposes audit history in both drawer navigations and renders it as an independent view", () => {
    mockTableSchemes = [];
    mockTableSchemesError = "table scheme service unavailable";
    mockAutoFillConfig = null;
    mockAutoFillConfigError = "auto-fill config unavailable";

    render(<MemoryDrawer characterId="char-1" open initialView="audit" />);

    const memoryNavigations = screen.getAllByRole("navigation", { name: "memorySections" });
    expect(memoryNavigations).toHaveLength(2);
    expect(memoryNavigations[1]).toHaveClass("min-h-0", "overflow-y-auto", "overscroll-contain");
    expect(screen.getAllByRole("button", { name: "auditLog" })).toHaveLength(2);
    expect(screen.getByRole("combobox", { name: "auditLog" })).toHaveTextContent(
      "allMemoryTables",
    );
    expect(screen.getByText("sourceUserManual")).toBeInTheDocument();
    expect(screen.queryByRole("alert", { name: "loadAutoFillConfigError" })).not.toBeInTheDocument();
  });

  it("does not duplicate the table-scheme failure inside visibility config", () => {
    mockTableSchemes = [];
    mockTableSchemesError = "table scheme service unavailable";

    render(<MemoryDrawer characterId="char-1" open initialView="visibility" />);

    expect(
      screen.getAllByRole("alert", { name: "tableSchemesLoadFailed" }),
    ).toHaveLength(1);
    expect(screen.getByText("tasks")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "retryTableSchemes" }),
    ).toBeInTheDocument();
  });

  it("does not duplicate the active-config failure inside visibility config", () => {
    mockAutoFillConfig = null;
    mockAutoFillConfigError = "auto-fill config unavailable";

    render(<MemoryDrawer characterId="char-1" open initialView="visibility" />);

    expect(
      screen.getAllByRole("alert", { name: "loadAutoFillConfigError" }),
    ).toHaveLength(1);
    expect(screen.getByText("tasks")).toBeInTheDocument();
  });

  it.each([
    ["tasks", "addRecord"],
    ["world_anchor", "mockSave"],
  ])(
    "blocks the %s drawer editor and retries when its initial load fails",
    async (initialView, unsafeControlLabel) => {
      const user = userEvent.setup();
      memoryTableState.records = [];
      memoryTableState.total = 0;
      memoryTableState.error = "memory table read timed out";
      memoryTableState.hasLoaded = false;

      render(<MemoryDrawer characterId="char-1" open initialView={initialView} />);

      expect(
        screen.getByRole("alert", { name: "memoryLoadFailed" }),
      ).toHaveAccessibleDescription("memory table read timed out");
      expect(screen.queryByRole("button", { name: unsafeControlLabel })).not.toBeInTheDocument();
      expect(screen.queryByText("noRecords")).not.toBeInTheDocument();

      await user.click(screen.getByRole("button", {
        name: "retryMemoryLoad: memory table read timed out",
      }));
      expect(refreshMock).toHaveBeenCalledWith({ force: true });
    },
  );

  it("keeps drawer records visible when a refresh exposes a load error", () => {
    memoryTableState.error = "memory table refresh timed out";

    render(<MemoryDrawer characterId="char-1" open initialView="tasks" />);

    expect(
      screen.getByRole("alert", { name: "memoryLoadFailed" }),
    ).toHaveAccessibleDescription("memory table refresh timed out");
    expect(screen.getByText("Existing Task")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "editMemoryRecordFor:Existing Task" }),
    ).toBeInTheDocument();
  });

  it("keeps the drawer multi-row editor open with the concrete update failure", async () => {
    const user = userEvent.setup();
    updateMock.mockRejectedValueOnce(new Error("drawer table write locked"));

    render(<MemoryDrawer characterId="char-1" open initialView="tasks" />);

    const editButton = screen.getByRole("button", { name: "editMemoryRecordFor:Existing Task" });
    expect(editButton).toHaveAttribute("title", "editMemoryRecordFor:Existing Task");
    expect(editButton).toHaveAttribute("aria-expanded", "false");

    await user.click(editButton);

    const expandedEditButton = screen.getByRole("button", { name: "editMemoryRecordFor:Existing Task" });
    expect(expandedEditButton).toHaveAttribute("aria-expanded", "true");
    expect(expandedEditButton).toHaveAttribute("aria-controls", "memory-drawer-record-task-1-panel");

    await user.click(screen.getByRole("button", { name: "mockSave" }));

    expect(
      await screen.findByRole("alert", { name: "memorySaveFailedFor:Existing Task" }),
    ).toHaveAccessibleDescription("drawer table write locked");
    expect(screen.getByRole("button", { name: "mockCancel" })).toBeInTheDocument();
    expect(screen.getByText("Existing Task")).toBeInTheDocument();
    expect(updateMock).toHaveBeenCalledWith("task-1", { title: "Updated Task" });
  });

  it("keeps concurrent drawer row saves owned by their records", async () => {
    const user = userEvent.setup();
    const firstSave = createDeferred<void>();
    const secondSave = createDeferred<void>();
    memoryTableState.records = [
      buildTaskRecord(),
      {
        ...buildTaskRecord(),
        id: "task-2",
        title: "Second Task",
        content: { title: "Second Task" },
      },
    ];
    memoryTableState.total = 2;
    updateMock.mockImplementation((recordId) => {
      if (recordId === "task-1") return firstSave.promise;
      if (recordId === "task-2") return secondSave.promise;
      throw new Error(`Unexpected record: ${recordId}`);
    });

    render(<MemoryDrawer characterId="char-1" open initialView="tasks" />);

    await user.click(screen.getAllByRole("button", {
      name: "changeStatus: statusPending",
    })[0]);
    await user.click(screen.getByRole("menuitem", { name: "statusInProgress" }));

    expect(screen.getByRole("button", { name: "memoryStatusUpdating" })).toBeDisabled();
    expect(screen.getByRole("button", {
      name: "editMemoryRecordFor:Existing Task",
    })).toBeDisabled();
    expect(screen.getByRole("button", {
      name: "editMemoryRecordFor:Second Task",
    })).toBeEnabled();

    await user.click(screen.getByRole("button", {
      name: "changeStatus: statusPending",
    }));
    await user.click(screen.getByRole("menuitem", { name: "statusDone" }));

    expect(screen.getAllByRole("button", { name: "memoryStatusUpdating" })).toHaveLength(2);

    await act(async () => {
      firstSave.resolve();
      await firstSave.promise;
    });

    expect(screen.getAllByRole("button", { name: "memoryStatusUpdating" })).toHaveLength(1);
    expect(screen.getByRole("button", {
      name: "editMemoryRecordFor:Existing Task",
    })).toBeEnabled();
    expect(screen.getByRole("button", {
      name: "editMemoryRecordFor:Second Task",
    })).toBeDisabled();

    await act(async () => {
      secondSave.reject(new Error("second task status write locked"));
      try {
        await secondSave.promise;
      } catch {
        // Expected rejection; the row must retain its concrete failure.
      }
    });

    expect(
      screen.getByRole("alert", { name: "memoryStatusUpdateFailed" }),
    ).toHaveAccessibleDescription("second task status write locked");
    expect(screen.queryByRole("button", { name: "memoryStatusUpdating" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", {
      name: "editMemoryRecordFor:Second Task",
    })).toBeEnabled();
  });

  it("does not close a newer drawer editor when an older row save completes", async () => {
    const user = userEvent.setup();
    const firstSave = createDeferred<void>();
    memoryTableState.records = [
      buildTaskRecord(),
      {
        ...buildTaskRecord(),
        id: "task-2",
        title: "Second Task",
        content: { title: "Second Task" },
      },
    ];
    memoryTableState.total = 2;
    updateMock.mockImplementation((recordId) => {
      if (recordId === "task-1") return firstSave.promise;
      return Promise.resolve();
    });

    render(<MemoryDrawer characterId="char-1" open initialView="tasks" />);

    await user.click(screen.getByRole("button", {
      name: "editMemoryRecordFor:Existing Task",
    }));
    await user.click(screen.getByRole("button", { name: "mockSave" }));
    await user.click(screen.getByRole("button", {
      name: "editMemoryRecordFor:Second Task",
    }));

    expect(screen.getByRole("button", {
      name: "editMemoryRecordFor:Second Task",
    })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: "mockSave" })).toBeEnabled();

    await act(async () => {
      firstSave.resolve();
      await firstSave.promise;
    });

    expect(screen.getByRole("button", {
      name: "editMemoryRecordFor:Second Task",
    })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: "mockSave" })).toBeEnabled();
  });

  it("preserves a dynamic-table draft when a background refresh advances the record", async () => {
    const user = userEvent.setup();
    mockTableSchemes = [{
      ...defaultMockTableSchemes[0],
      tables: {
        ...defaultMockTableSchemes[0].tables,
        tasks: {
          ...defaultMockTableSchemes[0].tables.tasks,
          columns: [{
            key: "title",
            name: "Task title",
            description: "",
            examples: [],
            typed_field: "title",
          }],
        },
      },
    }];
    const view = render(<MemoryDrawer characterId="char-1" open initialView="tasks" />);

    await user.click(screen.getByRole("button", {
      name: "editMemoryRecordFor:Existing Task",
    }));
    const titleInput = screen.getByRole("textbox", { name: "Task title" });
    await user.clear(titleInput);
    await user.type(titleInput, "Unsaved local task title");

    memoryTableState.records = [{
      ...buildTaskRecord(),
      version: 2,
      updated_at: "2026-01-02T00:00:00Z",
      title: "Server-side task title",
      content: { title: "Server-side task title" },
    }];
    view.rerender(<MemoryDrawer characterId="char-1" open initialView="tasks" />);

    expect(screen.getByRole("textbox", { name: "Task title" })).toHaveValue(
      "Unsaved local task title",
    );
  });

  it("drops stale drawer row editor state after switching characters", async () => {
    const user = userEvent.setup();
    const pendingUpdate = createDeferred<void>();
    updateMock.mockReturnValueOnce(pendingUpdate.promise);

    const { rerender } = render(<MemoryDrawer characterId="char-1" open initialView="tasks" />);

    await user.click(screen.getByRole("button", { name: "editMemoryRecordFor:Existing Task" }));
    await user.click(screen.getByRole("button", { name: "mockSave" }));
    expect(screen.getByRole("button", { name: "mockSave" })).toBeDisabled();

    rerender(<MemoryDrawer characterId="char-2" open initialView="tasks" />);

    expect(screen.queryByRole("button", { name: "mockSave" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "editMemoryRecordFor:Existing Task" }))
      .toHaveAttribute("aria-expanded", "false");

    await act(async () => {
      pendingUpdate.reject(new Error("old drawer table save failed"));
      try {
        await pendingUpdate.promise;
      } catch {
        // Expected rejection; the stale drawer editor must not own the new panel.
      }
    });

    expect(screen.queryByText("old drawer table save failed")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "mockSave" })).not.toBeInTheDocument();
  });

  it("resets drawer table fill panel state after switching characters", async () => {
    const user = userEvent.setup();

    const { rerender } = render(<MemoryDrawer characterId="char-1" open initialView="ai_fill" />);

    expect(screen.getByTestId("mock-table-fill-panel")).toHaveAttribute("data-character-id", "char-1");
    expect(screen.getByTestId("mock-table-fill-tab")).toHaveTextContent("config");

    await user.click(screen.getByRole("button", { name: "manualFill" }));
    expect(screen.getByTestId("mock-table-fill-tab")).toHaveTextContent("fill");

    rerender(<MemoryDrawer characterId="char-2" open initialView="ai_fill" />);

    expect(screen.getByTestId("mock-table-fill-panel")).toHaveAttribute("data-character-id", "char-2");
    expect(screen.getByTestId("mock-table-fill-tab")).toHaveTextContent("config");
  });

  it("lets drawer navigation override the initial view while open", async () => {
    const user = userEvent.setup();

    render(<MemoryDrawer characterId="char-1" open initialView="tasks" />);

    expect(screen.getByText("Existing Task")).toBeInTheDocument();

    await user.click(screen.getAllByRole("button", { name: "visibilityConfig" })[0]);

    expect(await screen.findByText("visibilityHint")).toBeInTheDocument();
    expect(screen.queryByText("Existing Task")).not.toBeInTheDocument();
  });

  it("keeps the drawer single-row editor visible with the concrete save failure", async () => {
    const user = userEvent.setup();
    updateMock.mockRejectedValueOnce(new Error("single row write locked"));

    render(<MemoryDrawer characterId="char-1" open initialView="world_anchor" />);

    await user.click(screen.getByRole("button", { name: "mockSave" }));

    expect(
      await screen.findByRole("alert", { name: "memorySaveFailed" }),
    ).toHaveAccessibleDescription("single row write locked");
    expect(screen.getByRole("button", { name: "mockSave" })).toBeInTheDocument();
    expect(updateMock).toHaveBeenCalledWith("task-1", { title: "Updated Task" });
  });

  it("names memory drawer chrome, status, and pagination controls", () => {
    memoryTableState.total = 25;

    render(<MemoryDrawer characterId="char-1" open initialView="tasks" />);

    expect(screen.getByRole("button", { name: "closeDrawer" })).toHaveAttribute("title", "closeDrawer");
    for (const label of [
      "World Anchor",
      "Tasks",
      "vectorMemory",
      "aiTableFill",
      "schemeEditor",
      "tsEditor",
      "visibilityConfig",
      "rebuild",
      "recallConfig",
    ]) {
      for (const button of screen.getAllByRole("button", { name: label })) {
        expect(button).toHaveAttribute("title", label);
      }
    }
    expect(screen.getByRole("button", { name: "changeStatus: statusPending" })).toHaveAttribute(
      "title",
      "changeStatus: statusPending",
    );
    expect(screen.getByRole("combobox", { name: "perPage" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "previousPage" })).toHaveAttribute("title", "previousPage");
    expect(screen.getByRole("button", { name: "nextPage" })).toHaveAttribute("title", "nextPage");
  });
});
