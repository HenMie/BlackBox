"use client";

import { useEffect, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { FileText, ChevronLeft, ChevronRight } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useAdminAuditLogs, type AdminAuditLog } from "@/hooks/use-admin";
import { formatAuditActionLabel, formatAuditDetail, formatAuditTarget, type AuditDisplayOptions } from "@/lib/admin-audit-log";
import { registerSessionReset } from "@/lib/session-reset";

const ACTION_TYPES = [
  "user.create",
  "user.role_change",
  "user.status_change",
  "user.delete",
  "model_preset.create",
  "model_preset.update",
  "model_preset.delete",
  "model_task_default.update",
  "model_task_default.clear",
] as const;

const PRESET_TYPE_LABEL_KEYS = {
  text: "typeText",
  embedding: "typeEmbedding",
  image_generation: "typeImageGeneration",
  rerank: "typeRerank",
} as const;

const ACTION_COLORS: Record<string, string> = {
  "user.create": "border-primary/20 bg-gold-soft/45 text-foreground",
  "user.role_change": "border-paper-border/70 bg-paper text-foreground",
  "user.status_change": "border-paper-border/70 bg-paper text-foreground",
  "user.delete": "border-red-500/25 bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300",
  "model_preset.create": "border-primary/20 bg-gold-soft/45 text-foreground",
  "model_preset.update": "border-paper-border/70 bg-paper text-foreground",
  "model_preset.delete": "border-red-500/25 bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300",
  "model_task_default.update": "border-paper-border/70 bg-paper text-foreground",
  "model_task_default.clear": "border-red-500/25 bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300",
};

