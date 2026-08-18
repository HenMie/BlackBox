"use client";

import { useMemo } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { Users, MessageSquare, Activity, Shield, ArrowRight, AlertTriangle, Clock } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { StaggerContainer, StaggerItem, CountUpNumber } from "@/components/motion";
import { useAdminStats, useAdminAuditLogs, type AdminAuditLog } from "@/hooks/use-admin";
import { useAdminErrorStats } from "@/hooks/use-admin-error-logs";
import {
  formatAuditActionLabel,
  formatAuditTarget,
  formatTaskTypeLabel,
  type AuditDisplayOptions,
} from "@/lib/admin-audit-log";

const STAT_CARDS = [
  { key: "totalUsers", icon: Users },
  { key: "activeUsers", icon: Activity },
  { key: "disabledUsers", icon: Users },
  { key: "adminUsers", icon: Shield },
  { key: "totalConversations", icon: MessageSquare },
  { key: "totalMessages", icon: MessageSquare },
] as const;

const STAT_FIELD_MAP: Record<string, string> = {
  totalUsers: "total_users",
  activeUsers: "active_users",
  disabledUsers: "disabled_users",
  adminUsers: "admin_users",
  totalConversations: "total_conversations",
  totalMessages: "total_messages",
};

export default function AdminDashboardPage() {
  const t = useTranslations("admin");
  const tLog = useTranslations("admin.logTable");
  const tErr = useTranslations("admin.errorTable");
  const tTask = useTranslations("settings.taskTypes");
  const { data: stats, loading: statsLoading } = useAdminStats();
  const { data: errorStats, loading: errorStatsLoading } = useAdminErrorStats();
  const actionMessages = tLog.raw("actions") as Record<string, unknown>;
  const { data: logsData, loading: logsLoading } = useAdminAuditLogs({ page: 1, per_page: 8 });

  const auditOptions = useMemo<AuditDisplayOptions>(
    () => ({
      labels: {
        targetModelPreset: tLog("friendly.targetModelPreset"),
        targetModelTaskDefault: tLog("friendly.targetModelTaskDefault"),
        targetUser: tLog("friendly.targetUser"),
        targetGeneric: tLog("friendly.targetGeneric"),
        role: tLog("friendly.fields.role"),
        status: tLog("friendly.fields.status"),
        name: tLog("friendly.fields.name"),
        provider: tLog("friendly.fields.provider"),
        model: tLog("friendly.fields.model"),
        baseUrl: tLog("friendly.fields.baseUrl"),
        type: tLog("friendly.fields.type"),
        apiKey: tLog("friendly.fields.apiKey"),
        taskType: tLog("friendly.fields.taskType"),
        publicRegistration: tLog("friendly.fields.publicRegistration"),
        updated: tLog("friendly.updated"),
        unknown: tLog("friendly.unknown"),
      },
      joiner: " · ",
      mapTaskType: (value) => formatTaskTypeLabel(value, tTask),
    }),
    [tLog, tTask],
  );

  return (
    <div className="mx-auto max-w-6xl space-y-5 px-4 py-5 md:px-6 md:py-6">
      <section className="paper-panel paper-shell rounded-[1.75rem] border-transparent bg-paper/80 px-5 py-6 shadow-none">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="space-y-2">
            <p className="text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">
              管理总览
            </p>
            <h1 className="text-2xl font-semibold tracking-[0.01em]">{t("dashboard")}</h1>
            <p className="max-w-2xl text-sm leading-6 text-muted-foreground">
              先看今天的波动，再顺着最近活动往下翻，像翻一本按时间整理好的后台工作簿。
            </p>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:w-[24rem]">
            <Link href="/admin/errors" className="paper-note rounded-[1.3rem] border-transparent px-4 py-3 transition-colors hover:bg-paper-strong/90">
              <p className="text-xs text-muted-foreground">{t("errorLogs")}</p>
              <div className="mt-2 flex items-center justify-between gap-3">
                {errorStatsLoading ? <Skeleton className="h-6 w-16" /> : <span className="text-lg font-semibold tabular-nums">{errorStats?.last_24h ?? 0}</span>}
                <AlertTriangle className="size-4 text-primary" />
              </div>
              <p className="mt-2 text-xs text-muted-foreground">{tErr("last24h")}</p>
            </Link>
            <Link href="/admin/logs" className="paper-note rounded-[1.3rem] border-transparent px-4 py-3 transition-colors hover:bg-paper-strong/90">
              <p className="text-xs text-muted-foreground">{t("auditLogs")}</p>
              <div className="mt-2 flex items-center justify-between gap-3">
                <span className="text-lg font-semibold tabular-nums">{logsData?.items.length ?? 0}</span>
                <Clock className="size-4 text-primary" />
              </div>
              <p className="mt-2 text-xs text-muted-foreground">{t("recentActivity")}</p>
            </Link>
          </div>
        </div>
      </section>

      <section className="grid gap-3 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,0.9fr)]">
        <div className="paper-note rounded-[1.5rem] border-transparent px-4 py-4">
          <p className="text-sm font-medium text-foreground">今日收束顺序</p>
          <p className="mt-2 text-sm leading-6 text-muted-foreground">
            先看用户与活跃度，再核对错误和操作记录；如果某项数字跳动，下面的最近活动会给出上下文。
          </p>
        </div>
        <div className="paper-note rounded-[1.5rem] border-transparent px-4 py-4">
          <p className="text-sm font-medium text-foreground">本页适合做什么</p>
          <p className="mt-2 text-sm leading-6 text-muted-foreground">
            适合用来判断是否需要继续打开用户、日志或模型方案页，不必在每一页之间来回猜测。
          </p>
        </div>
      </section>

      <StaggerContainer className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        {STAT_CARDS.map(({ key, icon: Icon }) => (
          <StaggerItem key={key}>
            <Card className="rounded-[1.6rem] border-paper-border/25 bg-paper/76 shadow-none">
              <CardContent className="px-4 py-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-[11px] text-muted-foreground">{t(`stats.${key}` as Parameters<typeof t>[0])}</p>
                    <div className="mt-2">
                      {statsLoading ? (
                        <Skeleton className="h-7 w-12" />
                      ) : (
                        <CountUpNumber
                          value={stats ? (stats as unknown as Record<string, number>)[STAT_FIELD_MAP[key]] ?? 0 : 0}
                          className="text-2xl font-semibold tabular-nums"
                        />
                      )}
                    </div>
                  </div>
                  <div className="flex h-10 w-10 items-center justify-center rounded-[1rem] bg-gold-soft/80 text-primary">
                    <Icon className="size-4" />
                  </div>
                </div>
              </CardContent>
            </Card>
          </StaggerItem>
        ))}
      </StaggerContainer>

      <Card className="rounded-[1.75rem] border-paper-border/25 bg-paper/80 shadow-none">
        <CardHeader className="flex-row items-center justify-between gap-3 border-b border-paper-border/40 px-5 pb-4">
          <CardTitle className="flex items-center gap-2 text-base">
            <Clock className="size-4 text-primary" />
            {t("recentActivity")}
          </CardTitle>
          <Button asChild variant="ghost" size="sm" className="gap-1 rounded-full text-xs">
            <Link href="/admin/logs">
              {t("viewAllLogs")}
              <ArrowRight className="size-3.5" />
            </Link>
          </Button>
        </CardHeader>
        <CardContent className="px-5 py-4">
          {logsLoading ? (
            <div className="space-y-3">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : !logsData?.items.length ? (
            <p className="py-10 text-center text-sm text-muted-foreground">{tLog("noLogs")}</p>
          ) : (
            <div className="space-y-3">
              {logsData.items.map((log: AdminAuditLog) => (
                <div key={log.id} className="paper-note flex items-start gap-3 rounded-[1.3rem] border-transparent px-4 py-3">
                  <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-[1rem] bg-gold-soft/80 text-primary">
                    <Activity className="size-4" />
                  </div>
                  <div className="min-w-0 flex-1 space-y-1">
                    <p className="text-sm font-medium">{formatAuditActionLabel(log.action, actionMessages)}</p>
                    <p className="text-xs leading-6 text-muted-foreground">{formatAuditTarget(log, auditOptions)}</p>
                  </div>
                  <span className="shrink-0 rounded-full bg-paper-muted/55 px-2.5 py-1 text-[11px] text-muted-foreground">
                    {new Date(log.created_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
