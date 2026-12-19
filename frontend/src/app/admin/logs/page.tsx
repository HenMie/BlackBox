"use client";

import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import {
  Check,
  Copy,
  Eye,
  FileText,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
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
  "user.revoke_sessions",
  "user.delete",
  "error_log.delete",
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
  "user.revoke_sessions":
    "border-amber-500/30 bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-300",
  "user.delete":
    "border-red-500/25 bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300",
  "error_log.delete":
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

function parsePositivePageParam(raw: string | null): number {
  if (!raw) return 1;
  const parsed = Number.parseInt(raw, 10);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : 1;
}

function dateToUtcBound(dateValue: string, boundary: "start" | "end"): string | undefined {
  const trimmed = dateValue.trim();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(trimmed)) return undefined;
  return boundary === "start" ? `${trimmed}T00:00:00.000Z` : `${trimmed}T23:59:59.999Z`;
}

function shortAdminId(id: string | null): string {
  if (!id) return "—";
  return id.length > 12 ? `${id.slice(0, 8)}...` : id;
}

function adminDisplayLabel(log: AdminAuditLog): string {
  if (log.admin_email && log.admin_username) {
    return `${log.admin_username} (${log.admin_email})`;
  }
  if (log.admin_email) return log.admin_email;
  if (log.admin_username) return log.admin_username;
  return shortAdminId(log.admin_id);
}

interface LogsQueryFilters {
  action: string;
  adminId: string;
  targetType: string;
  targetId: string;
  from: string;
  to: string;
  page: number;
}

function buildLogsQueryString(filters: LogsQueryFilters) {
  const next = new URLSearchParams();
  if (filters.action) next.set("action", filters.action);
  if (filters.adminId) next.set("admin_id", filters.adminId);
  if (filters.targetType) next.set("target_type", filters.targetType);
  if (filters.targetId) next.set("target_id", filters.targetId);
  if (filters.from) next.set("from", filters.from);
  if (filters.to) next.set("to", filters.to);
  if (filters.page > 1) next.set("page", String(filters.page));
  return next.toString();
}

export default function AdminLogsPage() {
  return (
    <Suspense fallback={<div className="mx-auto max-w-6xl px-4 py-6"><Skeleton className="h-64 w-full rounded-[1.75rem]" /></div>}>
      <AdminLogsPageInner />
    </Suspense>
  );
}

