import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AdminLogsPage from "@/app/admin/logs/page";
import AdminErrorLogsPage from "@/app/admin/errors/page";
import { runSessionResets } from "@/lib/session-reset";

const useAdminAuditLogsMock = vi.fn();
const useAdminErrorLogsMock = vi.fn();
const useAdminErrorLogDetailMock = vi.fn();
const useAdminErrorStatsMock = vi.fn();
const deleteErrorLogMock = vi.fn();
const deleteErrorLogsMock = vi.fn();
const cleanupErrorLogsMock = vi.fn();
const refetchErrorLogsMock = vi.fn();
const refetchErrorStatsMock = vi.fn();
const toastSuccessMock = vi.fn();
const toastErrorMock = vi.fn();
const formatAuditActionLabelMock = vi.fn();
const formatAuditTargetMock = vi.fn();
const formatAuditDetailMock = vi.fn();

const navMocks = vi.hoisted(() => ({
  pathname: "/admin/logs",
  replace: vi.fn(),
  searchParams: new URLSearchParams(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: vi.fn(),
    replace: (...args: unknown[]) => navMocks.replace(...args),
    back: vi.fn(),
    refresh: vi.fn(),
    prefetch: vi.fn(),
  }),
  usePathname: () => navMocks.pathname,
  useSearchParams: () => navMocks.searchParams,
  redirect: vi.fn(),
}));

vi.mock("next-intl", () => ({
  useLocale: () => "zh-CN",
  useTranslations: (ns: string) => {
    const translator = ((key: string, values?: Record<string, unknown>) => {
      if (key === "page" && values) return `${ns}.${key}:${values.current}/${values.total}`;
      return `${ns}.${key}`;
    }) as ((key: string, values?: Record<string, unknown>) => string) & {
      raw: (key: string) => Record<string, string>;
    };
    translator.raw = () => ({
      user_create: "创建用户",
      model_preset_decrypt: "查看模型方案密钥",
    });
    return translator;
  },
}));

vi.mock("sonner", () => ({
  toast: {
    success: (...args: unknown[]) => toastSuccessMock(...args),
    error: (...args: unknown[]) => toastErrorMock(...args),
  },
}));

vi.mock("@/hooks/use-admin", () => ({
  useAdminAuditLogs: (...args: unknown[]) => useAdminAuditLogsMock(...args),
}));

vi.mock("@/hooks/use-admin-error-logs", () => ({
  useAdminErrorLogs: (...args: unknown[]) => useAdminErrorLogsMock(...args),
  useAdminErrorLogDetail: (...args: unknown[]) => useAdminErrorLogDetailMock(...args),
  useAdminErrorStats: (...args: unknown[]) => useAdminErrorStatsMock(...args),
  adminDeleteErrorLog: (...args: unknown[]) => deleteErrorLogMock(...args),
  adminDeleteErrorLogs: (...args: unknown[]) => deleteErrorLogsMock(...args),
  adminCleanupErrorLogs: (...args: unknown[]) => cleanupErrorLogsMock(...args),
}));

vi.mock("@/lib/admin-audit-log", () => ({
  formatAuditActionLabel: (...args: unknown[]) => formatAuditActionLabelMock(...args),
  formatAuditTarget: (...args: unknown[]) => formatAuditTargetMock(...args),
  formatAuditDetail: (...args: unknown[]) => formatAuditDetailMock(...args),
  formatTaskTypeLabel: (value: string) => value,
}));

