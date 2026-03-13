"use client";

import { useMemo } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { Users, MessageSquare, Activity, Shield, Clock, ArrowRight, AlertTriangle } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { StaggerContainer, StaggerItem, MOTION_DURATION, fadeVariants, CountUpNumber } from "@/components/motion";
import { AnimatePresence, motion } from "framer-motion";
import { useAdminStats, useAdminAuditLogs, type AdminAuditLog } from "@/hooks/use-admin";
import { useAdminErrorStats } from "@/hooks/use-admin-error-logs";
import {
  formatAuditActionLabel,
  formatAuditTarget,
  type AuditDisplayOptions,
} from "@/lib/admin-audit-log";

const STAT_CARDS = [
  { key: "totalUsers", icon: Users, color: "text-blue-500" },
  { key: "activeUsers", icon: Activity, color: "text-green-500" },
  { key: "disabledUsers", icon: Users, color: "text-red-500" },
  { key: "adminUsers", icon: Shield, color: "text-amber-500" },
  { key: "totalConversations", icon: MessageSquare, color: "text-violet-500" },
  { key: "totalMessages", icon: MessageSquare, color: "text-cyan-500" },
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
  const { data: logsData, loading: logsLoading } = useAdminAuditLogs({
    page: 1,
    per_page: 8,
  });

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
      mapTaskType: (value) => tTask(value),
    }),
    [tLog, tTask],
  );

  return (
    <div className="mx-auto max-w-6xl space-y-6 p-4 md:p-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t("dashboard")}</h1>
      </div>

      <StaggerContainer className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-6">
        {STAT_CARDS.map(({ key, icon: Icon, color }) => (
          <StaggerItem key={key}>
          <Card className="border-border/50 bg-card/50 backdrop-blur-sm hover-lift">
            <CardContent className="p-4">
              <div className="flex items-center gap-3">
                <div className={`flex h-9 w-9 items-center justify-center rounded-lg bg-muted/50 ${color}`}>
                  <Icon className="size-4" />
                </div>
                <div className="min-w-0">
                  {statsLoading ? (
                    <Skeleton className="h-7 w-12" />
                  ) : (
                    <CountUpNumber
                      value={stats
                        ? (stats as unknown as Record<string, number>)[STAT_FIELD_MAP[key]] ?? 0
                        : 0}
                      className="text-xl font-bold tabular-nums"
                    />
                  )}
                  <p className="truncate text-xs text-muted-foreground">
                    {t(`stats.${key}` as Parameters<typeof t>[0])}
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>
          </StaggerItem>
        ))}
      </StaggerContainer>
      <Card className="border-border/50 bg-card/50 backdrop-blur-sm">
        <CardContent className="p-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-red-500/10 text-red-500">
                <AlertTriangle className="size-4" />
              </div>
              <div>
                {errorStatsLoading ? (
                  <Skeleton className="h-7 w-16" />
                ) : (
                  <CountUpNumber
                    value={errorStats?.last_24h ?? 0}
                    className="text-xl font-bold tabular-nums"
                  />
                )}
                <p className="text-xs text-muted-foreground">{tErr("last24h")}</p>
              </div>
            </div>
            <Button
              asChild
              variant="ghost"
              size="sm"
              className="h-8 gap-1.5 px-2 text-xs text-muted-foreground hover:text-foreground"
            >
              <Link href="/admin/errors">
                {t("errorLogs")}
                <ArrowRight className="size-3.5" />
              </Link>
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card className="border-border/50 bg-card/50 backdrop-blur-sm">
        <CardHeader className="flex-row items-center justify-between gap-2 pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <Clock className="size-4 text-muted-foreground" />
            {t("recentActivity")}
          </CardTitle>
          <Button
            asChild
            variant="ghost"
            size="sm"
            className="h-8 gap-1.5 px-2 text-xs text-muted-foreground hover:text-foreground"
          >
            <Link href="/admin/logs">
              {t("viewAllLogs")}
              <ArrowRight className="size-3.5" />
            </Link>
          </Button>
        </CardHeader>
        <CardContent>
          <AnimatePresence mode="wait">
          {logsLoading ? (
            <motion.div key="skeleton" variants={fadeVariants} initial="initial" animate="animate" exit="exit" transition={{ duration: MOTION_DURATION.fast }} className="space-y-3">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-10 w-full" />
              ))}
            </motion.div>
          ) : !logsData?.items.length ? (
            <motion.div key="empty" variants={fadeVariants} initial="initial" animate="animate" exit="exit" transition={{ duration: MOTION_DURATION.fast }}>
            <p className="py-8 text-center text-sm text-muted-foreground">{tLog("noLogs")}</p>
            </motion.div>
          ) : (
            <motion.div key="content" variants={fadeVariants} initial="initial" animate="animate" exit="exit" transition={{ duration: MOTION_DURATION.fast }} className="space-y-2">
              {logsData.items.map((log: AdminAuditLog) => (
                <div
                  key={log.id}
                  className="flex items-center gap-3 rounded-lg bg-muted/30 px-3 py-2 transition-all hover:bg-muted/50 hover-scale"
                >
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary/10">
                    <Activity className="size-3.5 text-primary" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">
                      {formatAuditActionLabel(log.action, actionMessages)}
                    </p>
                    <p className="truncate text-xs text-muted-foreground">
                      {formatAuditTarget(log, auditOptions)}
                    </p>
                  </div>
                  <span className="shrink-0 text-xs text-muted-foreground">
                    {new Date(log.created_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </motion.div>
          )}
          </AnimatePresence>
        </CardContent>
      </Card>
    </div>
  );
}
