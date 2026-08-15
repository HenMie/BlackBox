import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { TableSchemeEditor } from "@/components/memory/table-scheme-editor";
import type { TableScheme } from "@/hooks/use-table-scheme";

const useTableSchemesMock = vi.hoisted(() => vi.fn());
const tableSchemeApiMocks = vi.hoisted(() => ({
  createTableScheme: vi.fn(),
  deleteTableScheme: vi.fn(),
  duplicateTableScheme: vi.fn(),
  updateTableScheme: vi.fn(),
}));
const toastMocks = vi.hoisted(() => ({
  error: vi.fn(),
  success: vi.fn(),
}));

vi.mock("sonner", () => ({
  toast: toastMocks,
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
}));

vi.mock("@/hooks/use-table-scheme", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/hooks/use-table-scheme")>();
  return {
    ...actual,
    createTableScheme: tableSchemeApiMocks.createTableScheme,
    deleteTableScheme: tableSchemeApiMocks.deleteTableScheme,
    duplicateTableScheme: tableSchemeApiMocks.duplicateTableScheme,
    updateTableScheme: tableSchemeApiMocks.updateTableScheme,
    useTableSchemes: useTableSchemesMock,
  };
});

const tableScheme: TableScheme = {
  id: "table-scheme-1",
  user_id: "user-1",
  name: "Default Table Scheme",
  description: null,
  is_system: true,
  tables: {
    world_anchor: {
      display_name: "World",
      description: "World state",
      single_row: true,
      columns: [
        { key: "location", name: "Location", description: "", examples: [] },
      ],
      rules: { init: "", insert: "", update: "", delete: "" },
      checks: "",
    },
  },
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

const editableTableScheme: TableScheme = {
  ...tableScheme,
  id: "editable-table-scheme-1",
  name: "Editable Table Scheme",
  is_system: false,
};

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("TableSchemeEditor", () => {
  beforeEach(() => {
    useTableSchemesMock.mockReset();
    tableSchemeApiMocks.createTableScheme.mockReset();
    tableSchemeApiMocks.deleteTableScheme.mockReset();
    tableSchemeApiMocks.duplicateTableScheme.mockReset();
    tableSchemeApiMocks.updateTableScheme.mockReset();
    toastMocks.error.mockReset();
    toastMocks.success.mockReset();
  });

  it("announces initial table scheme loading state", () => {
    const refresh = vi.fn();
    useTableSchemesMock.mockReturnValue({
      schemes: [],
      loading: true,
      error: null,
      refresh,
    });

    render(<TableSchemeEditor />);

    const loadingStatus = screen.getByRole("status");
    expect(loadingStatus).toHaveAttribute("aria-live", "polite");
    expect(loadingStatus).toHaveAttribute("aria-busy", "true");
    expect(loadingStatus).toHaveAttribute("aria-atomic", "true");
    expect(loadingStatus).toHaveTextContent("loading");
    expect(loadingStatus.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
    expect(refresh).not.toHaveBeenCalled();
  });

  it("announces table scheme refresh loading while keeping the list visible", () => {
    useTableSchemesMock.mockReturnValue({
      schemes: [tableScheme],
      loading: true,
      error: null,
      refresh: vi.fn(),
    });

    render(<TableSchemeEditor />);

    expect(screen.getByText("Default Table Scheme")).toBeInTheDocument();
    const loadingStatus = screen.getByRole("status");
    expect(loadingStatus).toHaveAttribute("aria-live", "polite");
    expect(loadingStatus).toHaveAttribute("aria-busy", "true");
    expect(loadingStatus).toHaveAttribute("aria-atomic", "true");
    expect(loadingStatus).toHaveTextContent("loading");
  });

  it("shows a retryable load failure instead of the empty table-scheme state", async () => {
    const user = userEvent.setup();
    const refresh = vi.fn();
    useTableSchemesMock.mockReturnValue({
      schemes: [],
      loading: false,
      error: "table scheme store offline",
      refresh,
    });

    render(<TableSchemeEditor />);

    const alert = screen.getByRole("alert", { name: "tsLoadFailed" });
    expect(alert).toHaveAccessibleDescription("table scheme store offline");
    expect(alert).toHaveTextContent("table scheme store offline");
    expect(screen.queryByText("tsNoSchemes")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "retryLoad" }));

    expect(refresh).toHaveBeenCalled();
  });

  it("keeps visible table schemes while surfacing refresh failures", () => {
    const refresh = vi.fn();
    useTableSchemesMock.mockReturnValue({
      schemes: [tableScheme],
      loading: false,
      error: "table schemes temporarily unavailable",
      refresh,
    });

    render(<TableSchemeEditor />);

    expect(screen.getByText("Default Table Scheme")).toBeInTheDocument();
    const alert = screen.getByRole("alert", { name: "tsLoadFailed" });
    expect(alert).toHaveAccessibleDescription("table schemes temporarily unavailable");
    expect(alert).toHaveTextContent("table schemes temporarily unavailable");
  });

  it("creates an empty table scheme and opens it for editing", async () => {
    const user = userEvent.setup();
    const createdScheme: TableScheme = {
      ...editableTableScheme,
      id: "created-table-scheme",
      name: "Fresh Memory Structure",
      tables: {},
    };
    let currentSchemes = [tableScheme];
    const refresh = vi.fn();
    tableSchemeApiMocks.createTableScheme.mockImplementationOnce(async () => {
      currentSchemes = [tableScheme, createdScheme];
      return createdScheme;
    });
    useTableSchemesMock.mockImplementation(() => ({
      schemes: currentSchemes,
      loading: false,
      error: null,
      refresh,
    }));
    render(<TableSchemeEditor />);

    await user.click(screen.getByRole("button", { name: "tsCreateScheme" }));
    const dialog = screen.getByRole("dialog", { name: "tsCreateScheme" });
    const nameInput = within(dialog).getByRole("textbox", { name: "name" });
    await user.type(nameInput, "  Fresh Memory Structure  ");
    await user.click(within(dialog).getByRole("button", { name: "create" }));

    await waitFor(() => {
      expect(tableSchemeApiMocks.createTableScheme).toHaveBeenCalledWith({
        name: "Fresh Memory Structure",
      });
    });
    expect(refresh).not.toHaveBeenCalled();
    expect(screen.queryByRole("dialog", { name: "tsCreateScheme" })).not.toBeInTheDocument();
    expect(
      screen.getByRole("textbox", { name: "tsEditScheme - schemeName" }),
    ).toHaveValue("Fresh Memory Structure");
  });

  it("keeps the create dialog open with the concrete failure", async () => {
    const user = userEvent.setup();
    tableSchemeApiMocks.createTableScheme.mockRejectedValueOnce(
      new Error("table scheme name already exists"),
    );
    useTableSchemesMock.mockReturnValue({
      schemes: [tableScheme],
      loading: false,
      error: null,
      refresh: vi.fn(),
    });

    render(<TableSchemeEditor />);

    await user.click(screen.getByRole("button", { name: "tsCreateScheme" }));
    const dialog = screen.getByRole("dialog", { name: "tsCreateScheme" });
    await user.type(within(dialog).getByRole("textbox", { name: "name" }), "Duplicate");
    await user.click(within(dialog).getByRole("button", { name: "create" }));

    expect(
      await within(dialog).findByRole("alert", { name: "createFailed" }),
    ).toHaveAccessibleDescription("table scheme name already exists");
    expect(screen.getByRole("dialog", { name: "tsCreateScheme" })).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: "create" })).toBeEnabled();
  });

  it("locks the create dialog while the request is pending", async () => {
    const user = userEvent.setup();
    const pendingCreate = createDeferred<TableScheme>();
    tableSchemeApiMocks.createTableScheme.mockReturnValueOnce(pendingCreate.promise);
    useTableSchemesMock.mockReturnValue({
      schemes: [tableScheme],
      loading: false,
      error: null,
      refresh: vi.fn(),
    });

    render(<TableSchemeEditor />);

    await user.click(screen.getByRole("button", { name: "tsCreateScheme" }));
    const dialog = screen.getByRole("dialog", { name: "tsCreateScheme" });
    await user.type(within(dialog).getByRole("textbox", { name: "name" }), "Pending");
    await user.click(within(dialog).getByRole("button", { name: "create" }));

    expect(within(dialog).getByRole("button", { name: "creating" })).toBeDisabled();
    expect(within(dialog).getByRole("button", { name: "creating" })).toHaveAttribute(
      "aria-busy",
      "true",
    );
    expect(within(dialog).getByRole("button", { name: "cancel" })).toBeDisabled();
    expect(within(dialog).getByRole("textbox", { name: "name" })).toBeDisabled();
  });

  it("shows the concrete duplicate failure message", async () => {
    const user = userEvent.setup();
    const refresh = vi.fn();
    tableSchemeApiMocks.duplicateTableScheme.mockRejectedValueOnce(
      new Error("duplicate quota reached")
    );
    useTableSchemesMock.mockReturnValue({
      schemes: [tableScheme],
      loading: false,
      error: null,
      refresh,
    });

    render(<TableSchemeEditor />);

    const refreshCallsBeforeDuplicate = refresh.mock.calls.length;
    await user.click(
      screen.getByRole("button", {
        name: "duplicateSchemeFor:Default Table Scheme",
      })
    );

    await waitFor(() => {
      expect(toastMocks.error).toHaveBeenCalledWith("duplicate quota reached");
    });
    expect(tableSchemeApiMocks.duplicateTableScheme).toHaveBeenCalledWith(tableScheme.id);
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeDuplicate);
  });

  it("uses the duplicate response without refetching the table-scheme catalog", async () => {
    const user = userEvent.setup();
    const refresh = vi.fn();
    tableSchemeApiMocks.duplicateTableScheme.mockResolvedValueOnce({
      ...editableTableScheme,
      id: "duplicated-table-scheme",
    });
    useTableSchemesMock.mockReturnValue({
      schemes: [editableTableScheme],
      loading: false,
      error: null,
      refresh,
    });

    render(<TableSchemeEditor />);

    await user.click(
      screen.getByRole("button", {
        name: "duplicateSchemeFor:Editable Table Scheme",
      }),
    );

    await waitFor(() => {
      expect(tableSchemeApiMocks.duplicateTableScheme).toHaveBeenCalledWith(
        editableTableScheme.id,
      );
    });
    expect(refresh).not.toHaveBeenCalled();
  });

  it("names the table scheme list edit, duplicate, and delete controls", () => {
    useTableSchemesMock.mockReturnValue({
      schemes: [editableTableScheme],
      loading: false,
      error: null,
      refresh: vi.fn(),
    });

    render(<TableSchemeEditor />);

    expect(
      screen.getByRole("button", { name: "tsEditSchemeFor:Editable Table Scheme" }),
    ).toHaveAttribute("title", "tsEditSchemeFor:Editable Table Scheme");
    expect(
      screen.getByRole("button", { name: "duplicateSchemeFor:Editable Table Scheme" }),
    ).toHaveAttribute("title", "duplicateSchemeFor:Editable Table Scheme");
    expect(
      screen.getByRole("button", { name: "deleteSchemeFor:Editable Table Scheme" }),
    ).toHaveAttribute("title", "deleteSchemeFor:Editable Table Scheme");
  });

  it("keeps the delete confirmation open with the concrete delete failure", async () => {
    const user = userEvent.setup();
    const refresh = vi.fn();
    tableSchemeApiMocks.deleteTableScheme.mockRejectedValueOnce(
      new Error("scheme locked by active fill")
    );
    useTableSchemesMock.mockReturnValue({
      schemes: [editableTableScheme],
      loading: false,
      error: null,
      refresh,
    });

    render(<TableSchemeEditor />);

    await user.click(
      screen.getByRole("button", { name: "deleteSchemeFor:Editable Table Scheme" })
    );
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("tsDeleteConfirmFor:Editable Table Scheme");
    const refreshCallsBeforeDelete = refresh.mock.calls.length;

    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    const alert = await within(dialog).findByRole("alert", { name: "saveFailed" });
    expect(alert).toHaveAccessibleDescription("scheme locked by active fill");
    expect(alert).toHaveTextContent("scheme locked by active fill");
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(tableSchemeApiMocks.deleteTableScheme).toHaveBeenCalledWith(editableTableScheme.id);
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeDelete);
  });

  it("uses a successful delete response without refetching the catalog", async () => {
    const user = userEvent.setup();
    const refresh = vi.fn();
    tableSchemeApiMocks.deleteTableScheme.mockResolvedValueOnce(undefined);
    useTableSchemesMock.mockReturnValue({
      schemes: [editableTableScheme],
      loading: false,
      error: null,
      refresh,
    });

    render(<TableSchemeEditor />);

    await user.click(
      screen.getByRole("button", { name: "deleteSchemeFor:Editable Table Scheme" }),
    );
    const dialog = await screen.findByRole("alertdialog");
    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    await waitFor(() => expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument());
    expect(refresh).not.toHaveBeenCalled();
  });

  it("announces table scheme deletion while the confirmation request is running", async () => {
    const user = userEvent.setup();
    const refresh = vi.fn();
    const deleteDeferred = createDeferred<void>();
    tableSchemeApiMocks.deleteTableScheme.mockReturnValueOnce(deleteDeferred.promise);
    useTableSchemesMock.mockReturnValue({
      schemes: [editableTableScheme],
      loading: false,
      error: null,
      refresh,
    });

    render(<TableSchemeEditor />);

    await user.click(
      screen.getByRole("button", { name: "deleteSchemeFor:Editable Table Scheme" })
    );
    const dialog = await screen.findByRole("alertdialog");
    const refreshCallsBeforeDelete = refresh.mock.calls.length;

    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    const deletingButton = within(dialog).getByRole("button", { name: "deleting" });
    expect(deletingButton).toBeDisabled();
    expect(deletingButton).toHaveAttribute("aria-busy", "true");
    expect(deletingButton).toHaveAttribute("aria-live", "polite");
    expect(deletingButton).toHaveAttribute("aria-atomic", "true");
    expect(within(dialog).getByRole("button", { name: "cancel" })).toBeDisabled();
    expect(tableSchemeApiMocks.deleteTableScheme).toHaveBeenCalledWith(editableTableScheme.id);
    expect(tableSchemeApiMocks.deleteTableScheme).toHaveBeenCalledTimes(1);
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeDelete);
  });

  it("shows the concrete save failure message", async () => {
    const user = userEvent.setup();
    const refresh = vi.fn();
    tableSchemeApiMocks.updateTableScheme.mockRejectedValueOnce(
      new Error("table scheme validation failed")
    );
    useTableSchemesMock.mockReturnValue({
      schemes: [editableTableScheme],
      loading: false,
      error: null,
      refresh,
    });

    render(<TableSchemeEditor />);

    await user.click(screen.getByRole("button", { name: "tsEditSchemeFor:Editable Table Scheme" }));
    const nameInput = screen.getByRole("textbox", {
      name: "tsEditScheme - schemeName",
    });
    const refreshCallsBeforeSave = refresh.mock.calls.length;
    await user.clear(nameInput);
    await user.type(nameInput, "Edited Table Scheme");
    await user.click(screen.getByRole("button", { name: "save" }));

    await waitFor(() => {
      expect(toastMocks.error).toHaveBeenCalledWith("table scheme validation failed");
    });
    expect(tableSchemeApiMocks.updateTableScheme).toHaveBeenCalledWith(editableTableScheme.id, {
      name: "Edited Table Scheme",
      description: "",
      tables: editableTableScheme.tables,
    });
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeSave);
  });

  it("uses a successful update response without refetching the catalog", async () => {
    const user = userEvent.setup();
    const refresh = vi.fn();
    tableSchemeApiMocks.updateTableScheme.mockResolvedValueOnce({
      ...editableTableScheme,
      name: "Edited Table Scheme",
    });
    useTableSchemesMock.mockReturnValue({
      schemes: [editableTableScheme],
      loading: false,
      error: null,
      refresh,
    });

    render(<TableSchemeEditor />);

    await user.click(screen.getByRole("button", { name: "tsEditSchemeFor:Editable Table Scheme" }));
    const nameInput = screen.getByRole("textbox", {
      name: "tsEditScheme - schemeName",
    });
    await user.clear(nameInput);
    await user.type(nameInput, "Edited Table Scheme");
    await user.click(screen.getByRole("button", { name: "save" }));

    await waitFor(() => expect(toastMocks.success).toHaveBeenCalledWith("saved"));
    expect(refresh).not.toHaveBeenCalled();
  });

  it("announces table scheme save while the request is running", async () => {
    const user = userEvent.setup();
    const refresh = vi.fn();
    const pendingSave = createDeferred<TableScheme>();
    tableSchemeApiMocks.updateTableScheme.mockReturnValueOnce(pendingSave.promise);
    useTableSchemesMock.mockReturnValue({
      schemes: [editableTableScheme],
      loading: false,
      error: null,
      refresh,
    });

    render(<TableSchemeEditor />);

    await user.click(screen.getByRole("button", { name: "tsEditSchemeFor:Editable Table Scheme" }));
    const nameInput = screen.getByRole("textbox", {
      name: "tsEditScheme - schemeName",
    });
    const refreshCallsBeforeSave = refresh.mock.calls.length;
    await user.clear(nameInput);
    await user.type(nameInput, "Edited Table Scheme");
    await user.click(screen.getByRole("button", { name: "save" }));

    const savingButton = screen.getByRole("button", { name: "saving" });
    expect(savingButton).toBeDisabled();
    expect(savingButton).toHaveAttribute("aria-busy", "true");
    expect(savingButton).toHaveAttribute("aria-live", "polite");
    expect(savingButton).toHaveAttribute("aria-atomic", "true");
    expect(tableSchemeApiMocks.updateTableScheme).toHaveBeenCalledWith(editableTableScheme.id, {
      name: "Edited Table Scheme",
      description: "",
      tables: editableTableScheme.tables,
    });
    expect(tableSchemeApiMocks.updateTableScheme).toHaveBeenCalledTimes(1);
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeSave);
  });

  it("names table-scheme detail icon controls", async () => {
    const user = userEvent.setup();
    useTableSchemesMock.mockReturnValue({
      schemes: [editableTableScheme],
      loading: false,
      error: null,
      refresh: vi.fn(),
    });

    render(<TableSchemeEditor />);

    await user.click(screen.getByRole("button", { name: "tsEditSchemeFor:Editable Table Scheme" }));

    expect(screen.getByRole("button", { name: "backToList" })).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "tsRemoveTable:World" }),
    ).toHaveAttribute("title", "tsRemoveTable:World");
    expect(
      screen.getByRole("textbox", { name: "tsEditScheme - schemeName" }),
    ).toHaveValue("Editable Table Scheme");
    expect(
      screen.getByRole("textbox", { name: "tsEditScheme - description" }),
    ).toHaveValue("");

    const tableToggle = screen.getByRole("button", { name: "tsExpandTable:World" });
    expect(tableToggle).toHaveAttribute("aria-expanded", "false");
    expect(tableToggle).toHaveAttribute("title", "tsExpandTable:World");
    await user.click(tableToggle);
    expect(screen.getByRole("button", { name: "tsCollapseTable:World" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );

    expect(
      screen.getByRole("button", { name: "tsRemoveColumn:Location" }),
    ).toHaveAttribute("title", "tsRemoveColumn:Location");
    expect(
      screen.getByRole("textbox", { name: "World - tsDisplayName" }),
    ).toHaveValue("World");
    expect(screen.getByRole("checkbox", { name: "World - tsSingleRow" })).toBeChecked();
    expect(
      screen.getByRole("textbox", { name: "World - description" }),
    ).toHaveValue("World state");
    expect(screen.getByRole("textbox", { name: "World - tsRule_init" })).toHaveValue("");
    expect(screen.getByRole("textbox", { name: "World - tsRule_insert" })).toHaveValue("");
    expect(screen.getByRole("textbox", { name: "World - tsRule_update" })).toHaveValue("");
    expect(screen.getByRole("textbox", { name: "World - tsRule_delete" })).toHaveValue("");
    expect(screen.getByRole("textbox", { name: "World - tsChecks" })).toHaveValue("");
  });

  it("names column input type selectors with column context", async () => {
    const user = userEvent.setup();
    useTableSchemesMock.mockReturnValue({
      schemes: [editableTableScheme],
      loading: false,
      error: null,
      refresh: vi.fn(),
    });

    render(<TableSchemeEditor />);

    await user.click(screen.getByRole("button", { name: "tsEditSchemeFor:Editable Table Scheme" }));
    await user.click(screen.getByRole("button", { name: "tsExpandTable:World" }));
    const columnToggle = screen.getByRole("button", { name: "tsExpandColumn:Location" });
    expect(columnToggle).toHaveAttribute("aria-expanded", "false");
    expect(columnToggle).toHaveAttribute("title", "tsExpandColumn:Location");
    await user.click(columnToggle);
    expect(screen.getByRole("button", { name: "tsCollapseColumn:Location" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );

    expect(screen.getByRole("textbox", { name: "Location - Key" })).toHaveValue(
      "location",
    );
    expect(screen.getByRole("textbox", { name: "Location - name" })).toHaveValue(
      "Location",
    );
    expect(
      screen.getByRole("textbox", { name: "Location - description" }),
    ).toHaveValue("");
    expect(screen.getByRole("textbox", { name: "Location - tsExamples" })).toHaveValue(
      "",
    );
    expect(
      screen.getByRole("combobox", { name: "tsUiType - Location" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("textbox", { name: "Location - tsUiPlaceholder" }),
    ).toHaveValue("");
  });
});