function AdminLogsPageInner() {
  const locale = useLocale();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const t = useTranslations("admin");
  const tCommon = useTranslations("common");
  const tLog = useTranslations("admin.logTable");
  const tPag = useTranslations("admin.pagination");
  const tUser = useTranslations("admin.userTable");
  const tPreset = useTranslations("admin.modelPresets");
  const tTask = useTranslations("settings.taskTypes");
  const actionMessages = tLog.raw("actions") as Record<string, unknown>;

  const initialAction = searchParams.get("action") ?? "";
  const initialAdminId = searchParams.get("admin_id") ?? "";
  const initialTargetType = searchParams.get("target_type") ?? "";
  const initialTargetId = searchParams.get("target_id") ?? "";
  const initialFrom = searchParams.get("from") ?? "";
  const initialTo = searchParams.get("to") ?? "";
  const initialPage = parsePositivePageParam(searchParams.get("page"));

  const currentQs = searchParams.toString();
  const [prevExternalQs, setPrevExternalQs] = useState(currentQs);
  const [pendingReplaceQs, setPendingReplaceQs] = useState<string | null>(null);

  const [actionFilter, setActionFilter] = useState<string>(initialAction);
  const [adminIdInput, setAdminIdInput] = useState<string>(initialAdminId);
  const [adminIdFilter, setAdminIdFilter] = useState<string>(initialAdminId.trim());
  const [targetTypeInput, setTargetTypeInput] = useState<string>(initialTargetType);
  const [targetTypeFilter, setTargetTypeFilter] = useState<string>(initialTargetType.trim());
  const [targetIdInput, setTargetIdInput] = useState<string>(initialTargetId);
  const [targetIdFilter, setTargetIdFilter] = useState<string>(initialTargetId.trim());
  const [fromDate, setFromDate] = useState<string>(initialFrom);
  const [toDate, setToDate] = useState<string>(initialTo);
  const [page, setPage] = useState(initialPage);
  const [inspectLog, setInspectLog] = useState<AdminAuditLog | null>(null);
  const [copiedJson, setCopiedJson] = useState(false);
  const copiedTimerRef = useRef<number | null>(null);

  if (currentQs !== prevExternalQs) {
    setPrevExternalQs(currentQs);
    if (currentQs === pendingReplaceQs) {
      setPendingReplaceQs(null);
    } else {
      setPendingReplaceQs(null);
      const nextAction = searchParams.get("action") ?? "";
      const nextAdminId = searchParams.get("admin_id") ?? "";
      const nextTargetType = searchParams.get("target_type") ?? "";
      const nextTargetId = searchParams.get("target_id") ?? "";
      const nextFrom = searchParams.get("from") ?? "";
      const nextTo = searchParams.get("to") ?? "";
      const nextPage = parsePositivePageParam(searchParams.get("page"));
      setActionFilter(nextAction);
      setAdminIdInput(nextAdminId);
      setAdminIdFilter(nextAdminId.trim());
      setTargetTypeInput(nextTargetType);
      setTargetTypeFilter(nextTargetType.trim());
      setTargetIdInput(nextTargetId);
      setTargetIdFilter(nextTargetId.trim());
      setFromDate(nextFrom);
      setToDate(nextTo);
      setPage(nextPage);
    }
  }

  const latestFiltersRef = useRef<LogsQueryFilters>({
    action: actionFilter,
    adminId: adminIdFilter,
    targetType: targetTypeFilter,
    targetId: targetIdFilter,
    from: fromDate,
    to: toDate,
    page,
  });

  useEffect(() => {
    latestFiltersRef.current = {
      action: actionFilter,
      adminId: adminIdFilter,
      targetType: targetTypeFilter,
      targetId: targetIdFilter,
      from: fromDate,
      to: toDate,
      page,
    };
  }, [
    actionFilter,
    adminIdFilter,
    targetTypeFilter,
    targetIdFilter,
    fromDate,
    toDate,
    page,
  ]);

  const replaceLogsQuery = useCallback(
    (overrides: Partial<LogsQueryFilters>) => {
      const nextFilters: LogsQueryFilters = {
        ...latestFiltersRef.current,
        ...overrides,
      };
      latestFiltersRef.current = nextFilters;
      const nextQs = buildLogsQueryString(nextFilters);
      setPendingReplaceQs(nextQs);
      router.replace(nextQs ? `${pathname}?${nextQs}` : pathname, { scroll: false });
    },
    [pathname, router],
  );

  const clearCopiedTimer = () => {
    if (copiedTimerRef.current !== null) {
      window.clearTimeout(copiedTimerRef.current);
      copiedTimerRef.current = null;
    }
  };

  useEffect(() => {
    return () => {
      clearCopiedTimer();
    };
  }, []);

  const trimmedAdminIdInput = adminIdInput.trim();
  const adminIdInvalid =
    trimmedAdminIdInput.length > 0 && !isValidUuid(trimmedAdminIdInput);
  const dateRangeInvalid = Boolean(fromDate && toDate && fromDate > toDate);

  useEffect(() => {
    const trimmed = adminIdInput.trim();
    if (trimmed.length > 0 && !isValidUuid(trimmed)) {
      return;
    }
    const timer = window.setTimeout(() => {
      if (trimmed === latestFiltersRef.current.adminId) return;
      setAdminIdFilter(trimmed);
      replaceLogsQuery({ adminId: trimmed, page: 1 });
    }, 300);
    return () => window.clearTimeout(timer);
  }, [adminIdInput, replaceLogsQuery]);

  useEffect(() => {
    const trimmed = targetTypeInput.trim();
    const timer = window.setTimeout(() => {
      if (trimmed === latestFiltersRef.current.targetType) return;
      setTargetTypeFilter(trimmed);
      replaceLogsQuery({ targetType: trimmed, page: 1 });
    }, 300);
    return () => window.clearTimeout(timer);
  }, [targetTypeInput, replaceLogsQuery]);

  useEffect(() => {
    const trimmed = targetIdInput.trim();
    const timer = window.setTimeout(() => {
      if (trimmed === latestFiltersRef.current.targetId) return;
      setTargetIdFilter(trimmed);
      replaceLogsQuery({ targetId: trimmed, page: 1 });
    }, 300);
    return () => window.clearTimeout(timer);
  }, [targetIdInput, replaceLogsQuery]);

  const handleFilterByAdminId = (adminId: string) => {
    const trimmed = adminId.trim();
    setAdminIdInput(trimmed);
    setPage(1);
    if (isValidUuid(trimmed)) {
      setAdminIdFilter(trimmed);
      replaceLogsQuery({ adminId: trimmed, page: 1 });
    }
  };

  const handleCopyAdminId = async (adminId: string) => {
    try {
      await navigator.clipboard.writeText(adminId);
      toast.success(tCommon("copied"));
    } catch {
      toast.error(tCommon("copyFailed"));
    }
  };

  const handleCopyJson = async (log: AdminAuditLog) => {
    try {
      await navigator.clipboard.writeText(JSON.stringify(log, null, 2));
      clearCopiedTimer();
      setCopiedJson(true);
      toast.success(tCommon("copied"));
      copiedTimerRef.current = window.setTimeout(() => {
        copiedTimerRef.current = null;
        setCopiedJson(false);
      }, 2000);
    } catch {
      toast.error(tCommon("copyFailed"));
    }
  };

  const { data, loading, error, refetch } = useAdminAuditLogs({
    page,
    per_page: 20,
    action: actionFilter || undefined,
    admin_id: adminIdFilter || undefined,
    target_type: targetTypeFilter || undefined,
    target_id: targetIdFilter || undefined,
    from: dateRangeInvalid ? undefined : dateToUtcBound(fromDate, "start"),
    to: dateRangeInvalid ? undefined : dateToUtcBound(toDate, "end"),
  });
  const totalPages = data ? Math.ceil(data.total / data.per_page) : 0;
  const hasActiveFilters = Boolean(
    actionFilter ||
      adminIdInput.trim() ||
      targetTypeInput.trim() ||
      targetIdInput.trim() ||
      fromDate ||
      toDate,
  );

  useEffect(
    () =>
      registerSessionReset(() => {
        setActionFilter("");
        setAdminIdInput("");
        setAdminIdFilter("");
        setTargetTypeInput("");
        setTargetTypeFilter("");
        setTargetIdInput("");
        setTargetIdFilter("");
        setFromDate("");
        setToDate("");
        setPage(1);
        setInspectLog(null);
        clearCopiedTimer();
        setCopiedJson(false);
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
        targetErrorLog: tLog("friendly.targetErrorLog"),
        targetGeneric: tLog("friendly.targetGeneric"),
        role: tLog("friendly.fields.role"),
        status: tLog("friendly.fields.status"),
        username: tLog("friendly.fields.username"),
        revokedSessions: tLog("friendly.fields.revokedSessions"),
        level: tLog("friendly.fields.level"),
        source: tLog("friendly.fields.source"),
        path: tLog("friendly.fields.path"),
        statusCode: tLog("friendly.fields.statusCode"),
        requestId: tLog("friendly.fields.requestId"),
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
        <div className="flex flex-col gap-4">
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
                className="w-[210px] sm:w-[270px]"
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
                const nextAction = v === "all" ? "" : v;
                setActionFilter(nextAction);
                setPage(1);
                replaceLogsQuery({ action: nextAction, page: 1 });
              }}
            >
              <SelectTrigger className="w-[210px]" aria-label={tLog("allActions")}>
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
            <Input
              value={targetTypeInput}
              onChange={(event) => {
                setTargetTypeInput(event.target.value);
                setPage(1);
              }}
              placeholder={tLog("targetTypeFilter")}
              aria-label={tLog("targetTypeFilter")}
              className="w-[150px]"
            />
            <Input
              value={targetIdInput}
              onChange={(event) => {
                setTargetIdInput(event.target.value);
                setPage(1);
              }}
              placeholder={tLog("targetIdFilter")}
              aria-label={tLog("targetIdFilter")}
              className="w-[210px] font-mono text-xs"
            />
            <Input
              type="date"
              value={fromDate}
              max={toDate || undefined}
              onChange={(event) => {
                const nextFrom = event.target.value;
                setFromDate(nextFrom);
                setPage(1);
                replaceLogsQuery({ from: nextFrom, page: 1 });
              }}
              aria-label={tLog("fromDate")}
              aria-invalid={dateRangeInvalid ? "true" : undefined}
              title={tLog("fromDate")}
              className="w-[150px]"
            />
            <Input
              type="date"
              value={toDate}
              min={fromDate || undefined}
              onChange={(event) => {
                const nextTo = event.target.value;
                setToDate(nextTo);
                setPage(1);
                replaceLogsQuery({ to: nextTo, page: 1 });
              }}
              aria-label={tLog("toDate")}
              aria-invalid={dateRangeInvalid ? "true" : undefined}
              title={tLog("toDate")}
              className="w-[150px]"
            />
            {hasActiveFilters ? (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="gap-1.5"
                onClick={() => {
                  setActionFilter("");
                  setAdminIdInput("");
                  setAdminIdFilter("");
                  setTargetTypeInput("");
                  setTargetTypeFilter("");
                  setTargetIdInput("");
                  setTargetIdFilter("");
                  setFromDate("");
                  setToDate("");
                  setPage(1);
                  replaceLogsQuery({
                    action: "",
                    adminId: "",
                    targetType: "",
                    targetId: "",
                    from: "",
                    to: "",
                    page: 1,
                  });
                }}
              >
                <X className="size-3.5" aria-hidden="true" />
                {tLog("clearFilters")}
              </Button>
            ) : null}
          </div>
          {dateRangeInvalid ? (
            <p role="alert" className="text-xs text-destructive">
              {tLog("invalidDateRange")}
            </p>
          ) : null}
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
                      <th className="px-4 py-3 text-right font-medium">{tLog("inspect")}</th>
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
                        <td className="whitespace-nowrap px-4 py-4 text-xs text-muted-foreground">
                          {log.admin_id ? (
                            <div className="inline-flex items-center gap-1">
                              <button
                                type="button"
                                onClick={() => handleFilterByAdminId(log.admin_id!)}
                                className="max-w-[200px] truncate text-xs text-muted-foreground underline-offset-2 transition-colors hover:text-foreground hover:underline"
                                aria-label={tLog("filterByAdminId", { id: log.admin_id })}
                                title={tLog("filterByAdminId", { id: log.admin_id })}
                              >
                                {adminDisplayLabel(log)}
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
                        <td className="max-w-[240px] truncate px-4 py-4 text-xs text-muted-foreground">
                          {formatAuditTarget(log, auditOptions)}
                        </td>
                        <td className="max-w-[300px] truncate px-4 py-4 text-xs text-muted-foreground">
                          {formatAuditDetail(log, auditOptions)}
                        </td>
                        <td className="px-4 py-4 font-mono text-xs text-muted-foreground">
                          {log.ip_address || "—"}
                        </td>
                        <td className="px-4 py-4 text-right">
                          <Button
                            type="button"
                            variant="ghost"
                            size="sm"
                            className="h-8 gap-1 px-2 text-xs"
                            onClick={() => {
                              clearCopiedTimer();
                              setCopiedJson(false);
                              setInspectLog(log);
                            }}
                          >
                            <Eye className="size-3.5" aria-hidden="true" />
                            {tLog("inspect")}
                          </Button>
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
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                      <div className="flex flex-wrap items-center gap-3">
                        {log.admin_id ? (
                          <span className="inline-flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => handleFilterByAdminId(log.admin_id!)}
                              className="text-xs text-muted-foreground underline-offset-2 transition-colors hover:text-foreground hover:underline"
                              aria-label={tLog("filterByAdminId", { id: log.admin_id })}
                              title={tLog("filterByAdminId", { id: log.admin_id })}
                            >
                              {adminDisplayLabel(log)}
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
                        {log.ip_address ? <span className="font-mono">{log.ip_address}</span> : null}
                      </div>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="h-7 gap-1 px-2 text-xs"
                        onClick={() => {
                          clearCopiedTimer();
                          setCopiedJson(false);
                          setInspectLog(log);
                        }}
                      >
                        <Eye className="size-3.5" aria-hidden="true" />
                        {tLog("inspect")}
                      </Button>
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
                      onClick={() => {
                        const nextPage = page - 1;
                        setPage(nextPage);
                        replaceLogsQuery({ page: nextPage });
                      }}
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
                      onClick={() => {
                        const nextPage = page + 1;
                        setPage(nextPage);
                        replaceLogsQuery({ page: nextPage });
                      }}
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

      <Dialog
        open={!!inspectLog}
        onOpenChange={(open) => {
          if (!open) {
            clearCopiedTimer();
            setInspectLog(null);
            setCopiedJson(false);
          }
        }}
      >
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>{tLog("inspectTitle")}</DialogTitle>
            <DialogDescription>
              {inspectLog
                ? `${formatAuditActionLabel(inspectLog.action, actionMessages)} · ${new Date(inspectLog.created_at).toLocaleString(locale)}`
                : ""}
            </DialogDescription>
          </DialogHeader>
          {inspectLog ? (
            <div className="space-y-4 text-sm">
              <div className="flex justify-end">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-8 gap-1.5 text-xs"
                  onClick={() => void handleCopyJson(inspectLog)}
                >
                  {copiedJson ? (
                    <Check className="size-3.5 text-moss" aria-hidden="true" />
                  ) : (
                    <Copy className="size-3.5" aria-hidden="true" />
                  )}
                  {copiedJson ? tCommon("copied") : tLog("copyJson")}
                </Button>
              </div>
              <dl className="grid gap-3 rounded-[1rem] bg-paper-muted/40 p-3.5 text-xs sm:grid-cols-2">
                <div>
                  <dt className="text-muted-foreground">{tLog("admin")}</dt>
                  <dd className="mt-1 break-all font-medium">
                    {inspectLog.admin_id ? adminDisplayLabel(inspectLog) : "—"}
                  </dd>
                  {inspectLog.admin_id ? (
                    <dd className="mt-0.5 break-all font-mono text-[11px] text-muted-foreground">
                      {inspectLog.admin_id}
                    </dd>
                  ) : null}
                </div>
                <div>
                  <dt className="text-muted-foreground">{tLog("ip")}</dt>
                  <dd className="mt-1 font-mono">{inspectLog.ip_address || "—"}</dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">{tLog("target")}</dt>
                  <dd className="mt-1">{formatAuditTarget(inspectLog, auditOptions)}</dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">{tLog("action")}</dt>
                  <dd className="mt-1 font-mono">{inspectLog.action}</dd>
                </div>
              </dl>
              <div className="space-y-1">
                <p className="text-xs text-muted-foreground">{tLog("rawJson")}</p>
                <pre className="max-h-80 overflow-auto rounded-[1rem] bg-paper-muted/40 p-3 font-mono text-xs leading-6 text-muted-foreground">
                  {JSON.stringify(inspectLog, null, 2)}
                </pre>
              </div>
            </div>
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}
