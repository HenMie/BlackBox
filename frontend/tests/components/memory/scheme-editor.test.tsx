import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { SchemeEditor } from "@/components/memory/scheme-editor";
import type { TableFillScheme, TableFillSchemeBlock } from "@/hooks/use-table-fill";

const useTableFillSchemesMock = vi.hoisted(() => vi.fn());
const tableFillApiMocks = vi.hoisted(() => ({
  createSchemeBlock: vi.fn(),
  createTableFillScheme: vi.fn(),
  deleteSchemeBlock: vi.fn(),
  deleteTableFillScheme: vi.fn(),
  duplicateTableFillScheme: vi.fn(),
  reorderSchemeBlocks: vi.fn(),
  updateSchemeBlock: vi.fn(),
  updateTableFillScheme: vi.fn(),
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
  useLocale: () => "zh-CN",
}));

vi.mock("@/hooks/use-table-fill", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/hooks/use-table-fill")>();
  return {
    ...actual,
    createSchemeBlock: tableFillApiMocks.createSchemeBlock,
    createTableFillScheme: tableFillApiMocks.createTableFillScheme,
    deleteSchemeBlock: tableFillApiMocks.deleteSchemeBlock,
    deleteTableFillScheme: tableFillApiMocks.deleteTableFillScheme,
    duplicateTableFillScheme: tableFillApiMocks.duplicateTableFillScheme,
    reorderSchemeBlocks: tableFillApiMocks.reorderSchemeBlocks,
    updateSchemeBlock: tableFillApiMocks.updateSchemeBlock,
    updateTableFillScheme: tableFillApiMocks.updateTableFillScheme,
    useTableFillSchemes: useTableFillSchemesMock,
  };
});