export default function AdminLogsPage() {
  const t = useTranslations("admin");
  const tLog = useTranslations("admin.logTable");
  const tPag = useTranslations("admin.pagination");
  const tUser = useTranslations("admin.userTable");
  const tPreset = useTranslations("admin.modelPresets");
  const tTask = useTranslations("settings.taskTypes");
  const actionMessages = tLog.raw("actions") as Record<string, unknown>;

  const [actionFilter, setActionFilter] = useState<string>("");
  const [page, setPage] = useState(1);
  const { data, loading } = useAdminAuditLogs({ page, per_page: 20, action: actionFilter || undefined });
  const totalPages = data ? Math.ceil(data.total / data.per_page) : 0;

  useEffect(
    () =>
      registerSessionReset(() => {
        setActionFilter("");
        setPage(1);
      }),
    [],
  );

  const auditOptions = useMemo<AuditDisplayOptions>(() => ({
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
    mapRole: (value) => value === "admin" ? tUser("roleAdmin") : value === "user" ? tUser("roleUser") : value,
    mapStatus: (value) => value === "active" ? tUser("statusActive") : value === "disabled" ? tUser("statusDisabled") : value,
    mapPresetType: (value) => {
      const key = PRESET_TYPE_LABEL_KEYS[value as keyof typeof PRESET_TYPE_LABEL_KEYS];
      return key ? tPreset(key) : value;
    },
    mapTaskType: (value) => tTask(value),
  }), [tLog, tPreset, tTask, tUser]);

  return (
    <div className="mx-auto max-w-6xl space-y-5 px-4 py-5 md:px-6 md:py-6">
      <section className="paper-panel paper-shell rounded-[1.75rem] border-transparent bg-paper/80 px-5 py-5 shadow-none">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="space-y-2">
            <p className="text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">
              操作记录
            </p>
            <h1 className="text-2xl font-semibold tracking-[0.01em]">{t("auditLogs")}</h1>
            <p className="max-w-2xl text-sm leading-6 text-muted-foreground">
              每条操作都按人、对象和变更细节整理，适合顺着时间往下翻查，而不是只看冷冰冰的事件名。
            </p>
          </div>
          <Select value={actionFilter} onValueChange={(v) => { setActionFilter(v === "all" ? "" : v); setPage(1); }}>
            <SelectTrigger className="w-[220px]" aria-label={tLog("allActions")}><SelectValue placeholder={tLog("allActions")} /></SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{tLog("allActions")}</SelectItem>
              {ACTION_TYPES.map((action) => <SelectItem key={action} value={action}>{formatAuditActionLabel(action, actionMessages)}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>
      </section>

      <section className="paper-note rounded-[1.5rem] border-transparent px-4 py-4">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <p className="text-sm font-medium text-foreground">阅读提示</p>
            <p className="mt-1 text-sm leading-6 text-muted-foreground">
              如果只想看某类操作，先在右上角筛选；表格里保留目标、细节与 IP，方便把一次管理动作完整串起来。
            </p>
          </div>
          <p className="text-xs leading-5 text-muted-foreground sm:max-w-56">
            当前页偏向复盘与核对，适合和错误页对照着看。
          </p>
        </div>
      </section>

      <Card className="rounded-[1.75rem] border-paper-border/25 bg-paper/80 shadow-none">
        <CardContent className="p-0">
          {loading ? (
            <div className="space-y-3 p-4">{Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-12 w-full" />)}</div>
          ) : !data?.items.length ? (
            <div className="flex flex-col items-center justify-center gap-3 py-16">
              <div className="flex h-16 w-16 items-center justify-center rounded-[1.35rem] bg-paper-muted/55 text-muted-foreground">
                <FileText className="size-8 text-muted-foreground/60" />
              </div>
              <p className="text-sm font-medium text-foreground">{tLog("noLogs")}</p>
              <p className="max-w-sm text-center text-sm leading-6 text-muted-foreground">
                这里会按时间排好最近的后台动作；如果暂时为空，说明这一段时间还没有新的管理记录。
              </p>
            </div>
          ) : (
            <>
              <div className="hidden md:block overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-paper-border/60 text-left text-muted-foreground">
                      <th className="px-4 py-3 font-medium">{tLog("time")}</th>
                      <th className="px-4 py-3 font-medium">{tLog("action")}</th>
                      <th className="px-4 py-3 font-medium">{tLog("target")}</th>
                      <th className="px-4 py-3 font-medium">{tLog("detail")}</th>
                      <th className="px-4 py-3 font-medium">{tLog("ip")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((log: AdminAuditLog) => (
                      <tr key={log.id} className="border-b border-paper-border/45 hover:bg-paper-muted/35 transition-colors">
                        <td className="px-4 py-4 whitespace-nowrap text-xs text-muted-foreground">{new Date(log.created_at).toLocaleString()}</td>
                        <td className="px-4 py-4"><Badge variant="outline" className={ACTION_COLORS[log.action] || ""}>{formatAuditActionLabel(log.action, actionMessages)}</Badge></td>
                        <td className="max-w-[280px] truncate px-4 py-4 text-xs text-muted-foreground">{formatAuditTarget(log, auditOptions)}</td>
                        <td className="max-w-[360px] truncate px-4 py-4 text-xs text-muted-foreground">{formatAuditDetail(log, auditOptions)}</td>
                        <td className="px-4 py-4 font-mono text-xs text-muted-foreground">{log.ip_address || "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="divide-y divide-paper-border/45 md:hidden" role="list" aria-label={tLog("compactList")}>
                {data.items.map((log: AdminAuditLog) => (
                  <div key={log.id} className="space-y-2 px-4 py-4" role="listitem">
                    <div className="flex items-center justify-between gap-3">
                      <Badge variant="outline" className={ACTION_COLORS[log.action] || ""}>{formatAuditActionLabel(log.action, actionMessages)}</Badge>
                      <span className="rounded-full bg-paper-muted/55 px-2.5 py-1 text-[11px] text-muted-foreground">{new Date(log.created_at).toLocaleString()}</span>
                    </div>
                    <p className="text-xs text-muted-foreground">{formatAuditTarget(log, auditOptions)}</p>
                    <p className="text-xs text-muted-foreground">{formatAuditDetail(log, auditOptions)}</p>
                    {log.ip_address ? <p className="font-mono text-xs text-muted-foreground">{log.ip_address}</p> : null}
                  </div>
                ))}
              </div>

              {totalPages > 1 ? (
                <div className="flex items-center justify-between border-t border-paper-border/60 px-4 py-3">
                  <span className="text-xs text-muted-foreground">{tPag("page", { current: page, total: totalPages })}</span>
                  <div className="flex gap-1">
                    <Button
                      variant="outline"
                      size="icon"
                      className="h-8 w-8"
                      aria-label={tPag("prev")}
                      title={tPag("prev")}
                      disabled={page <= 1}
                      onClick={() => setPage(page - 1)}
                    >
                      <ChevronLeft className="size-4" />
                    </Button>
                    <Button
                      variant="outline"
                      size="icon"
                      className="h-8 w-8"
                      aria-label={tPag("next")}
                      title={tPag("next")}
                      disabled={page >= totalPages}
                      onClick={() => setPage(page + 1)}
                    >
                      <ChevronRight className="size-4" />
                    </Button>
                  </div>
                </div>
              ) : null}
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
