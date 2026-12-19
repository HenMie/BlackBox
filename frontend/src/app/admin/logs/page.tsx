"use client";

import { useEffect, useMemo, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Copy, FileText, ChevronLeft, ChevronRight, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useAdminAuditLogs, type AdminAuditLog } from "@/hooks/use-admin";
import {
  formatAuditActionLabel,
  formatAuditDetail,
  formatAuditTarget,
  formatTaskTypeLabel,
  type AuditDisplayOptions,
} from "@/lib/admin-audit-log";
import { registerSessionReset } from "@/lib/session-reset";

const ACTION_TYPES = [
  "user.create",
  "user.update",
  "user.role_change",
  "user.status_change",
  "user.password_reset",
  "user.delete",
  "model_provider.create",
  "model_provider.update",
  "model_provider.delete",
  "model_provider.decrypt",
  "model_entry.create",
  "model_entry.update",
  "model_entry.delete",
  "model_preset.create",
  "model_preset.update",
  "model_preset.delete",
  "model_preset.decrypt",
  "model_task_default.update",
  "model_task_default.clear",
  "system_settings.update",
] as const;

const PRESET_TYPE_LABEL_KEYS = {
  text: "typeText",
  image_generation: "typeImageGeneration",
} as const;

const ACTION_COLORS: Record<string, string> = {
  "user.create": "border-primary/20 bg-gold-soft/45 text-foreground",
  "user.update": "border-paper-border/70 bg-paper text-foreground",
  "user.role_change": "border-paper-border/70 bg-paper text-foreground",
  "user.status_change": "border-paper-border/70 bg-paper text-foreground",
  "user.password_reset":
    "border-amber-500/30 bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-300",
  "user.delete":
    "border-red-500/25 bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300",
  "model_provider.create": "border-primary/20 bg-gold-soft/45 text-foreground",
  "model_provider.update": "border-paper-border/70 bg-paper text-foreground",
  "model_provider.decrypt":
    "border-amber-500/30 bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-300",
  "model_provider.delete":
    "border-red-500/25 bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300",
  "model_entry.create": "border-primary/20 bg-gold-soft/45 text-foreground",
  "model_entry.update": "border-paper-border/70 bg-paper text-foreground",
  "model_entry.delete":
    "border-red-500/25 bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300",
  "model_preset.create": "border-primary/20 bg-gold-soft/45 text-foreground",
  "model_preset.update": "border-paper-border/70 bg-paper text-foreground",
  "model_preset.delete":
    "border-red-500/25 bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300",
  "model_preset.decrypt":
    "border-amber-500/30 bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-300",
  "model_task_default.update": "border-paper-border/70 bg-paper text-foreground",
  "model_task_default.clear":
    "border-red-500/25 bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300",
  "system_settings.update": "border-paper-border/70 bg-paper text-foreground",
};

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function isValidUuid(value: string): boolean {
  return UUID_PATTERN.test(value);
}

function shortAdminId(id: string | null): string {
  if (!id) return "—";
  return id.length > 12 ? `${id.slice(0, 8)}...` : id;
}