describe("Admin observability pages", () => {
  beforeEach(() => {
    navMocks.pathname = "/admin/logs";
    navMocks.replace.mockReset();
    navMocks.searchParams = new URLSearchParams();
    toastSuccessMock.mockReset();
    toastErrorMock.mockReset();
    refetchErrorLogsMock.mockReset();
    refetchErrorStatsMock.mockReset();
    deleteErrorLogMock.mockReset().mockResolvedValue(undefined);
    deleteErrorLogsMock.mockReset().mockResolvedValue({ deleted: 1 });
    cleanupErrorLogsMock.mockReset().mockResolvedValue({ status: "ok" });
    formatAuditActionLabelMock.mockImplementation((action: string) => {
      if (action === "user.create") return "创建用户";
      if (action === "model_preset.decrypt") return "查看模型方案密钥";
      return action;
    });
    formatAuditTargetMock.mockReturnValue("用户 Alice");
    formatAuditDetailMock.mockReturnValue("角色变更");

    useAdminAuditLogsMock.mockReturnValue({
      data: {
        items: [
          {
            id: "log-1",
            action: "user.create",
            ip_address: "127.0.0.1",
            created_at: "2026-03-18T01:02:03Z",
            detail: null,
            target_id: "user-1",
            target_type: "user",
            admin_id: "admin-1",
            admin_email: "ops@example.com",
            admin_username: "Ops",
          },
        ],
        total: 1,
        page: 1,
        per_page: 20,
      },
      loading: false,
      error: null,
      refetch: vi.fn(),
    });

    useAdminErrorStatsMock.mockReturnValue({
      data: { total: 5, last_24h: 2, by_level: { error: 4, critical: 1 } },
      loading: false,
      error: null,
      refetch: refetchErrorStatsMock,
    });

    useAdminErrorLogsMock.mockReturnValue({
      data: {
        items: [
          {
            id: "err-1",
            level: "error",
            source: "backend",
            message: "任务失败",
            stack_trace: null,
            request_id: "req-1",
            path: "/api/v1/jobs",
            method: "POST",
            status_code: 500,
            user_id: "user-1",
            ip_address: "127.0.0.1",
            user_agent: "Vitest",
            context: { phase: "write" },
            created_at: "2026-03-18T01:02:03Z",
          },
        ],
        total: 1,
        page: 1,
        per_page: 20,
      },
      loading: false,
      error: null,
      refetch: refetchErrorLogsMock,
    });

    useAdminErrorLogDetailMock.mockReturnValue({
      data: {
        id: "err-1",
        level: "error",
        source: "backend",
        message: "任务失败",
        stack_trace: "Traceback",
        request_id: "req-1",
        path: "/api/v1/jobs",
        method: "POST",
        status_code: 500,
        user_id: "user-1",
        ip_address: "127.0.0.1",
        user_agent: "Vitest",
        context: { phase: "write" },
        created_at: "2026-03-18T01:02:03Z",
      },
      loading: false,
      error: null,
    });
  });

  it("renders audit logs with admin column and supports filtering system settings and provider actions", async () => {
    const user = userEvent.setup();
    render(<AdminLogsPage />);

    expect(screen.getByRole("heading", { name: "admin.auditLogs" })).toBeInTheDocument();
    const actionSelect = screen.getByRole("combobox", { name: "admin.logTable.allActions" });
    expect(actionSelect).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "admin.logTable.adminIdFilter" })).toBeInTheDocument();
    expect(within(screen.getByRole("list", { name: "admin.logTable.compactList" })).getByRole("listitem")).toBeInTheDocument();
    expect(screen.getAllByText("创建用户").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("用户 Alice").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("角色变更").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("127.0.0.1").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Ops (ops@example.com)").length).toBeGreaterThanOrEqual(1);

    await user.click(actionSelect);
    expect(await screen.findByRole("option", { name: "user.update" })).toBeInTheDocument();
    expect(await screen.findByRole("option", { name: "user.revoke_sessions" })).toBeInTheDocument();
    expect(await screen.findByRole("option", { name: "error_log.delete" })).toBeInTheDocument();
    expect(await screen.findByRole("option", { name: "system_settings.update" })).toBeInTheDocument();
    expect(await screen.findByRole("option", { name: "model_provider.decrypt" })).toBeInTheDocument();
    expect(await screen.findByRole("option", { name: "查看模型方案密钥" })).toBeInTheDocument();
    await user.keyboard("{Escape}");

    await user.click(within(screen.getByRole("table")).getByRole("button", { name: "admin.logTable.inspect" }));
    const inspectDialog = await screen.findByRole("dialog");
    expect(within(inspectDialog).getByText("admin.logTable.inspectTitle")).toBeInTheDocument();
    expect(within(inspectDialog).getByText("admin.logTable.rawJson")).toBeInTheDocument();
    expect(within(inspectDialog).getByRole("button", { name: "admin.logTable.copyJson" })).toBeInTheDocument();
  });

  it("validates admin_id UUID before querying, filters by full row UUID on click, and renders model_preset.decrypt", async () => {
    const user = userEvent.setup();
    const fullAdminUuid = "550e8400-e29b-41d4-a716-446655440000";
    useAdminAuditLogsMock.mockClear();
    useAdminAuditLogsMock.mockReturnValue({
      data: {
        items: [
          {
            id: "log-decrypt",
            action: "model_preset.decrypt",
            ip_address: "127.0.0.1",
            created_at: "2026-03-18T01:02:03Z",
            detail: { provider: "openai" },
            target_id: "preset-1",
            target_type: "model_preset",
            admin_id: fullAdminUuid,
          },
        ],
        total: 1,
        page: 1,
        per_page: 20,
      },
      loading: false,
      error: null,
      refetch: vi.fn(),
    });

    render(<AdminLogsPage />);

    expect(screen.getAllByText("查看模型方案密钥").length).toBeGreaterThanOrEqual(1);

    const adminIdInput = screen.getByRole("textbox", { name: "admin.logTable.adminIdFilter" });
    await user.type(adminIdInput, "550e8400");

    expect(screen.getByRole("alert")).toHaveTextContent("admin.logTable.invalidAdminId");
    expect(adminIdInput).toHaveAttribute("aria-invalid", "true");

    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 350));
    });
    for (const [params] of useAdminAuditLogsMock.mock.calls) {
      expect((params as { admin_id?: string }).admin_id).toBeUndefined();
    }

    const table = screen.getByRole("table");
    const rowFilterButton = within(table).getByRole("button", {
      name: "admin.logTable.filterByAdminId",
    });
    await user.click(rowFilterButton);

    expect(adminIdInput).toHaveValue(fullAdminUuid);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(useAdminAuditLogsMock).toHaveBeenLastCalledWith({
      page: 1,
      per_page: 20,
      action: undefined,
      admin_id: fullAdminUuid,
      target_type: undefined,
      target_id: undefined,
      from: undefined,
      to: undefined,
    });
  });

  it("names audit-log pagination controls", () => {
    useAdminAuditLogsMock.mockReturnValue({
      data: {
        items: [
          {
            id: "log-1",
            action: "user.create",
            ip_address: "127.0.0.1",
            created_at: "2026-03-18T01:02:03Z",
            detail: null,
            target_id: "user-1",
            target_type: "user",
            admin_id: "admin-1",
            admin_email: "ops@example.com",
            admin_username: "Ops",
          },
        ],
        total: 25,
        page: 1,
        per_page: 20,
      },
      loading: false,
      error: null,
      refetch: vi.fn(),
    });

    render(<AdminLogsPage />);

    expect(screen.getByRole("button", { name: "admin.pagination.prev" })).toHaveAttribute(
      "title",
      "admin.pagination.prev",
    );
    expect(screen.getByRole("button", { name: "admin.pagination.next" })).toHaveAttribute(
      "title",
      "admin.pagination.next",
    );
  });

  it("shows localized error details and requires confirmation before bulk delete and cleanup", async () => {
    const user = userEvent.setup();
    render(<AdminErrorLogsPage />);

    expect(screen.getByRole("heading", { name: "admin.errorLogs" })).toBeInTheDocument();
    expect(screen.getByRole("spinbutton", { name: "admin.errorTable.cleanupRetention" })).toBeInTheDocument();
    expect(screen.getByText("admin.errorTable.cleanupDaysUnit")).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "admin.errorTable.allLevels" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "admin.errorTable.allSources" })).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "admin.errorTable.path" })).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "admin.errorTable.selectAll" })).toBeInTheDocument();
    const table = screen.getByRole("table");
    const compactList = screen.getByRole("list", { name: "admin.errorTable.compactList" });
    expect(within(table).getByText("admin.errorTable.levelError")).toBeInTheDocument();
    expect(within(table).getByText("admin.errorTable.sourceBackend")).toBeInTheDocument();
    expect(within(table).queryByText("error")).not.toBeInTheDocument();
    expect(within(table).queryByText("backend")).not.toBeInTheDocument();
    expect(within(table).getByRole("checkbox", { name: "admin.errorTable.selectRow" })).toHaveAttribute(
      "title",
      "admin.errorTable.selectRow",
    );
    expect(within(compactList).getByRole("checkbox", { name: "admin.errorTable.selectRow" })).toHaveAttribute(
      "title",
      "admin.errorTable.selectRow",
    );
    expect(within(table).getByRole("button", { name: "admin.errorTable.viewDetail" })).toHaveAttribute(
      "title",
      "admin.errorTable.viewDetail",
    );
    expect(within(compactList).getByRole("button", { name: "admin.errorTable.viewDetail" })).toHaveAttribute(
      "title",
      "admin.errorTable.viewDetail",
    );
    expect(screen.getAllByText("任务失败").length).toBeGreaterThanOrEqual(1);

    await user.click(within(table).getByRole("checkbox", { name: "admin.errorTable.selectRow" }));
    await user.click(screen.getByRole("button", { name: /admin.errorTable.deleteSelected/i }));
    expect(deleteErrorLogsMock).not.toHaveBeenCalled();
    const deleteDialog = await screen.findByRole("alertdialog");
    await user.click(within(deleteDialog).getByRole("button", { name: "common.delete" }));

    await waitFor(() => {
      expect(deleteErrorLogsMock).toHaveBeenCalledWith({ ids: ["err-1"] });
    });
    expect(toastSuccessMock).toHaveBeenCalledWith("admin.errorTable.deletedCount");
    expect(refetchErrorLogsMock).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: /admin.errorTable.cleanup/i }));
    expect(cleanupErrorLogsMock).not.toHaveBeenCalled();
    const confirmDialog = await screen.findByRole("alertdialog");
    expect(within(confirmDialog).getByText("admin.errorTable.cleanupConfirm")).toBeInTheDocument();
    await user.click(within(confirmDialog).getByRole("button", { name: "common.confirm" }));

    await waitFor(() => {
      expect(cleanupErrorLogsMock).toHaveBeenCalledWith(30);
    });
    expect(toastSuccessMock).toHaveBeenCalledWith("admin.errorTable.cleanupSuccess");
    expect(refetchErrorLogsMock).toHaveBeenCalledTimes(2);

    await user.click(within(table).getByRole("button", { name: "admin.errorTable.viewDetail" }));
    expect(await screen.findByRole("heading", { name: "admin.errorTable.detail" })).toBeInTheDocument();
    expect(screen.getByText("Traceback")).toBeInTheDocument();
    expect(screen.getByText("req-1")).toBeInTheDocument();
  });

  it("clears selected logs, detail, and filters when the session changes", async () => {
    const user = userEvent.setup();
    render(<AdminErrorLogsPage />);

    const table = screen.getByRole("table");
    await user.type(screen.getByRole("textbox", { name: "admin.errorTable.path" }), "/sensitive-path");
    await user.click(within(table).getByRole("checkbox", { name: "admin.errorTable.selectRow" }));
    await user.click(within(table).getByRole("button", { name: "admin.errorTable.viewDetail" }));
    await screen.findByRole("heading", { name: "admin.errorTable.detail" });

    act(() => runSessionResets());

    await waitFor(() => {
      expect(screen.queryByRole("heading", { name: "admin.errorTable.detail" })).not.toBeInTheDocument();
    });
    expect(screen.queryByRole("button", { name: /admin.errorTable.deleteSelected/i })).not.toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "admin.errorTable.path" })).toHaveValue("");
  });

  it("does not apply a completed error deletion to a newer session", async () => {
    const user = userEvent.setup();
    let resolveDelete!: (value: { deleted: number }) => void;
    deleteErrorLogsMock.mockImplementationOnce(
      () => new Promise<{ deleted: number }>((resolve) => { resolveDelete = resolve; }),
    );

    render(<AdminErrorLogsPage />);

    await user.click(within(screen.getByRole("table")).getByRole("checkbox", { name: "admin.errorTable.selectRow" }));
    await user.click(screen.getByRole("button", { name: /admin.errorTable.deleteSelected/i }));
    const deleteDialog = await screen.findByRole("alertdialog");
    await user.click(within(deleteDialog).getByRole("button", { name: "common.delete" }));
    expect(deleteErrorLogsMock).toHaveBeenCalledWith({ ids: ["err-1"] });

    act(() => runSessionResets());
    await act(async () => {
      resolveDelete({ deleted: 1 });
    });

    expect(toastSuccessMock).not.toHaveBeenCalled();
  });

  it("shows the concrete error-log detail load failure", async () => {
    const user = userEvent.setup();
    useAdminErrorLogDetailMock.mockReturnValue({
      data: null,
      loading: false,
      error: "error detail store offline",
    });

    render(<AdminErrorLogsPage />);

    await user.click(within(screen.getByRole("table")).getByRole("button", { name: "admin.errorTable.viewDetail" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("error detail store offline");
  });

  it("names error-log pagination controls", () => {
    useAdminErrorLogsMock.mockReturnValue({
      data: {
        items: [
          {
            id: "err-1",
            level: "error",
            source: "backend",
            message: "任务失败",
            stack_trace: null,
            request_id: "req-1",
            path: "/api/v1/jobs",
            method: "POST",
            status_code: 500,
            user_id: "user-1",
            ip_address: "127.0.0.1",
            user_agent: "Vitest",
            context: { phase: "write" },
            created_at: "2026-03-18T01:02:03Z",
          },
        ],
        total: 25,
        page: 1,
        per_page: 20,
      },
      loading: false,
      error: null,
      refetch: refetchErrorLogsMock,
    });

    render(<AdminErrorLogsPage />);

    expect(screen.getByRole("button", { name: "admin.pagination.prev" })).toHaveAttribute(
      "title",
      "admin.pagination.prev",
    );
    expect(screen.getByRole("button", { name: "admin.pagination.next" })).toHaveAttribute(
      "title",
      "admin.pagination.next",
    );
  });

  it("shows concrete error maintenance action failures", async () => {
    const user = userEvent.setup();
    deleteErrorLogsMock.mockRejectedValueOnce(new Error("delete permission denied"));
    cleanupErrorLogsMock.mockRejectedValueOnce(new Error("cleanup retention locked"));

    render(<AdminErrorLogsPage />);

    await user.click(within(screen.getByRole("table")).getByRole("checkbox", { name: "admin.errorTable.selectRow" }));
    await user.click(screen.getByRole("button", { name: /admin.errorTable.deleteSelected/i }));
    const deleteDialog = await screen.findByRole("alertdialog");
    await user.click(within(deleteDialog).getByRole("button", { name: "common.delete" }));

    await waitFor(() => {
      expect(toastErrorMock).toHaveBeenCalledWith("delete permission denied");
    });

    await user.click(within(deleteDialog).getByRole("button", { name: "common.cancel" }));
    await user.click(screen.getByRole("button", { name: /admin.errorTable.cleanup/i }));
    const confirmDialog = await screen.findByRole("alertdialog");
    await user.click(within(confirmDialog).getByRole("button", { name: "common.confirm" }));
    await waitFor(() => {
      expect(toastErrorMock).toHaveBeenCalledWith("cleanup retention locked");
    });
  });

  it("shows an inline validation alert when error-log start date is after end date", () => {
    render(<AdminErrorLogsPage />);

    const startInput = screen.getByLabelText("admin.errorTable.startDate");
    const endInput = screen.getByLabelText("admin.errorTable.endDate");

    fireEvent.change(startInput, { target: { value: "2026-03-20" } });
    fireEvent.change(endInput, { target: { value: "2026-03-18" } });

    expect(screen.getByRole("alert")).toHaveTextContent("admin.errorTable.invalidDateRange");
    expect(startInput).toHaveAttribute("aria-invalid", "true");
    expect(endInput).toHaveAttribute("aria-invalid", "true");
    expect(startInput).toHaveAttribute(
      "aria-describedby",
      "error-logs-date-range-error",
    );
    expect(endInput).toHaveAttribute(
      "aria-describedby",
      "error-logs-date-range-error",
    );

    fireEvent.change(endInput, { target: { value: "2026-03-21" } });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(startInput).not.toHaveAttribute("aria-describedby");
    expect(endInput).not.toHaveAttribute("aria-describedby");
  });

  it("supports ios and web error log sources in filter options and localized rows", async () => {
    const user = userEvent.setup();
    useAdminErrorLogsMock.mockReturnValue({
      data: {
        items: [
          {
            id: "err-ios",
            level: "info",
            source: "ios",
            message: "iOS 意见反馈",
            stack_trace: null,
            request_id: "req-ios",
            path: "ios://feedback",
            method: null,
            status_code: null,
            user_id: "user-1",
            ip_address: "127.0.0.1",
            user_agent: "BlackBox-iOS",
            context: { kind: "user-feedback" },
            created_at: "2026-03-18T01:02:03Z",
          },
          {
            id: "err-web",
            level: "error",
            source: "web",
            message: "React render crash",
            stack_trace: null,
            request_id: "req-web",
            path: "/admin/errors",
            method: null,
            status_code: null,
            user_id: "user-1",
            ip_address: "127.0.0.1",
            user_agent: "Vitest",
            context: null,
            created_at: "2026-03-18T01:02:04Z",
          },
        ],
        total: 2,
        page: 1,
        per_page: 20,
      },
      loading: false,
      error: null,
      refetch: refetchErrorLogsMock,
    });

    render(<AdminErrorLogsPage />);

    const table = screen.getByRole("table");
    expect(within(table).getByText("admin.errorTable.sourceIos")).toBeInTheDocument();
    expect(within(table).getByText("admin.errorTable.sourceWeb")).toBeInTheDocument();

    const sourceSelect = screen.getByRole("combobox", { name: "admin.errorTable.allSources" });
    await user.click(sourceSelect);
    expect(await screen.findByRole("option", { name: "admin.errorTable.sourceBackend" })).toBeInTheDocument();
    expect(await screen.findByRole("option", { name: "admin.errorTable.sourceIos" })).toBeInTheDocument();
    expect(await screen.findByRole("option", { name: "admin.errorTable.sourceWeb" })).toBeInTheDocument();
    expect(await screen.findByRole("option", { name: "admin.errorTable.sourceFrontend" })).toBeInTheDocument();
  });

  it("validates error-log user_id and status_code filters and deletes a single entry from detail inspector", async () => {
    const user = userEvent.setup();
    render(<AdminErrorLogsPage />);

    const userIdInput = screen.getByRole("textbox", { name: "admin.errorTable.userIdFilter" });
    await user.type(userIdInput, "not-uuid");
    expect(screen.getByText("admin.errorTable.invalidUserId")).toBeInTheDocument();
    expect(userIdInput).toHaveAttribute("aria-invalid", "true");

    const statusInput = screen.getByRole("spinbutton", { name: "admin.errorTable.statusCodeFilter" });
    fireEvent.change(statusInput, { target: { value: "999" } });
    expect(screen.getByText("admin.errorTable.invalidStatusCode")).toBeInTheDocument();
    expect(statusInput).toHaveAttribute("aria-invalid", "true");

    expect(screen.getByRole("textbox", { name: "admin.errorTable.searchQuery" })).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "admin.errorTable.requestIdFilter" })).toBeInTheDocument();

    await user.click(within(screen.getByRole("table")).getByRole("button", { name: "admin.errorTable.viewDetail" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByRole("button", { name: "admin.errorTable.copyJson" })).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: "admin.errorTable.copyRequestId" })).toBeInTheDocument();
    expect(within(dialog).getByText("admin.errorTable.rawJson")).toBeInTheDocument();

    await user.click(within(dialog).getByRole("button", { name: "admin.errorTable.deleteSingle" }));
    const confirmDialog = await screen.findByRole("alertdialog");
    expect(deleteErrorLogMock).not.toHaveBeenCalled();
    await user.click(within(confirmDialog).getByRole("button", { name: "common.delete" }));

    await waitFor(() => {
      expect(deleteErrorLogMock).toHaveBeenCalledWith("err-1");
    });
    expect(toastSuccessMock).toHaveBeenCalledWith("admin.errorTable.deletedSingle");
  });

  it("validates audit-log date range and exposes target_type and target_id filters", () => {
    render(<AdminLogsPage />);

    expect(screen.getByRole("textbox", { name: "admin.logTable.targetTypeFilter" })).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "admin.logTable.targetIdFilter" })).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("admin.logTable.fromDate"), { target: { value: "2026-03-20" } });
    fireEvent.change(screen.getByLabelText("admin.logTable.toDate"), { target: { value: "2026-03-10" } });
    expect(screen.getByRole("alert")).toHaveTextContent("admin.logTable.invalidDateRange");
  });

  it("syncs error-log filters from external URL changes instead of reverting via router.replace", async () => {
    navMocks.pathname = "/admin/errors";
    navMocks.searchParams = new URLSearchParams("level=error&q=timeout");
    const { rerender } = render(<AdminErrorLogsPage />);

    expect(useAdminErrorLogsMock).toHaveBeenLastCalledWith(
      expect.objectContaining({
        level: "error",
        q: "timeout",
      }),
    );
    expect(navMocks.replace).not.toHaveBeenCalled();

    navMocks.searchParams = new URLSearchParams("");
    rerender(<AdminErrorLogsPage />);

    await waitFor(() => {
      expect(useAdminErrorLogsMock).toHaveBeenLastCalledWith(
        expect.objectContaining({
          level: undefined,
          q: undefined,
          page: 1,
        }),
      );
    });
    expect(navMocks.replace).not.toHaveBeenCalled();
  });

  it("syncs audit-log filters from external URL changes instead of reverting via router.replace", async () => {
    navMocks.pathname = "/admin/logs";
    navMocks.searchParams = new URLSearchParams("target_type=user&target_id=user-1");
    const { rerender } = render(<AdminLogsPage />);

    expect(useAdminAuditLogsMock).toHaveBeenLastCalledWith(
      expect.objectContaining({
        target_type: "user",
        target_id: "user-1",
      }),
    );
    expect(navMocks.replace).not.toHaveBeenCalled();

    navMocks.searchParams = new URLSearchParams("");
    rerender(<AdminLogsPage />);

    await waitFor(() => {
      expect(useAdminAuditLogsMock).toHaveBeenLastCalledWith(
        expect.objectContaining({
          target_type: undefined,
          target_id: undefined,
          page: 1,
        }),
      );
    });
    expect(navMocks.replace).not.toHaveBeenCalled();
  });
});
