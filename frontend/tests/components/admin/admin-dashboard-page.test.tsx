import type { ReactNode } from "react";
import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AdminDashboardPage from "@/app/admin/page";

const useAdminStatsMock = vi.fn();
const useAdminErrorStatsMock = vi.fn();
const useAdminAuditLogsMock = vi.fn();
const formatAuditActionLabelMock = vi.fn();
const formatAuditTargetMock = vi.fn();

vi.mock("next-intl", () => ({
  useTranslations: (ns: string) => {
    const translator = ((key: string) => `${ns}.${key}`) as ((key: string) => string) & {
      raw: (key: string) => Record<string, string>;
    };
    translator.raw = () => ({ "user.create": "创建用户" });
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
    });
    useAdminErrorStatsMock.mockReturnValue({
      data: { total: 4, by_level: {}, last_24h: 2 },
      loading: false,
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
      },
      loading: false,
    });
    formatAuditActionLabelMock.mockReturnValue("创建用户");
    formatAuditTargetMock.mockReturnValue("用户 Alice");
  });

  it("renders admin summary metrics and recent activity links without instructional callouts", () => {
    render(<AdminDashboardPage />);

    expect(screen.getByRole("heading", { name: "admin.dashboard" })).toBeInTheDocument();
    expect(screen.getByText("12")).toBeInTheDocument();
    expect(screen.getByText("9")).toBeInTheDocument();
    expect(screen.getAllByText("2").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("admin.errorTable.last24h")).toBeInTheDocument();
    expect(screen.getByText("创建用户")).toBeInTheDocument();
    expect(screen.getByText("用户 Alice")).toBeInTheDocument();
    expect(screen.queryByText("今日收束顺序")).not.toBeInTheDocument();
    expect(screen.queryByText("本页适合做什么")).not.toBeInTheDocument();

    expect(screen.getByRole("link", { name: /admin.errorLogs/i })).toHaveAttribute("href", "/admin/errors");
    expect(screen.getByRole("link", { name: /admin.viewAllLogs/i })).toHaveAttribute("href", "/admin/logs");
  });
});