const fillBlock: TableFillSchemeBlock = {
  id: "block-1",
  scheme_id: "fill-scheme-1",
  role: "system",
  title: "Greeting Block",
  content: "Keep responses warm.",
  enabled: true,
  order_no: 0,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

const fillScheme: TableFillScheme = {
  id: "fill-scheme-1",
  user_id: "user-1",
  name: "Editable Fill Scheme",
  prompt_text: "Fill relationship memory carefully.",
  temperature: 0.4,
  is_default: false,
  blocks: [fillBlock],
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

function mockSchemesState(
  state: Partial<ReturnType<typeof useTableFillSchemesMock>> & {
    refresh?: ReturnType<typeof vi.fn>;
  } = {}
) {
  const refresh = state.refresh ?? vi.fn();
  useTableFillSchemesMock.mockReturnValue({
    schemes: [],
    loading: false,
    error: null,
    refresh,
    ...state,
  });
  return refresh;
}

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("SchemeEditor", () => {
  beforeEach(() => {
    useTableFillSchemesMock.mockReset();
    Object.values(tableFillApiMocks).forEach((mock) => mock.mockReset());
    toastMocks.error.mockReset();
    toastMocks.success.mockReset();
  });

  it("announces initial fill scheme loading state", () => {
    mockSchemesState({
      schemes: [],
      loading: true,
    });

    render(<SchemeEditor />);

    const loadingStatus = screen.getByRole("status");
    expect(loadingStatus).toHaveAttribute("aria-live", "polite");
    expect(loadingStatus).toHaveAttribute("aria-busy", "true");
    expect(loadingStatus).toHaveAttribute("aria-atomic", "true");
    expect(loadingStatus).toHaveTextContent("loading");
    expect(loadingStatus.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });

  it("announces fill scheme refresh loading while keeping the list visible", () => {
    mockSchemesState({
      schemes: [fillScheme],
      loading: true,
    });

    render(<SchemeEditor />);

    expect(screen.getByText("Editable Fill Scheme")).toBeInTheDocument();
    const loadingStatus = screen.getByRole("status");
    expect(loadingStatus).toHaveAttribute("aria-live", "polite");
    expect(loadingStatus).toHaveAttribute("aria-busy", "true");
    expect(loadingStatus).toHaveAttribute("aria-atomic", "true");
    expect(loadingStatus).toHaveTextContent("loading");
  });

  it("shows a retryable load failure instead of the empty fill-scheme state", async () => {
    const user = userEvent.setup();
    const refresh = mockSchemesState({
      schemes: [],
      error: "fill scheme store offline",
    });

    render(<SchemeEditor />);

    const alert = screen.getByRole("alert", { name: "schemeLoadFailed" });
    expect(alert).toHaveAccessibleDescription("fill scheme store offline");
    expect(alert).toHaveTextContent("fill scheme store offline");
    expect(screen.queryByText("noSchemes")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "retryLoad" }));

    expect(refresh).toHaveBeenCalled();
  });

  it("keeps visible fill schemes while surfacing refresh failures", async () => {
    const user = userEvent.setup();
    const refresh = mockSchemesState({
      schemes: [fillScheme],
      error: "fill schemes temporarily unavailable",
    });

    render(<SchemeEditor />);

    expect(screen.getByText("Editable Fill Scheme")).toBeInTheDocument();
    const alert = screen.getByRole("alert", { name: "schemeLoadFailed" });
    expect(alert).toHaveAccessibleDescription("fill schemes temporarily unavailable");
    expect(alert).toHaveTextContent("fill schemes temporarily unavailable");

    await user.click(screen.getByRole("button", { name: "retryLoad" }));

    expect(refresh).toHaveBeenCalled();
  });

  it("shows the concrete create failure message", async () => {
    const user = userEvent.setup();
    const refresh = mockSchemesState();
    tableFillApiMocks.createTableFillScheme.mockRejectedValueOnce(
      new Error("scheme quota reached")
    );

    render(<SchemeEditor />);

    const refreshCallsBeforeCreate = refresh.mock.calls.length;
    await user.click(screen.getByRole("button", { name: "createScheme" }));

    await waitFor(() => {
      expect(toastMocks.error).toHaveBeenCalledWith("scheme quota reached");
    });
    expect(tableFillApiMocks.createTableFillScheme).toHaveBeenCalledWith({
      name: "schemeNamePlaceholder",
    });
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeCreate);
  });

  it("announces fill scheme creation while the request is running", async () => {
    const user = userEvent.setup();
    const refresh = mockSchemesState();
    const pendingCreate = createDeferred<TableFillScheme>();
    tableFillApiMocks.createTableFillScheme.mockReturnValueOnce(pendingCreate.promise);

    render(<SchemeEditor />);

    const refreshCallsBeforeCreate = refresh.mock.calls.length;
    await user.click(screen.getByRole("button", { name: "createScheme" }));

    const creatingButton = screen.getByRole("button", { name: "creating" });
    expect(creatingButton).toBeDisabled();
    expect(creatingButton).toHaveAttribute("aria-busy", "true");
    expect(creatingButton).toHaveAttribute("aria-live", "polite");
    expect(creatingButton).toHaveAttribute("aria-atomic", "true");
    expect(tableFillApiMocks.createTableFillScheme).toHaveBeenCalledWith({
      name: "schemeNamePlaceholder",
    });
    expect(tableFillApiMocks.createTableFillScheme).toHaveBeenCalledTimes(1);
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeCreate);
  });

  it("shows the concrete duplicate failure message", async () => {
    const user = userEvent.setup();
    const refresh = mockSchemesState({ schemes: [fillScheme] });
    tableFillApiMocks.duplicateTableFillScheme.mockRejectedValueOnce(
      new Error("duplicate fill scheme denied")
    );

    render(<SchemeEditor />);

    const refreshCallsBeforeDuplicate = refresh.mock.calls.length;
    await user.click(
      screen.getByRole("button", {
        name: "duplicateSchemeFor:Editable Fill Scheme",
      })
    );

    await waitFor(() => {
      expect(toastMocks.error).toHaveBeenCalledWith("duplicate fill scheme denied");
    });
    expect(tableFillApiMocks.duplicateTableFillScheme).toHaveBeenCalledWith(fillScheme.id);
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeDuplicate);
  });

  it("names the scheme list edit, duplicate, and delete controls", () => {
    mockSchemesState({ schemes: [fillScheme] });

    render(<SchemeEditor />);

    expect(
      screen.getByRole("button", { name: "editSchemeFor:Editable Fill Scheme" }),
    ).toHaveAttribute("title", "editSchemeFor:Editable Fill Scheme");
    expect(
      screen.getByRole("button", { name: "duplicateSchemeFor:Editable Fill Scheme" }),
    ).toHaveAttribute("title", "duplicateSchemeFor:Editable Fill Scheme");
    expect(
      screen.getByRole("button", { name: "deleteSchemeFor:Editable Fill Scheme" }),
    ).toHaveAttribute("title", "deleteSchemeFor:Editable Fill Scheme");
  });

  it("keeps the scheme delete confirmation open with the concrete failure", async () => {
    const user = userEvent.setup();
    const refresh = mockSchemesState({ schemes: [fillScheme] });
    tableFillApiMocks.deleteTableFillScheme.mockRejectedValueOnce(
      new Error("fill scheme is still assigned")
    );

    render(<SchemeEditor />);

    await user.click(
      screen.getByRole("button", { name: "deleteSchemeFor:Editable Fill Scheme" })
    );
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("schemeDeleteConfirmFor:Editable Fill Scheme");
    const refreshCallsBeforeDelete = refresh.mock.calls.length;

    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    const alert = await within(dialog).findByRole("alert", { name: "saveFailed" });
    expect(alert).toHaveAccessibleDescription("fill scheme is still assigned");
    expect(alert).toHaveTextContent("fill scheme is still assigned");
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(tableFillApiMocks.deleteTableFillScheme).toHaveBeenCalledWith(fillScheme.id);
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeDelete);
  });

  it("announces fill scheme deletion while the confirmation request is running", async () => {
    const user = userEvent.setup();
    const refresh = mockSchemesState({ schemes: [fillScheme] });
    const deleteDeferred = createDeferred<void>();
    tableFillApiMocks.deleteTableFillScheme.mockReturnValueOnce(deleteDeferred.promise);

    render(<SchemeEditor />);

    await user.click(
      screen.getByRole("button", { name: "deleteSchemeFor:Editable Fill Scheme" })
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
    expect(tableFillApiMocks.deleteTableFillScheme).toHaveBeenCalledWith(fillScheme.id);
    expect(tableFillApiMocks.deleteTableFillScheme).toHaveBeenCalledTimes(1);
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeDelete);
  });

  it("shows the concrete scheme save failure message", async () => {
    const user = userEvent.setup();
    const refresh = mockSchemesState({ schemes: [fillScheme] });
    tableFillApiMocks.updateTableFillScheme.mockRejectedValueOnce(
      new Error("fill scheme validation failed")
    );

    render(<SchemeEditor />);

    await user.click(screen.getByRole("button", { name: "editSchemeFor:Editable Fill Scheme" }));
    const nameInput = screen.getByRole("textbox", { name: "schemeName" });
    const refreshCallsBeforeSave = refresh.mock.calls.length;
    await user.clear(nameInput);
    await user.type(nameInput, "Edited Fill Scheme");
    await user.click(screen.getByRole("button", { name: "save" }));

    await waitFor(() => {
      expect(toastMocks.error).toHaveBeenCalledWith("fill scheme validation failed");
    });
    expect(tableFillApiMocks.updateTableFillScheme).toHaveBeenCalledWith(fillScheme.id, {
      name: "Edited Fill Scheme",
      prompt_text: fillScheme.prompt_text,
      temperature: fillScheme.temperature,
    });
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeSave);
  });

  it("announces fill scheme save while the request is running", async () => {
    const user = userEvent.setup();
    const refresh = mockSchemesState({ schemes: [fillScheme] });
    const pendingSave = createDeferred<TableFillScheme>();
    tableFillApiMocks.updateTableFillScheme.mockReturnValueOnce(pendingSave.promise);

    render(<SchemeEditor />);

    await user.click(screen.getByRole("button", { name: "editSchemeFor:Editable Fill Scheme" }));
    const nameInput = screen.getByRole("textbox", { name: "schemeName" });
    const refreshCallsBeforeSave = refresh.mock.calls.length;
    await user.clear(nameInput);
    await user.type(nameInput, "Edited Fill Scheme");
    await user.click(screen.getByRole("button", { name: "save" }));

    const savingButton = screen.getByRole("button", { name: "saving" });
    expect(savingButton).toBeDisabled();
    expect(savingButton).toHaveAttribute("aria-busy", "true");
    expect(savingButton).toHaveAttribute("aria-live", "polite");
    expect(savingButton).toHaveAttribute("aria-atomic", "true");
    expect(tableFillApiMocks.updateTableFillScheme).toHaveBeenCalledWith(fillScheme.id, {
      name: "Edited Fill Scheme",
      prompt_text: fillScheme.prompt_text,
      temperature: fillScheme.temperature,
    });
    expect(tableFillApiMocks.updateTableFillScheme).toHaveBeenCalledTimes(1);
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeSave);
  });

  it("names the scheme detail back control", async () => {
    const user = userEvent.setup();
    mockSchemesState({ schemes: [fillScheme] });

    render(<SchemeEditor />);

    await user.click(screen.getByRole("button", { name: "editSchemeFor:Editable Fill Scheme" }));

    expect(screen.getByRole("button", { name: "backToList" })).toBeInTheDocument();
  });

  it("names the scheme detail fields", async () => {
    const user = userEvent.setup();
    mockSchemesState({ schemes: [fillScheme] });

    render(<SchemeEditor />);

    await user.click(screen.getByRole("button", { name: "editSchemeFor:Editable Fill Scheme" }));

    expect(screen.getByRole("textbox", { name: "schemeName" })).toHaveValue(
      "Editable Fill Scheme"
    );
    expect(screen.getByRole("textbox", { name: "fillPrompt" })).toHaveValue(
      "Fill relationship memory carefully."
    );
    expect(screen.getByRole("slider", { name: "temperature" })).toHaveValue("0.4");
  });

  it("names the block editor fields", async () => {
    const user = userEvent.setup();
    mockSchemesState({ schemes: [fillScheme] });

    render(<SchemeEditor />);

    await user.click(screen.getByRole("button", { name: "editSchemeFor:Editable Fill Scheme" }));
    const blockToggle = screen.getByRole("button", { name: "expandBlock:Greeting Block" });

    expect(blockToggle).toHaveAttribute("aria-expanded", "false");
    expect(blockToggle).toHaveAttribute("title", "expandBlock:Greeting Block");

    await user.click(blockToggle);

    const collapseToggle = screen.getByRole("button", { name: "collapseBlock:Greeting Block" });
    expect(collapseToggle).toHaveAttribute("aria-expanded", "true");
    expect(collapseToggle).toHaveAttribute("aria-controls", "scheme-block-block-1-panel");

    expect(screen.getByRole("combobox", { name: "blockRole" })).toBeInTheDocument();
    expect(screen.getByRole("switch", { name: "blockEnabled" })).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "blockTitle" })).toHaveValue(
      "Greeting Block"
    );
    expect(screen.getByRole("textbox", { name: "blockContent" })).toHaveValue(
      "Keep responses warm."
    );
  });

  it("announces block creation while the request is running", async () => {
    const user = userEvent.setup();
    const refresh = mockSchemesState({ schemes: [fillScheme] });
    const addDeferred = createDeferred<TableFillSchemeBlock>();
    tableFillApiMocks.createSchemeBlock.mockReturnValueOnce(addDeferred.promise);

    render(<SchemeEditor />);

    await user.click(screen.getByRole("button", { name: "editSchemeFor:Editable Fill Scheme" }));
    const refreshCallsBeforeAdd = refresh.mock.calls.length;
    await user.click(screen.getByRole("button", { name: "addBlock" }));

    const addingButton = screen.getByRole("button", { name: "adding" });
    expect(addingButton).toBeDisabled();
    expect(addingButton).toHaveAttribute("aria-busy", "true");
    expect(addingButton).toHaveAttribute("aria-live", "polite");
    expect(addingButton).toHaveAttribute("aria-atomic", "true");
    expect(tableFillApiMocks.createSchemeBlock).toHaveBeenCalledWith(fillScheme.id, {
      role: "system",
      title: "blockTitlePlaceholder",
      content: "",
      enabled: true,
      order_no: fillScheme.blocks.length,
    });
    expect(tableFillApiMocks.createSchemeBlock).toHaveBeenCalledTimes(1);
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeAdd);
  });

  it("keeps the block delete confirmation open with the concrete failure", async () => {
    const user = userEvent.setup();
    const refresh = mockSchemesState({ schemes: [fillScheme] });
    tableFillApiMocks.deleteSchemeBlock.mockRejectedValueOnce(
      new Error("block is used by current draft")
    );

    render(<SchemeEditor />);

    await user.click(screen.getByRole("button", { name: "editSchemeFor:Editable Fill Scheme" }));
    await user.click(
      screen.getByRole("button", { name: "deleteBlockFor:Greeting Block" })
    );
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("deleteBlockConfirmFor:Greeting Block");
    const refreshCallsBeforeDelete = refresh.mock.calls.length;

    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    const alert = await within(dialog).findByRole("alert", { name: "saveFailed" });
    expect(alert).toHaveAccessibleDescription("block is used by current draft");
    expect(alert).toHaveTextContent("block is used by current draft");
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(tableFillApiMocks.deleteSchemeBlock).toHaveBeenCalledWith(fillBlock.id);
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeDelete);
  });

  it("announces block deletion while the confirmation request is running", async () => {
    const user = userEvent.setup();
    const refresh = mockSchemesState({ schemes: [fillScheme] });
    const deleteDeferred = createDeferred<void>();
    tableFillApiMocks.deleteSchemeBlock.mockReturnValueOnce(deleteDeferred.promise);

    render(<SchemeEditor />);

    await user.click(screen.getByRole("button", { name: "editSchemeFor:Editable Fill Scheme" }));
    await user.click(
      screen.getByRole("button", { name: "deleteBlockFor:Greeting Block" })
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
    expect(tableFillApiMocks.deleteSchemeBlock).toHaveBeenCalledWith(fillBlock.id);
    expect(tableFillApiMocks.deleteSchemeBlock).toHaveBeenCalledTimes(1);
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeDelete);
  });

  it("shows the concrete block save failure message", async () => {
    const user = userEvent.setup();
    const refresh = mockSchemesState({ schemes: [fillScheme] });
    tableFillApiMocks.updateSchemeBlock.mockRejectedValueOnce(
      new Error("block content rejected")
    );

    render(<SchemeEditor />);

    await user.click(screen.getByRole("button", { name: "editSchemeFor:Editable Fill Scheme" }));
    await user.click(screen.getByRole("button", { name: "expandBlock:Greeting Block" }));
    const titleInput = screen.getByRole("textbox", { name: "blockTitle" });
    const refreshCallsBeforeSave = refresh.mock.calls.length;
    await user.clear(titleInput);
    await user.type(titleInput, "Updated Greeting Block");
    await user.click(screen.getByRole("button", { name: "save" }));

    await waitFor(() => {
      expect(toastMocks.error).toHaveBeenCalledWith("block content rejected");
    });
    expect(tableFillApiMocks.updateSchemeBlock).toHaveBeenCalledWith(fillBlock.id, {
      role: fillBlock.role,
      title: "Updated Greeting Block",
      content: fillBlock.content,
      enabled: fillBlock.enabled,
    });
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeSave);
  });

  it("announces block save while the request is running", async () => {
    const user = userEvent.setup();
    const refresh = mockSchemesState({ schemes: [fillScheme] });
    const pendingSave = createDeferred<TableFillSchemeBlock>();
    tableFillApiMocks.updateSchemeBlock.mockReturnValueOnce(pendingSave.promise);

    render(<SchemeEditor />);

    await user.click(screen.getByRole("button", { name: "editSchemeFor:Editable Fill Scheme" }));
    await user.click(screen.getByRole("button", { name: "expandBlock:Greeting Block" }));
    const titleInput = screen.getByRole("textbox", { name: "blockTitle" });
    const refreshCallsBeforeSave = refresh.mock.calls.length;
    await user.clear(titleInput);
    await user.type(titleInput, "Updated Greeting Block");
    await user.click(screen.getByRole("button", { name: "save" }));

    const savingButton = screen.getByRole("button", { name: "saving" });
    expect(savingButton).toBeDisabled();
    expect(savingButton).toHaveAttribute("aria-busy", "true");
    expect(savingButton).toHaveAttribute("aria-live", "polite");
    expect(savingButton).toHaveAttribute("aria-atomic", "true");
    expect(tableFillApiMocks.updateSchemeBlock).toHaveBeenCalledWith(fillBlock.id, {
      role: fillBlock.role,
      title: "Updated Greeting Block",
      content: fillBlock.content,
      enabled: fillBlock.enabled,
    });
    expect(tableFillApiMocks.updateSchemeBlock).toHaveBeenCalledTimes(1);
    expect(refresh).toHaveBeenCalledTimes(refreshCallsBeforeSave);
  });
});
