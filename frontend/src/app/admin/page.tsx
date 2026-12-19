"use client";

import { useMemo } from "react";
import Link from "next/link";
import { useLocale, useTranslations } from "next-intl";
import {
  Users,
  MessageSquare,
  Activity,
  Shield,
  ArrowRight,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Bot,
  Brain,
  Gauge,
  RefreshCw,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { StaggerContainer, StaggerItem, CountUpNumber } from "@/components/motion";
import {
  useAdminStats,
  useAdminAuditLogs,
  useAdminUsageSummary,
  type AdminAuditLog,
  type AdminPipelineQueueCounts,
} from "@/hooks/use-admin";
import { useAdminErrorStats } from "@/hooks/use-admin-error-logs";
import { useAdminHindsightConfig } from "@/hooks/use-admin-hindsight-config";
import { useAdminModelProviders } from "@/hooks/use-admin-model-providers";
import {
  formatAuditActionLabel,
  formatAuditTarget,
  formatTaskTypeLabel,
  type AuditDisplayOptions,
} from "@/lib/admin-audit-log";
import { isHindsightHealthy } from "@/lib/hindsight-health";

const STAT_CARDS = [
  { key: "totalUsers", icon: Users, href: "/admin/users" },
  { key: "activeUsers", icon: Activity, href: "/admin/users?status=active" },
  { key: "disabledUsers", icon: Users, href: "/admin/users?status=disabled" },
  { key: "adminUsers", icon: Shield, href: "/admin/users?role=admin" },
  { key: "totalConversations", icon: MessageSquare, href: "/admin/logs" },
  { key: "totalMessages", icon: MessageSquare, href: "/admin/errors" },
] as const;

const PIPELINE_QUEUES = [
  { key: "async_jobs", labelKey: "queueAsyncJobs" },
  { key: "social_generation_tasks", labelKey: "queueSocialTasks" },
  { key: "bark_notification_deliveries", labelKey: "queueBarkDeliveries" },
  { key: "social_memory_jobs", labelKey: "queueSocialMemory" },
] as const;

function resolveQueueHealth(counts: AdminPipelineQueueCounts): "healthy" | "active" | "attention" {
  if (counts.failed > 0) return "attention";
  if (counts.pending > 0 || counts.running > 0) return "active";
  return "healthy";
}

const STAT_FIELD_MAP: Record<string, string> = {
  totalUsers: "total_users",
  activeUsers: "active_users",
  disabledUsers: "disabled_users",
  adminUsers: "admin_users",
  totalConversations: "total_conversations",
  totalMessages: "total_messages",
};

export default function AdminDashboardPage() {
  const locale = useLocale();
  const t = useTranslations("admin");
  const tc = useTranslations("common");
  const tUsage = useTranslations("admin.usage");
  const tLog = useTranslations("admin.logTable");
  const tErr = useTranslations("admin.errorTable");
  const tPreset = useTranslations("admin.modelPresets");
  const tTask = useTranslations("settings.taskTypes");

  const {
    data: stats,
    loading: statsLoading,
    error: statsError,
    refetch: refetchStats,
  } = useAdminStats();
  const {
    data: usageSummary,
    loading: usageLoading,
    error: usageError,
    refetch: refetchUsage,
  } = useAdminUsageSummary();
  const {
    data: errorStats,
    loading: errorStatsLoading,
    error: errorStatsError,
    refetch: refetchErrorStats,
  } = useAdminErrorStats();
  const {
    data: logsData,
    loading: logsLoading,
    error: logsError,
    refetch: refetchLogs,
  } = useAdminAuditLogs({ page: 1, per_page: 8 });
  const {
    config: hindsightConfig,
    loading: hindsightLoading,
    error: hindsightError,
    refresh: refreshHindsight,
  } = useAdminHindsightConfig();
  const {
    providers,
    loading: providersLoading,
    error: providersError,
    refresh: refreshProviders,
  } = useAdminModelProviders();

  const actionMessages = tLog.raw("actions") as Record<string, unknown>;

  const enabledProviders = useMemo(
    () => providers.filter((provider) => provider.is_enabled).length,
    [providers],
  );
  const validProviders = useMemo(
    () => providers.filter((provider) => provider.is_enabled && provider.is_valid).length,
    [providers],
  );

  const dashboardErrors = [
    statsError,
    usageError,
    errorStatsError,
    logsError,
    hindsightError,
    providersError,
  ].filter(Boolean) as string[];

  const handleRetryAll = () => {
    if (statsError) void refetchStats();
    if (usageError) void refetchUsage();
    if (errorStatsError) void refetchErrorStats();
    if (logsError) void refetchLogs();
    if (hindsightError) void refreshHindsight();
    if (providersError) void refreshProviders();
  };

  const auditOptions = useMemo<AuditDisplayOptions>(
    () => ({
      labels: {
        targetModelProvider: tLog("friendly.targetModelProvider"),
        targetModelPreset: tLog("friendly.targetModelPreset"),
        targetModelTaskDefault: tLog("friendly.targetModelTaskDefault"),
        targetErrorLog: tLog("friendly.targetErrorLog"),
        targetUser: tLog("friendly.targetUser"),
        targetGeneric: tLog("friendly.targetGeneric"),
        role: tLog("friendly.fields.role"),
        status: tLog("friendly.fields.status"),
        name: tLog("friendly.fields.name"),
        provider: tLog("friendly.fields.provider"),
        adapter: tLog("friendly.fields.adapter"),
        model: tLog("friendly.fields.model"),
        baseUrl: tLog("friendly.fields.baseUrl"),
        type: tLog("friendly.fields.type"),
        apiKey: tLog("friendly.fields.apiKey"),
        taskType: tLog("friendly.fields.taskType"),
        publicRegistration: tLog("friendly.fields.publicRegistration"),
        catalogSyncInterval: tLog("friendly.fields.catalogSyncInterval"),
        updated: tLog("friendly.updated"),
        unknown: tLog("friendly.unknown"),
      },
      joiner: " · ",
      mapTaskType: (value) => formatTaskTypeLabel(value, tTask),
    }),
    [tLog, tTask],
  );

  const hindsightHealthy = isHindsightHealthy(hindsightConfig?.runtime_status);

  return (
    <div className="mx-auto max-w-6xl space-y-5 px-4 py-5 md:px-6 md:py-6">
      <section className="paper-panel paper-shell rounded-[1.75rem] border-transparent bg-paper/80 px-5 py-5 shadow-none">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <h1 className="text-2xl font-semibold tracking-[0.01em]">{t("dashboard")}</h1>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Link
              href="/admin/errors"
              className="paper-note rounded-[1.3rem] border-transparent px-4 py-3 transition-colors hover:bg-paper-strong/90"
            >
              <p className="text-xs text-muted-foreground">{t("errorLogs")}</p>
              <div className="mt-2 flex items-center justify-between gap-3">
                {errorStatsLoading ? (
                  <Skeleton className="h-6 w-14" />
                ) : (
                  <span className="text-lg font-semibold tabular-nums">
                    {errorStats?.last_24h ?? 0}
                  </span>
                )}
                <AlertTriangle className="size-4 text-primary" aria-hidden="true" />
              </div>
              <p className="mt-2 text-xs text-muted-foreground">{tErr("last24h")}</p>
            </Link>

            <Link
              href="/admin/logs"
              className="paper-note rounded-[1.3rem] border-transparent px-4 py-3 transition-colors hover:bg-paper-strong/90"
            >
              <p className="text-xs text-muted-foreground">{t("auditLogs")}</p>
              <div className="mt-2 flex items-center justify-between gap-3">
                {logsLoading ? (
                  <Skeleton className="h-6 w-14" />
                ) : (
                  <span className="text-lg font-semibold tabular-nums">
                    {logsData?.total ?? 0}
                  </span>
                )}
                <Clock className="size-4 text-primary" aria-hidden="true" />
              </div>
              <p className="mt-2 text-xs text-muted-foreground">{t("recentActivity")}</p>
            </Link>

            <Link
              href="/admin/model-presets"
              className="paper-note rounded-[1.3rem] border-transparent px-4 py-3 transition-colors hover:bg-paper-strong/90"
            >
              <p className="text-xs text-muted-foreground">{t("activeProviders")}</p>
              <div className="mt-2 flex items-center justify-between gap-3">
                {providersLoading ? (
                  <Skeleton className="h-6 w-14" />
                ) : (
                  <span className="text-lg font-semibold tabular-nums">{validProviders}</span>
                )}
                <Bot className="size-4 text-primary" aria-hidden="true" />
              </div>
              <p className="mt-2 text-xs text-muted-foreground">
                {t("activeProvidersDetail", {
                  enabled: enabledProviders,
                  total: providers.length,
                })}
              </p>
            </Link>

            <Link
              href="/admin/model-presets"
              className="paper-note rounded-[1.3rem] border-transparent px-4 py-3 transition-colors hover:bg-paper-strong/90"
            >
              <p className="text-xs text-muted-foreground">{t("hindsightStatus")}</p>
              <div className="mt-2 flex items-center justify-between gap-3">
                {hindsightLoading ? (
                  <Skeleton className="h-6 w-20" />
                ) : (
                  <span className="inline-flex items-center gap-1.5 text-sm font-semibold">
                    {hindsightHealthy ? (
                      <CheckCircle2 className="size-4 shrink-0 text-moss" aria-hidden="true" />
                    ) : (
                      <AlertTriangle className="size-4 shrink-0 text-destructive" aria-hidden="true" />
                    )}
                    {hindsightHealthy
                      ? tPreset("hindsightHealthy")
                      : hindsightConfig?.runtime_status?.trim() ||
                        tLog("friendly.unknown")}
                  </span>
                )}
                <Brain className="size-4 text-primary" aria-hidden="true" />
              </div>
              <p className="mt-2 truncate text-xs text-muted-foreground">
                {hindsightConfig?.llm.model ?? tPreset("hindsightTitle")}
              </p>
            </Link>
          </div>
        </div>
      </section>

      {dashboardErrors.length > 0 ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-[1.25rem] border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
        >
          <div className="space-y-0.5">
            <p className="font-medium">{t("loadErrorTitle")}</p>
            <p className="text-xs">{dashboardErrors[0]}</p>
          </div>
          <Button variant="outline" size="sm" onClick={handleRetryAll} className="gap-1.5">
            <RefreshCw className="size-3.5" aria-hidden="true" />
            {tc("retry")}
          </Button>
        </div>
      ) : null}

      <StaggerContainer className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        {STAT_CARDS.map(({ key, icon: Icon, href }) => (
          <StaggerItem key={key}>
            <Link
              href={href}
              className="group block rounded-[1.6rem] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
            >
              <Card className="h-full rounded-[1.6rem] border-paper-border/25 bg-paper/76 shadow-none transition-colors group-hover:border-primary/30 group-hover:bg-paper-strong">
                <CardContent className="px-4 py-4">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="text-[11px] text-muted-foreground">
                        {t(`stats.${key}` as Parameters<typeof t>[0])}
                      </p>
                      <div className="mt-2">
                        {statsLoading ? (
                          <Skeleton className="h-7 w-12" />
                        ) : (
                          <CountUpNumber
                            value={
                              stats
                                ? (stats as unknown as Record<string, number>)[STAT_FIELD_MAP[key]] ??
                                  0
                                : 0
                            }
                            className="text-2xl font-semibold tabular-nums"
                          />
                        )}
                      </div>
                    </div>
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-[1rem] bg-gold-soft/80 text-primary transition-colors group-hover:bg-gold-soft">
                      <Icon className="size-4" aria-hidden="true" />
                    </div>
                  </div>
                </CardContent>
              </Card>
            </Link>
          </StaggerItem>
        ))}
      </StaggerContainer>

      <Card className="rounded-[1.75rem] border-paper-border/25 bg-paper/80 shadow-none">
        <CardHeader className="flex-row items-center justify-between gap-3 border-b border-paper-border/40 px-5 pb-4">
          <CardTitle className="flex items-center gap-2 text-base">
            <Gauge className="size-4 text-primary" aria-hidden="true" />
            {tUsage("title")}
          </CardTitle>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => void refetchUsage()}
            disabled={usageLoading}
            className="gap-1.5 rounded-full text-xs"
          >
            <RefreshCw className={`size-3.5 ${usageLoading ? "animate-spin" : ""}`} aria-hidden="true" />
            {tUsage("refresh")}
          </Button>
        </CardHeader>
        <CardContent className="space-y-5 px-5 py-4">
          {usageLoading ? (
            <div className="grid gap-3 md:grid-cols-3">
              {Array.from({ length: 3 }).map((_, idx) => (
                <Skeleton key={idx} className="h-28 w-full rounded-[1.25rem]" />
              ))}
            </div>
          ) : usageError || !usageSummary ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-[1.25rem] border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">
              <span>{usageError || tUsage("loadFailed")}</span>
            </div>
          ) : (
            <>
              <div className="grid gap-3 md:grid-cols-3">
                {(
                  [
                    { labelKey: "today", data: usageSummary.today },
                    { labelKey: "last7Days", data: usageSummary.last_7_days },
                    { labelKey: "last30Days", data: usageSummary.last_30_days },
                  ] as const
                ).map(({ labelKey, data: windowSummary }) => (
                  <div
                    key={labelKey}
                    className="paper-note rounded-[1.3rem] border-paper-border/40 px-4 py-3.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-xs font-medium text-muted-foreground">
                        {tUsage(labelKey)}
                      </p>
                      <span className="text-xs tabular-nums text-muted-foreground">
                        {tUsage("requests", {
                          count: windowSummary.request_count.toLocaleString(locale),
                        })}
                      </span>
                    </div>
                    <div className="mt-2 flex items-baseline justify-between gap-2">
                      <div>
                        <p className="text-xs text-muted-foreground">{tUsage("totalTokens")}</p>
                        <p className="text-xl font-semibold tabular-nums">
                          {windowSummary.total_tokens.toLocaleString(locale)}
                        </p>
                      </div>
                      <div className="text-right">
                        <p className="text-xs text-muted-foreground">{tUsage("estimatedCost")}</p>
                        <p className="text-sm font-medium tabular-nums">
                          ${windowSummary.estimated_cost.toFixed(4)}
                        </p>
                      </div>
                    </div>
                    <p className="mt-2 text-xs tabular-nums text-muted-foreground">
                      {tUsage("promptTokens")}:{" "}
                      {windowSummary.prompt_tokens.toLocaleString(locale)} ·{" "}
                      {tUsage("completionTokens")}:{" "}
                      {windowSummary.completion_tokens.toLocaleString(locale)}
                    </p>
                  </div>
                ))}
              </div>

              <div className="space-y-2.5">
                <p className="text-xs font-medium text-muted-foreground">
                  {tUsage("pipelineTitle")}
                </p>
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  {PIPELINE_QUEUES.map(({ key, labelKey }) => {
                    const counts = usageSummary.pipeline_health[key];
                    const health = resolveQueueHealth(counts);
                    return (
                      <div
                        key={key}
                        className="paper-note rounded-[1.2rem] border-paper-border/40 px-3.5 py-3"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <p className="truncate text-xs font-medium">
                            {tUsage(labelKey)}
                          </p>
                          <Badge
                            variant="outline"
                            className={
                              health === "attention"
                                ? "gap-1 border-destructive/30 bg-destructive/10 text-destructive"
                                : health === "active"
                                  ? "gap-1 border-primary/25 bg-gold-soft/60 text-foreground"
                                  : "gap-1 border-moss/35 bg-moss/10 text-foreground"
                            }
                          >
                            {health === "attention" ? (
                              <AlertTriangle className="size-3" aria-hidden="true" />
                            ) : health === "active" ? (
                              <Clock className="size-3" aria-hidden="true" />
                            ) : (
                              <CheckCircle2 className="size-3 text-moss" aria-hidden="true" />
                            )}
                            {health === "attention"
                              ? tUsage("healthAttention")
                              : health === "active"
                                ? tUsage("healthActive")
                                : tUsage("healthHealthy")}
                          </Badge>
                        </div>
                        <div className="mt-2.5 flex flex-wrap gap-x-3 gap-y-1 text-xs tabular-nums text-muted-foreground">
                          <span>{tUsage("pendingLabel", { count: counts.pending })}</span>
                          <span>{tUsage("runningLabel", { count: counts.running })}</span>
                          <span className={counts.failed > 0 ? "font-medium text-destructive" : ""}>
                            {tUsage("failedLabel", { count: counts.failed })}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      <Card className="rounded-[1.75rem] border-paper-border/25 bg-paper/80 shadow-none">
        <CardHeader className="flex-row items-center justify-between gap-3 border-b border-paper-border/40 px-5 pb-4">
          <CardTitle className="flex items-center gap-2 text-base">
            <Clock className="size-4 text-primary" aria-hidden="true" />
            {t("recentActivity")}
          </CardTitle>
          <Button asChild variant="ghost" size="sm" className="gap-1 rounded-full text-xs">
            <Link href="/admin/logs">
              {t("viewAllLogs")}
              <ArrowRight className="size-3.5" aria-hidden="true" />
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
                <div
                  key={log.id}
                  className="paper-note flex items-start gap-3 rounded-[1.3rem] border-transparent px-4 py-3"
                >
                  <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-[1rem] bg-gold-soft/80 text-primary">
                    <Activity className="size-4" aria-hidden="true" />
                  </div>
                  <div className="min-w-0 flex-1 space-y-1">
                    <p className="text-sm font-medium">
                      {formatAuditActionLabel(log.action, actionMessages)}
                    </p>
                    <p className="text-xs leading-6 text-muted-foreground">
                      {formatAuditTarget(log, auditOptions)}
                    </p>
                  </div>
                  <span className="shrink-0 rounded-full bg-paper-muted/55 px-2.5 py-1 text-[11px] text-muted-foreground">
                    {new Date(log.created_at).toLocaleString(locale)}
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