export default function AdminLogsPage() {
  const locale = useLocale();
  const t = useTranslations("admin");
  const tCommon = useTranslations("common");
  const tLog = useTranslations("admin.logTable");
  const tPag = useTranslations("admin.pagination");
  const tUser = useTranslations("admin.userTable");
  const tPreset = useTranslations("admin.modelPresets");
  const tTask = useTranslations("settings.taskTypes");
  const actionMessages = tLog.raw("actions") as Record<string, unknown>;

  const [actionFilter, setActionFilter] = useState<string>("");
  const [adminIdInput, setAdminIdInput] = useState<string>("");
  const [adminIdFilter, setAdminIdFilter] = useState<string>("");
  const [page, setPage] = useState(1);

  const trimmedAdminIdInput = adminIdInput.trim();
  const adminIdInvalid =
    trimmedAdminIdInput.length > 0 && !isValidUuid(trimmedAdminIdInput);

  useEffect(() => {
    const trimmed = adminIdInput.trim();
    if (trimmed.length > 0 && !isValidUuid(trimmed)) {
      return;
    }
    const timer = window.setTimeout(() => {
      setAdminIdFilter(trimmed);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [adminIdInput]);

  const handleFilterByAdminId = (adminId: string) => {
    const trimmed = adminId.trim();
    setAdminIdInput(trimmed);
    if (isValidUuid(trimmed)) {
      setAdminIdFilter(trimmed);
    }
    setPage(1);
  };

  const handleCopyAdminId = async (adminId: string) => {
    try {
      await navigator.clipboard.writeText(adminId);
      toast.success(tCommon("copied"));
    } catch {
      toast.error(tCommon("copyFailed"));
    }
  };

  const { data, loading, error, refetch } = useAdminAuditLogs({
    page,
    per_page: 20,
    action: actionFilter || undefined,
    admin_id: adminIdFilter || undefined,
  });
  const totalPages = data ? Math.ceil(data.total / data.per_page) : 0;

  useEffect(
    () =>
      registerSessionReset(() => {
        setActionFilter("");
        setAdminIdInput("");
        setAdminIdFilter("");
        setPage(1);
      }),
    [],
  );

  const auditOptions = useMemo<AuditDisplayOptions>(
    () => ({
      labels: {
        targetModelProvider: tLog("friendly.targetModelProvider"),
        targetModelPreset: tLog("friendly.targetModelPreset"),
        targetModelTaskDefault: tLog("friendly.targetModelTaskDefault"),
        targetUser: tLog("friendly.targetUser"),
        targetGeneric: tLog("friendly.targetGeneric"),
        role: tLog("friendly.fields.role"),
        status: tLog("friendly.fields.status"),
        username: tLog("friendly.fields.username"),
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
      mapRole: (value) =>
        value === "admin"
          ? tUser("roleAdmin")
          : value === "user"
            ? tUser("roleUser")
            : value,
      mapStatus: (value) =>
        value === "active"
          ? tUser("statusActive")
          : value === "disabled"
            ? tUser("statusDisabled")
            : value,
      mapPresetType: (value) => {
        const key =
          PRESET_TYPE_LABEL_KEYS[value as keyof typeof PRESET_TYPE_LABEL_KEYS];
        return key ? tPreset(key) : value;
      },
      mapTaskType: (value) => formatTaskTypeLabel(value, tTask),
    }),
    [tLog, tPreset, tTask, tUser],
  );

  return (
    <div className="mx-auto max-w-6xl space-y-5 px-4 py-5 md:px-6 md:py-6">
      <section className="paper-panel paper-shell rounded-[1.75rem] border-transparent bg-paper/80 px-5 py-5 shadow-none">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <h1 className="text-2xl font-semibold tracking-[0.01em]">{t("auditLogs")}</h1>
          <div className="flex flex-wrap items-start gap-2">
            <div className="flex flex-col gap-1">
              <Input
                value={adminIdInput}
                onChange={(event) => {
                  setAdminIdInput(event.target.value);
                  setPage(1);
                }}
                placeholder={tLog("adminIdFilter")}
                aria-label={tLog("adminIdFilter")}
                aria-invalid={adminIdInvalid ? "true" : undefined}
                aria-describedby={adminIdInvalid ? "admin-id-filter-error" : undefined}
                className="w-[210px] sm:w-[290px]"
              />
              {adminIdInvalid ? (
                <p
                  id="admin-id-filter-error"
                  role="alert"
                  className="text-xs text-destructive"
                >
                  {tLog("invalidAdminId")}
                </p>
              ) : null}
            </div>
            <Select
              value={actionFilter || "all"}
              onValueChange={(v) => {
                setActionFilter(v === "all" ? "" : v);
                setPage(1);
              }}
            >
              <SelectTrigger className="w-[220px]" aria-label={tLog("allActions")}>
                <SelectValue placeholder={tLog("allActions")} />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">{tLog("allActions")}</SelectItem>
                {ACTION_TYPES.map((action) => (
                  <SelectItem key={action} value={action}>
                    {formatAuditActionLabel(action, actionMessages)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>
      </section>

      {error ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-[1.25rem] border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
        >
          <span>{error}</span>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void refetch()}
            className="gap-1.5"
          >
            <RefreshCw className="size-3.5" aria-hidden="true" />
            {tCommon("retry")}
          </Button>
        </div>
      ) : null}

      <Card className="rounded-[1.75rem] border-paper-border/25 bg-paper/80 shadow-none">
        <CardContent className="p-0">
          {loading ? (
            <div className="space-y-3 p-4">
              {Array.from({ length: 8 }).map((_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : !data?.items.length ? (
            <div className="flex flex-col items-center justify-center gap-3 py-16">
              <div className="flex h-16 w-16 items-center justify-center rounded-[1.35rem] bg-paper-muted/55 text-muted-foreground">
                <FileText className="size-8 text-muted-foreground/60" aria-hidden="true" />
              </div>
              <p className="text-sm font-medium text-foreground">{tLog("noLogs")}</p>
            </div>
          ) : (
            <>
              <div className="hidden overflow-x-auto md:block">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-paper-border/60 text-left text-muted-foreground">
                      <th className="px-4 py-3 font-medium">{tLog("time")}</th>
                      <th className="px-4 py-3 font-medium">{tLog("admin")}</th>
                      <th className="px-4 py-3 font-medium">{tLog("action")}</th>
                      <th className="px-4 py-3 font-medium">{tLog("target")}</th>
                      <th className="px-4 py-3 font-medium">{tLog("detail")}</th>
                      <th className="px-4 py-3 font-medium">{tLog("ip")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((log: AdminAuditLog) => (
                      <tr
                        key={log.id}
                        className="border-b border-paper-border/45 transition-colors hover:bg-paper-muted/35"
                      >
                        <td className="whitespace-nowrap px-4 py-4 text-xs text-muted-foreground">
                          {new Date(log.created_at).toLocaleString(locale)}
                        </td>
                        <td className="whitespace-nowrap px-4 py-4 font-mono text-xs text-muted-foreground">
                          {log.admin_id ? (
                            <div className="inline-flex items-center gap-1">
                              <button
                                type="button"
                                onClick={() => handleFilterByAdminId(log.admin_id!)}
                                className="font-mono text-xs text-muted-foreground underline-offset-2 transition-colors hover:text-foreground hover:underline"
                                aria-label={tLog("filterByAdminId", { id: log.admin_id })}
                                title={tLog("filterByAdminId", { id: log.admin_id })}
                              >
                                {shortAdminId(log.admin_id)}
                              </button>
                              <Button
                                type="button"
                                variant="ghost"
                                size="icon"
                                className="h-6 w-6 text-muted-foreground hover:text-foreground"
                                onClick={() => void handleCopyAdminId(log.admin_id!)}
                                aria-label={tLog("copyAdminId", { id: log.admin_id })}
                                title={tLog("copyAdminId", { id: log.admin_id })}
                              >
                                <Copy className="size-3" aria-hidden="true" />
                              </Button>
                            </div>
                          ) : (
                            "—"
                          )}
                        </td>
                        <td className="px-4 py-4">
                          <Badge
                            variant="outline"
                            className={ACTION_COLORS[log.action] || ""}
                          >
                            {formatAuditActionLabel(log.action, actionMessages)}
                          </Badge>
                        </td>
                        <td className="max-w-[260px] truncate px-4 py-4 text-xs text-muted-foreground">
                          {formatAuditTarget(log, auditOptions)}
                        </td>
                        <td className="max-w-[340px] truncate px-4 py-4 text-xs text-muted-foreground">
                          {formatAuditDetail(log, auditOptions)}
                        </td>
                        <td className="px-4 py-4 font-mono text-xs text-muted-foreground">
                          {log.ip_address || "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div
                className="divide-y divide-paper-border/45 md:hidden"
                role="list"
                aria-label={tLog("compactList")}
              >
                {data.items.map((log: AdminAuditLog) => (
                  <div key={log.id} className="space-y-2 px-4 py-4" role="listitem">
                    <div className="flex items-center justify-between gap-3">
                      <Badge
                        variant="outline"
                        className={ACTION_COLORS[log.action] || ""}
                      >
                        {formatAuditActionLabel(log.action, actionMessages)}
                      </Badge>
                      <span className="rounded-full bg-paper-muted/55 px-2.5 py-1 text-[11px] text-muted-foreground">
                        {new Date(log.created_at).toLocaleString(locale)}
                      </span>
                    </div>
                    <p className="text-xs text-muted-foreground">
                      {formatAuditTarget(log, auditOptions)}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {formatAuditDetail(log, auditOptions)}
                    </p>
                    <div className="flex flex-wrap items-center gap-3 font-mono text-xs text-muted-foreground">
                      {log.admin_id ? (
                        <span className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => handleFilterByAdminId(log.admin_id!)}
                            className="font-mono text-xs text-muted-foreground underline-offset-2 transition-colors hover:text-foreground hover:underline"
                            aria-label={tLog("filterByAdminId", { id: log.admin_id })}
                            title={tLog("filterByAdminId", { id: log.admin_id })}
                          >
                            {shortAdminId(log.admin_id)}
                          </button>
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon"
                            className="h-6 w-6 text-muted-foreground hover:text-foreground"
                            onClick={() => void handleCopyAdminId(log.admin_id!)}
                            aria-label={tLog("copyAdminId", { id: log.admin_id })}
                            title={tLog("copyAdminId", { id: log.admin_id })}
                          >
                            <Copy className="size-3" aria-hidden="true" />
                          </Button>
                        </span>
                      ) : null}
                      {log.ip_address ? <span>{log.ip_address}</span> : null}
                    </div>
                  </div>
                ))}
              </div>

              {totalPages > 1 ? (
                <div className="flex items-center justify-between border-t border-paper-border/60 px-4 py-3">
                  <span className="text-xs text-muted-foreground">
                    {tPag("page", { current: page, total: totalPages })}
                  </span>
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
                      <ChevronLeft className="size-4" aria-hidden="true" />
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
                      <ChevronRight className="size-4" aria-hidden="true" />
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
