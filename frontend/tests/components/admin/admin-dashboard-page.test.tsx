import type { ReactNode } from "react";
import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AdminDashboardPage from "@/app/admin/page";

const useAdminStatsMock = vi.fn();
const useAdminErrorStatsMock = vi.fn();
const useAdminAuditLogsMock = vi.fn();
const useAdminHindsightConfigMock = vi.fn();
const useAdminModelProvidersMock = vi.fn();
const formatAuditActionLabelMock = vi.fn();
const formatAuditTargetMock = vi.fn();

vi.mock("next-intl", () => ({
  useLocale: () => "zh-CN",
  useTranslations: (ns: string) => {
    const translator = ((key: string, values?: Record<string, unknown>) =>
      values ? `${ns}.${key}:${JSON.stringify(values)}` : `${ns}.${key}`) as ((
      key: string,
      values?: Record<string, unknown>,
    ) => string) & {
      raw: (key: string) => Record<string, string>;
    };
    translator.raw = () => ({ user_create: "创建用户" });
    return translator;
  },
}));

vi.mock("@/hooks/use-admin", () => ({
  useAdminStats: () => useAdminStatsMock(),
  useAdminAuditLogs: (...args: unknown[]) => useAdminAuditLogsMock(...args),
}));

vi.mock("@/hooks/use-admin-error-logs", () => ({
  useAdminErrorStats: () => useAdminErrorStatsMock(),
}));

vi.mock("@/hooks/use-admin-hindsight-config", () => ({
  useAdminHindsightConfig: () => useAdminHindsightConfigMock(),
}));

vi.mock("@/hooks/use-admin-model-providers", () => ({
  useAdminModelProviders: () => useAdminModelProvidersMock(),
}));

vi.mock("@/components/motion", () => ({
  StaggerContainer: ({ children, className }: { children: ReactNode; className?: string }) => (
    <div className={className}>{children}</div>
  ),
  StaggerItem: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  MOTION_DURATION: { fast: 0 },
  fadeVariants: {},
  CountUpNumber: ({ value, className }: { value: number; className?: string }) => (
    <span className={className}>{value}</span>
  ),
}));

vi.mock("framer-motion", () => ({
  AnimatePresence: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  motion: {
    div: ({ children, className }: { children: ReactNode; className?: string }) => (
      <div className={className}>{children}</div>
    ),
  },
}));

vi.mock("@/lib/admin-audit-log", () => ({
  formatAuditActionLabel: (...args: unknown[]) => formatAuditActionLabelMock(...args),
  formatAuditTarget: (...args: unknown[]) => formatAuditTargetMock(...args),
  formatTaskTypeLabel: (value: string) => value,
}));

describe("AdminDashboardPage", () => {
  beforeEach(() => {
    useAdminStatsMock.mockReturnValue({
      data: {
        total_users: 12,
        active_users: 9,
        disabled_users: 3,
        admin_users: 2,
        total_conversations: 44,
        total_messages: 188,
      },
      loading: false,
      error: null,
      refetch: vi.fn(),
    });
    useAdminErrorStatsMock.mockReturnValue({
      data: { total: 4, by_level: {}, last_24h: 2 },
      loading: false,
      error: null,
      refetch: vi.fn(),
    });
    useAdminAuditLogsMock.mockReturnValue({
      data: {
        items: [
          {
            id: "log-1",
            action: "user.create",
            created_at: "2026-03-18T01:02:03Z",
          },
        ],
        total: 42,
        page: 1,
        per_page: 8,
      },
      loading: false,
      error: null,
      refetch: vi.fn(),
    });
    useAdminHindsightConfigMock.mockReturnValue({
      config: {
        runtime_status: "healthy",
        llm: { model: "gpt-4o-mini" },
      },
      loading: false,
      error: "",
      refresh: vi.fn(),
    });
    useAdminModelProvidersMock.mockReturnValue({
      providers: [
        { id: "p-1", is_enabled: true, is_valid: true },
        { id: "p-2", is_enabled: false, is_valid: false },
      ],
      loading: false,
      error: null,
      refresh: vi.fn(),
    });
    formatAuditActionLabelMock.mockReturnValue("创建用户");
    formatAuditTargetMock.mockReturnValue("用户 Alice");
  });

  it("renders admin summary metrics, total audit count, provider & hindsight health, and links", () => {
    render(<AdminDashboardPage />);

    expect(screen.getByRole("heading", { name: "admin.dashboard" })).toBeInTheDocument();
    expect(screen.getByText("12")).toBeInTheDocument();
    expect(screen.getByText("9")).toBeInTheDocument();
    expect(screen.getByText("42")).toBeInTheDocument();
    expect(screen.getByText("admin.errorTable.last24h")).toBeInTheDocument();
    expect(screen.getByText("admin.modelPresets.hindsightHealthy")).toBeInTheDocument();
    expect(screen.getByText("创建用户")).toBeInTheDocument();
    expect(screen.getByText("用户 Alice")).toBeInTheDocument();

    expect(screen.getByRole("link", { name: /admin.errorLogs/i })).toHaveAttribute(
      "href",
      "/admin/errors",
    );
    expect(screen.getByRole("link", { name: /admin.viewAllLogs/i })).toHaveAttribute(
      "href",
      "/admin/logs",
    );
  });

  it("displays an inline retry alert when dashboard data fails to load", () => {
    useAdminStatsMock.mockReturnValue({
      data: null,
      loading: false,
      error: "stats backend unavailable",
      refetch: vi.fn(),
    });

    render(<AdminDashboardPage />);

    expect(screen.getByRole("alert")).toHaveTextContent("stats backend unavailable");
    expect(screen.getByRole("button", { name: "common.retry" })).toBeInTheDocument();
  });

  it("treats ok and ready Hindsight statuses as healthy in parity with HindsightEnvironmentSection", () => {
    for (const status of ["ok", "ready", "OK"]) {
      useAdminHindsightConfigMock.mockReturnValue({
        config: {
          runtime_status: status,
          llm: { model: "gpt-4o-mini" },
        },
        loading: false,
        error: "",
        refresh: vi.fn(),
      });

      const { unmount } = render(<AdminDashboardPage />);
      expect(screen.getByText("admin.modelPresets.hindsightHealthy")).toBeInTheDocument();
      unmount();
    }

    useAdminHindsightConfigMock.mockReturnValue({
      config: {
        runtime_status: "degraded",
        llm: { model: "gpt-4o-mini" },
      },
      loading: false,
      error: "",
      refresh: vi.fn(),
    });

    const { unmount } = render(<AdminDashboardPage />);
    expect(screen.queryByText("admin.modelPresets.hindsightHealthy")).not.toBeInTheDocument();
    expect(screen.getByText("degraded")).toBeInTheDocument();
    unmount();

    useAdminHindsightConfigMock.mockReturnValue({
      config: {
        runtime_status: "   ",
        llm: { model: "gpt-4o-mini" },
      },
      loading: false,
      error: "",
      refresh: vi.fn(),
    });

    render(<AdminDashboardPage />);
    expect(screen.getByText("admin.logTable.friendly.unknown")).toBeInTheDocument();
  });
});
