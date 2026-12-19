"use client";

import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import {
  AlertTriangle,
  Check,
  ChevronLeft,
  ChevronRight,
  Clock,
  Copy,
  Eye,
  RefreshCw,
  Trash2,
  X,
} from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import {
  useAdminErrorLogs,
  useAdminErrorLogDetail,
  useAdminErrorStats,
  adminDeleteErrorLog,
  adminDeleteErrorLogs,
  adminCleanupErrorLogs,
  type ErrorLog,
} from "@/hooks/use-admin-error-logs";
import { registerSessionReset } from "@/lib/session-reset";
import { toast } from "sonner";

const LEVEL_COLORS: Record<string, string> = {
  debug: "border-paper-border/70 bg-paper text-muted-foreground",
  info: "border-primary/20 bg-gold-soft/45 text-foreground",
  warning:
    "border-amber-500/30 bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-300",
  error:
    "border-red-500/25 bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300",
  critical:
    "border-purple-500/25 bg-purple-50 text-purple-700 dark:bg-purple-500/10 dark:text-purple-300",
};

const LEVELS = ["debug", "info", "warning", "error", "critical"] as const;
const SOURCES = ["backend", "ios", "web", "frontend"] as const;

const LEVEL_LABEL_KEYS: Record<string, string> = {
  debug: "levelDebug",
  info: "levelInfo",
  warning: "levelWarning",
  error: "levelError",
  critical: "levelCritical",
};

const SOURCE_LABEL_KEYS: Record<string, string> = {
  backend: "sourceBackend",
  ios: "sourceIos",
  web: "sourceWeb",
  frontend: "sourceFrontend",
};

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function parsePositivePageParam(raw: string | null): number {
  if (!raw) return 1;
  const parsed = Number.parseInt(raw, 10);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : 1;
}

function clampRetentionDays(raw: string): number {
  const parsed = Number.parseInt(raw, 10);
  if (!Number.isFinite(parsed)) return 30;
  return Math.max(1, Math.min(365, parsed));
}

export default function AdminErrorLogsPage() {
  return (
    <Suspense fallback={<div className="mx-auto max-w-6xl px-4 py-6"><Skeleton className="h-64 w-full rounded-[1.75rem]" /></div>}>
      <AdminErrorLogsPageInner />
    </Suspense>
  );
}

function AdminErrorLogsPageInner() {
  const locale = useLocale();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const t = useTranslations("admin");
  const tErr = useTranslations("admin.errorTable");
  const tCommon = useTranslations("common");
  const tPag = useTranslations("admin.pagination");

  const initialPage = parsePositivePageParam(searchParams.get("page"));
  const initialLevel = searchParams.get("level") ?? "";
  const initialSource = searchParams.get("source") ?? "";
  const initialPath = searchParams.get("path") ?? "";
  const initialQuery = searchParams.get("q") ?? "";
  const initialUserId = searchParams.get("user_id") ?? "";
  const initialRequestId = searchParams.get("request_id") ?? "";
  const initialStatusCode = searchParams.get("status_code") ?? "";
  const initialStartDate = searchParams.get("start_date") ?? "";
  const initialEndDate = searchParams.get("end_date") ?? "";

  const currentQs = searchParams.toString();
  const [prevExternalQs, setPrevExternalQs] = useState(currentQs);
  const [pendingReplaceQs, setPendingReplaceQs] = useState<string | null>(null);

  const [page, setPage] = useState(initialPage);
  const [levelFilter, setLevelFilter] = useState<string>(initialLevel);
  const [sourceFilter, setSourceFilter] = useState<string>(initialSource);
  const [pathInput, setPathInput] = useState(initialPath);
  const [pathFilter, setPathFilter] = useState(initialPath.trim());
  const [queryInput, setQueryInput] = useState(initialQuery);
  const [queryFilter, setQueryFilter] = useState(initialQuery.trim());
  const [userIdInput, setUserIdInput] = useState(initialUserId);
  const [userIdFilter, setUserIdFilter] = useState(initialUserId.trim());
  const [requestIdInput, setRequestIdInput] = useState(initialRequestId);
  const [requestIdFilter, setRequestIdFilter] = useState(initialRequestId.trim());
  const [statusCodeInput, setStatusCodeInput] = useState(initialStatusCode);
  const [statusCodeFilter, setStatusCodeFilter] = useState(initialStatusCode.trim());
  const [startDate, setStartDate] = useState(initialStartDate);
  const [endDate, setEndDate] = useState(initialEndDate);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [cleanupDaysInput, setCleanupDaysInput] = useState("30");
  const [cleanupConfirmOpen, setCleanupConfirmOpen] = useState(false);
  const [cleaningUp, setCleaningUp] = useState(false);
  const [deleteSelectedOpen, setDeleteSelectedOpen] = useState(false);
  const [deletingSelected, setDeletingSelected] = useState(false);
  const [deleteSingleOpen, setDeleteSingleOpen] = useState(false);
  const [deletingSingle, setDeletingSingle] = useState(false);
  const [copiedField, setCopiedField] = useState<"json" | "requestId" | "stack" | null>(null);
  const copiedTimerRef = useRef<number | null>(null);
  const sessionGenerationRef = useRef(0);

  if (currentQs !== prevExternalQs) {
    setPrevExternalQs(currentQs);
    if (currentQs === pendingReplaceQs) {
      setPendingReplaceQs(null);
    } else {
      setPendingReplaceQs(null);
      const nextPage = parsePositivePageParam(searchParams.get("page"));
      const nextLevel = searchParams.get("level") ?? "";
      const nextSource = searchParams.get("source") ?? "";
      const nextPath = searchParams.get("path") ?? "";
      const nextQuery = searchParams.get("q") ?? "";
      const nextUserId = searchParams.get("user_id") ?? "";
      const nextRequestId = searchParams.get("request_id") ?? "";
      const nextStatusCode = searchParams.get("status_code") ?? "";
      const nextStartDate = searchParams.get("start_date") ?? "";
      const nextEndDate = searchParams.get("end_date") ?? "";
      setPage(nextPage);
      setLevelFilter(nextLevel);
      setSourceFilter(nextSource);
      setPathInput(nextPath);
      setPathFilter(nextPath.trim());
      setQueryInput(nextQuery);
      setQueryFilter(nextQuery.trim());
      setUserIdInput(nextUserId);
      setUserIdFilter(nextUserId.trim());
      setRequestIdInput(nextRequestId);
      setRequestIdFilter(nextRequestId.trim());
      setStatusCodeInput(nextStatusCode);
      setStatusCodeFilter(nextStatusCode.trim());
      setStartDate(nextStartDate);
      setEndDate(nextEndDate);
    }
  }

  const latestFiltersRef = useRef({
    level: levelFilter,
    source: sourceFilter,
    path: pathFilter,
    q: queryFilter,
    userId: userIdFilter,
    requestId: requestIdFilter,
    statusCode: statusCodeFilter,
    startDate,
    endDate,
    page,
  });

  useEffect(() => {
    latestFiltersRef.current = {
      level: levelFilter,
      source: sourceFilter,
      path: pathFilter,
      q: queryFilter,
      userId: userIdFilter,
      requestId: requestIdFilter,
      statusCode: statusCodeFilter,
      startDate,
      endDate,
      page,
    };
  }, [
    levelFilter,
    sourceFilter,
    pathFilter,
    queryFilter,
    userIdFilter,
    requestIdFilter,
    statusCodeFilter,
    startDate,
    endDate,
    page,
  ]);

  const replaceErrorsQuery = useCallback(
    (
      overrides: Partial<{
        level: string;
        source: string;
        path: string;
        q: string;
        userId: string;
        requestId: string;
        statusCode: string;
        startDate: string;
        endDate: string;
        page: number;
      }>,
    ) => {
      const nextFilters = { ...latestFiltersRef.current, ...overrides };
      latestFiltersRef.current = nextFilters;
      const next = new URLSearchParams();
      if (nextFilters.level) next.set("level", nextFilters.level);
      if (nextFilters.source) next.set("source", nextFilters.source);
      if (nextFilters.path) next.set("path", nextFilters.path);
      if (nextFilters.q) next.set("q", nextFilters.q);
      if (nextFilters.userId) next.set("user_id", nextFilters.userId);
      if (nextFilters.requestId) next.set("request_id", nextFilters.requestId);
      if (nextFilters.statusCode) next.set("status_code", nextFilters.statusCode);
      if (nextFilters.startDate) next.set("start_date", nextFilters.startDate);
      if (nextFilters.endDate) next.set("end_date", nextFilters.endDate);
      if (nextFilters.page > 1) next.set("page", String(nextFilters.page));
      const nextQs = next.toString();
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

  const trimmedUserIdInput = userIdInput.trim();
  const userIdInvalid = trimmedUserIdInput.length > 0 && !UUID_PATTERN.test(trimmedUserIdInput);
  const trimmedStatusCodeInput = statusCodeInput.trim();
  const statusCodeInvalid =
    trimmedStatusCodeInput.length > 0 &&
    (!/^\d{3}$/.test(trimmedStatusCodeInput) ||
      Number.parseInt(trimmedStatusCodeInput, 10) < 100 ||
      Number.parseInt(trimmedStatusCodeInput, 10) > 599);

  useEffect(() => {
    const trimmed = pathInput.trim();
    const timer = window.setTimeout(() => {
      if (trimmed === latestFiltersRef.current.path) return;
      setPathFilter(trimmed);
      replaceErrorsQuery({ path: trimmed, page: 1 });
    }, 300);
    return () => window.clearTimeout(timer);
  }, [pathInput, replaceErrorsQuery]);

  useEffect(() => {
    const trimmed = queryInput.trim();
    const timer = window.setTimeout(() => {
      if (trimmed === latestFiltersRef.current.q) return;
      setQueryFilter(trimmed);
      replaceErrorsQuery({ q: trimmed, page: 1 });
    }, 300);
    return () => window.clearTimeout(timer);
  }, [queryInput, replaceErrorsQuery]);

  useEffect(() => {
    const trimmed = userIdInput.trim();
    if (trimmed.length > 0 && !UUID_PATTERN.test(trimmed)) return;
    const timer = window.setTimeout(() => {
      if (trimmed === latestFiltersRef.current.userId) return;
      setUserIdFilter(trimmed);
      replaceErrorsQuery({ userId: trimmed, page: 1 });
    }, 300);
    return () => window.clearTimeout(timer);
  }, [userIdInput, replaceErrorsQuery]);

  useEffect(() => {
    const trimmed = requestIdInput.trim();
    const timer = window.setTimeout(() => {
      if (trimmed === latestFiltersRef.current.requestId) return;
      setRequestIdFilter(trimmed);
      replaceErrorsQuery({ requestId: trimmed, page: 1 });
    }, 300);
    return () => window.clearTimeout(timer);
  }, [requestIdInput, replaceErrorsQuery]);

  useEffect(() => {
    const trimmed = statusCodeInput.trim();
    if (
      trimmed.length > 0 &&
      (!/^\d{3}$/.test(trimmed) ||
        Number.parseInt(trimmed, 10) < 100 ||
        Number.parseInt(trimmed, 10) > 599)
    ) {
      return;
    }
    const timer = window.setTimeout(() => {
      if (trimmed === latestFiltersRef.current.statusCode) return;
      setStatusCodeFilter(trimmed);
      replaceErrorsQuery({ statusCode: trimmed, page: 1 });
    }, 300);
    return () => window.clearTimeout(timer);
  }, [statusCodeInput, replaceErrorsQuery]);

  useEffect(() => {
    setSelectedIds(new Set());
  }, [
    page,
    levelFilter,
    sourceFilter,
    pathFilter,
    queryFilter,
    userIdFilter,
    requestIdFilter,
    statusCodeFilter,
    startDate,
    endDate,
  ]);

  const formatLevelLabel = (level: string) => {
    const key = LEVEL_LABEL_KEYS[level];
    return key ? tErr(key as Parameters<typeof tErr>[0]) : level;
  };

  const formatSourceLabel = (source: string) => {
    const key = SOURCE_LABEL_KEYS[source];
    return key ? tErr(key as Parameters<typeof tErr>[0]) : source;
  };

  const dateRangeInvalid = Boolean(startDate && endDate && startDate > endDate);

  const {
    data,
    loading,
    error: logsError,
    refetch,
  } = useAdminErrorLogs({
    page,
    per_page: 20,
    level: levelFilter || undefined,
    source: sourceFilter || undefined,
    path: pathFilter || undefined,
    user_id: userIdFilter || undefined,
    request_id: requestIdFilter || undefined,
    status_code: statusCodeFilter || undefined,
    q: queryFilter || undefined,
    start_date: startDate || undefined,
    end_date: endDate || undefined,
  });

  const {
    data: errorStats,
    loading: statsLoading,
    error: statsError,
    refetch: refetchStats,
  } = useAdminErrorStats();

  const {
    data: detail,
    loading: detailLoading,
    error: detailError,
  } = useAdminErrorLogDetail(selectedId);
  const totalPages = data ? Math.ceil(data.total / data.per_page) : 0;
  const resolvedCleanupDays = clampRetentionDays(cleanupDaysInput);

  useEffect(
    () =>
      registerSessionReset(() => {
        sessionGenerationRef.current += 1;
        setPage(1);
        setLevelFilter("");
        setSourceFilter("");
        setPathInput("");
        setPathFilter("");
        setQueryInput("");
        setQueryFilter("");
        setUserIdInput("");
        setUserIdFilter("");
        setRequestIdInput("");
        setRequestIdFilter("");
        setStatusCodeInput("");
        setStatusCodeFilter("");
        setStartDate("");
        setEndDate("");
        setSelectedId(null);
        setSelectedIds(new Set());
        setCleanupDaysInput("30");
        setCleanupConfirmOpen(false);
        setCleaningUp(false);
        setDeleteSelectedOpen(false);
        setDeletingSelected(false);
        setDeleteSingleOpen(false);
        setDeletingSingle(false);
        setCopiedField(null);
      }),
    [],
  );

  const hasActiveFilters = Boolean(
    levelFilter ||
      sourceFilter ||
      pathInput.trim() ||
      queryInput.trim() ||
      userIdInput.trim() ||
      requestIdInput.trim() ||
      statusCodeInput.trim() ||
      startDate ||
      endDate,
  );

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleDeleteSelected = async () => {
    if (selectedIds.size === 0 || deletingSelected) return;
    const sessionGeneration = sessionGenerationRef.current;
    setDeletingSelected(true);
    try {
      const res = await adminDeleteErrorLogs({ ids: Array.from(selectedIds) });
      if (sessionGeneration !== sessionGenerationRef.current) return;

      toast.success(tErr("deletedCount", { count: res.deleted }));
      setDeleteSelectedOpen(false);
      setSelectedIds(new Set());
      void refetch();
      void refetchStats();
    } catch (error) {
      if (sessionGeneration !== sessionGenerationRef.current) return;

      toast.error(resolveAdminErrorActionError(error, tCommon("deleteFailed")));
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        setDeletingSelected(false);
      }
    }
  };

  const handleCleanup = async () => {
    const days = clampRetentionDays(cleanupDaysInput);
    setCleanupDaysInput(String(days));
    const sessionGeneration = sessionGenerationRef.current;
    setCleaningUp(true);
    try {
      await adminCleanupErrorLogs(days);
      if (sessionGeneration !== sessionGenerationRef.current) return;

      setCleanupConfirmOpen(false);
      setSelectedIds(new Set());
      toast.success(tErr("cleanupSuccess"));
      void refetch();
      void refetchStats();
    } catch (error) {
      if (sessionGeneration !== sessionGenerationRef.current) return;

      toast.error(resolveAdminErrorActionError(error, tErr("cleanupFailed")));
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        setCleaningUp(false);
      }
    }
  };

  const handleCopyText = async (value: string, field: "json" | "requestId" | "stack") => {
    try {
      await navigator.clipboard.writeText(value);
      clearCopiedTimer();
      setCopiedField(field);
      toast.success(tCommon("copied"));
      copiedTimerRef.current = window.setTimeout(() => {
        copiedTimerRef.current = null;
        setCopiedField((current) => (current === field ? null : current));
      }, 2000);
    } catch {
      toast.error(tCommon("copyFailed"));
    }
  };

  const handleDeleteSingle = async () => {
    if (!detail || deletingSingle) return;
    const sessionGeneration = sessionGenerationRef.current;
    setDeletingSingle(true);
    try {
      await adminDeleteErrorLog(detail.id);
      if (sessionGeneration !== sessionGenerationRef.current) return;
      toast.success(tErr("deletedSingle"));
      setDeleteSingleOpen(false);
      setSelectedId(null);
      void refetch();
      void refetchStats();
    } catch (error) {
      if (sessionGeneration !== sessionGenerationRef.current) return;
      toast.error(resolveAdminErrorActionError(error, tCommon("deleteFailed")));
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        setDeletingSingle(false);
      }
    }
  };

  const pageError = logsError || statsError;

  return (
    <div className="mx-auto max-w-6xl space-y-5 px-4 py-5 md:px-6 md:py-6">
      <section className="paper-panel paper-shell rounded-[1.75rem] border-transparent bg-paper/80 px-5 py-5 shadow-none">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <h1 className="text-2xl font-semibold tracking-[0.01em]">{t("errorLogs")}</h1>
          <div className="flex flex-wrap items-center gap-2">
            {selectedIds.size > 0 ? (
              <Button
                variant="destructive"
                size="sm"
                onClick={() => setDeleteSelectedOpen(true)}
              >
                <Trash2 className="mr-1 size-4" aria-hidden="true" />
                {tErr("deleteSelected")} ({selectedIds.size})
              </Button>
            ) : null}
            <div className="paper-note flex items-center gap-2 rounded-full border-transparent px-3 py-1.5">
              <label
                htmlFor="error-cleanup-days"
                className="whitespace-nowrap text-xs text-muted-foreground"
              >
                {tErr("cleanupRetention")}
              </label>
              <Input
                id="error-cleanup-days"
                type="number"
                min={1}
                max={365}
                value={cleanupDaysInput}
                onChange={(e) => setCleanupDaysInput(e.target.value)}
                onBlur={() => setCleanupDaysInput(String(clampRetentionDays(cleanupDaysInput)))}
                aria-label={tErr("cleanupRetention")}
                className="h-8 w-16 text-xs tabular-nums"
              />
              <span className="text-xs text-muted-foreground">
                {tErr("cleanupDaysUnit")}
              </span>
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  setCleanupDaysInput(String(clampRetentionDays(cleanupDaysInput)));
                  setCleanupConfirmOpen(true);
                }}
                disabled={cleaningUp}
              >
                <Clock className="mr-1 size-4" aria-hidden="true" />
                {tErr("cleanup")}
              </Button>
            </div>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="paper-note rounded-[1.2rem] border-transparent px-3.5 py-3">
            <p className="text-xs text-muted-foreground">{tErr("totalErrors")}</p>
            <div className="mt-1.5">
              {statsLoading ? (
                <Skeleton className="h-6 w-12" />
              ) : (
                <p className="text-lg font-semibold tabular-nums">{errorStats?.total ?? 0}</p>
              )}
            </div>
          </div>
          <div className="paper-note rounded-[1.2rem] border-transparent px-3.5 py-3">
            <p className="text-xs text-muted-foreground">{tErr("last24h")}</p>
            <div className="mt-1.5">
              {statsLoading ? (
                <Skeleton className="h-6 w-12" />
              ) : (
                <p className="text-lg font-semibold tabular-nums">
                  {errorStats?.last_24h ?? 0}
                </p>
              )}
            </div>
          </div>
          <div className="paper-note rounded-[1.2rem] border-transparent px-3.5 py-3">
            <p className="text-xs text-muted-foreground">{tErr("levelError")}</p>
            <div className="mt-1.5">
              {statsLoading ? (
                <Skeleton className="h-6 w-12" />
              ) : (
                <p className="text-lg font-semibold tabular-nums">
                  {errorStats?.by_level?.error ?? 0}
                </p>
              )}
            </div>
          </div>
          <div className="paper-note rounded-[1.2rem] border-transparent px-3.5 py-3">
            <p className="text-xs text-muted-foreground">{tErr("levelCritical")}</p>
            <div className="mt-1.5">
              {statsLoading ? (
                <Skeleton className="h-6 w-12" />
              ) : (
                <p className="text-lg font-semibold tabular-nums">
                  {errorStats?.by_level?.critical ?? 0}
                </p>
              )}
            </div>
          </div>
        </div>
      </section>

      <section className="paper-note rounded-[1.75rem] border-transparent px-4 py-4 shadow-none">
        <div className="flex flex-wrap gap-2">
          <Select
            value={levelFilter || "all"}
            onValueChange={(v) => {
              const nextLevel = v === "all" ? "" : v;
              setLevelFilter(nextLevel);
              setPage(1);
              replaceErrorsQuery({ level: nextLevel, page: 1 });
            }}
          >
            <SelectTrigger className="w-[150px]" aria-label={tErr("allLevels")}>
              <SelectValue placeholder={tErr("allLevels")} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{tErr("allLevels")}</SelectItem>
              {LEVELS.map((l) => (
                <SelectItem key={l} value={l}>
                  {formatLevelLabel(l)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Select
            value={sourceFilter || "all"}
            onValueChange={(v) => {
              const nextSource = v === "all" ? "" : v;
              setSourceFilter(nextSource);
              setPage(1);
              replaceErrorsQuery({ source: nextSource, page: 1 });
            }}
          >
            <SelectTrigger className="w-[150px]" aria-label={tErr("allSources")}>
              <SelectValue placeholder={tErr("allSources")} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{tErr("allSources")}</SelectItem>
              {SOURCES.map((s) => (
                <SelectItem key={s} value={s}>
                  {formatSourceLabel(s)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Input
            placeholder={tErr("searchQuery")}
            value={queryInput}
            onChange={(e) => {
              setQueryInput(e.target.value);
              setPage(1);
            }}
            aria-label={tErr("searchQuery")}
            className="w-[200px]"
          />
          <Input
            placeholder={tErr("path")}
            value={pathInput}
            onChange={(e) => {
              setPathInput(e.target.value);
              setPage(1);
            }}
            aria-label={tErr("path")}
            className="w-[180px]"
          />
          <Input
            placeholder={tErr("userIdFilter")}
            value={userIdInput}
            onChange={(e) => {
              setUserIdInput(e.target.value);
              setPage(1);
            }}
            aria-label={tErr("userIdFilter")}
            aria-invalid={userIdInvalid ? "true" : undefined}
            aria-describedby={userIdInvalid ? "error-logs-user-id-error" : undefined}
            className="w-[210px] font-mono text-xs"
          />
          <Input
            placeholder={tErr("requestIdFilter")}
            value={requestIdInput}
            onChange={(e) => {
              setRequestIdInput(e.target.value);
              setPage(1);
            }}
            aria-label={tErr("requestIdFilter")}
            className="w-[170px] font-mono text-xs"
          />
          <Input
            type="number"
            min={100}
            max={599}
            placeholder={tErr("statusCodeFilter")}
            value={statusCodeInput}
            onChange={(e) => {
              setStatusCodeInput(e.target.value);
              setPage(1);
            }}
            aria-label={tErr("statusCodeFilter")}
            aria-invalid={statusCodeInvalid ? "true" : undefined}
            aria-describedby={statusCodeInvalid ? "error-logs-status-code-error" : undefined}
            className="w-[120px] tabular-nums"
          />
          <Input
            type="date"
            value={startDate}
            max={endDate || undefined}
            onChange={(e) => {
              const nextStart = e.target.value;
              setStartDate(nextStart);
              setPage(1);
              replaceErrorsQuery({ startDate: nextStart, page: 1 });
            }}
            aria-label={tErr("startDate")}
            aria-invalid={dateRangeInvalid ? "true" : undefined}
            aria-describedby={
              dateRangeInvalid ? "error-logs-date-range-error" : undefined
            }
            title={tErr("startDate")}
            className="w-[150px]"
          />
          <Input
            type="date"
            value={endDate}
            min={startDate || undefined}
            onChange={(e) => {
              const nextEnd = e.target.value;
              setEndDate(nextEnd);
              setPage(1);
              replaceErrorsQuery({ endDate: nextEnd, page: 1 });
            }}
            aria-label={tErr("endDate")}
            aria-invalid={dateRangeInvalid ? "true" : undefined}
            aria-describedby={
              dateRangeInvalid ? "error-logs-date-range-error" : undefined
            }
            title={tErr("endDate")}
            className="w-[150px]"
          />
          {hasActiveFilters ? (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="gap-1.5"
              onClick={() => {
                setLevelFilter("");
                setSourceFilter("");
                setPathInput("");
                setPathFilter("");
                setQueryInput("");
                setQueryFilter("");
                setUserIdInput("");
                setUserIdFilter("");
                setRequestIdInput("");
                setRequestIdFilter("");
                setStatusCodeInput("");
                setStatusCodeFilter("");
                setStartDate("");
                setEndDate("");
                setPage(1);
                replaceErrorsQuery({
                  level: "",
                  source: "",
                  path: "",
                  q: "",
                  userId: "",
                  requestId: "",
                  statusCode: "",
                  startDate: "",
                  endDate: "",
                  page: 1,
                });
              }}
            >
              <X className="size-3.5" aria-hidden="true" />
              {tErr("clearFilters")}
            </Button>
          ) : null}
        </div>
        {userIdInvalid ? (
          <p id="error-logs-user-id-error" role="alert" className="mt-2 text-xs text-destructive">
            {tErr("invalidUserId")}
          </p>
        ) : null}
        {statusCodeInvalid ? (
          <p id="error-logs-status-code-error" role="alert" className="mt-2 text-xs text-destructive">
            {tErr("invalidStatusCode")}
          </p>
        ) : null}
        {dateRangeInvalid ? (
          <p
            id="error-logs-date-range-error"
            role="alert"
            className="mt-2 text-xs text-destructive"
          >
            {tErr("invalidDateRange")}
          </p>
        ) : null}
      </section>

      {pageError ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-[1.25rem] border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
        >
          <span>{pageError}</span>
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              void refetch();
              void refetchStats();
            }}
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
                <AlertTriangle className="size-8 text-muted-foreground/60" aria-hidden="true" />
              </div>
              <p className="text-sm font-medium text-foreground">{tErr("noErrors")}</p>
            </div>
          ) : (
            <>
              <div className="hidden overflow-x-auto md:block">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-paper-border/60 text-left text-muted-foreground">
                      <th className="w-8 px-4 py-3">
                        <input
                          type="checkbox"
                          checked={
                            selectedIds.size === data.items.length &&
                            data.items.length > 0
                          }
                          onChange={(e) =>
                            e.target.checked
                              ? setSelectedIds(
                                  new Set(data.items.map((l: ErrorLog) => l.id)),
                                )
                              : setSelectedIds(new Set())
                          }
                          className="rounded"
                          aria-label={tErr("selectAll")}
                        />
                      </th>
                      <th className="px-4 py-3 font-medium">{tErr("time")}</th>
                      <th className="px-4 py-3 font-medium">{tErr("level")}</th>
                      <th className="px-4 py-3 font-medium">{tErr("source")}</th>
                      <th className="px-4 py-3 font-medium">{tErr("path")}</th>
                      <th className="px-4 py-3 font-medium">{tErr("message")}</th>
                      <th className="px-4 py-3 font-medium">{tErr("statusCode")}</th>
                      <th className="px-4 py-3 text-right font-medium">{tErr("detail")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((log: ErrorLog) => {
                      const selectRowLabel = tErr("selectRow", {
                        message: log.message,
                      });
                      const viewDetailLabel = tErr("viewDetail", {
                        message: log.message,
                      });

                      return (
                        <tr
                          key={log.id}
                          className="border-b border-paper-border/45 transition-colors hover:bg-paper-muted/35"
                        >
                          <td className="px-4 py-4">
                            <input
                              type="checkbox"
                              checked={selectedIds.has(log.id)}
                              onChange={() => toggleSelect(log.id)}
                              className="rounded"
                              aria-label={selectRowLabel}
                              title={selectRowLabel}
                            />
                          </td>
                          <td className="whitespace-nowrap px-4 py-4 text-xs text-muted-foreground">
                            {new Date(log.created_at).toLocaleString(locale)}
                          </td>
                          <td className="px-4 py-4">
                            <Badge
                              variant="outline"
                              className={LEVEL_COLORS[log.level] || ""}
                            >
                              {formatLevelLabel(log.level)}
                            </Badge>
                          </td>
                          <td className="px-4 py-4 text-xs text-muted-foreground">
                            {formatSourceLabel(log.source)}
                          </td>
                          <td className="max-w-[180px] truncate px-4 py-4 font-mono text-xs text-muted-foreground">
                            {log.path || "—"}
                          </td>
                          <td className="max-w-[320px] truncate px-4 py-4 text-xs text-muted-foreground">
                            {log.message}
                          </td>
                          <td className="px-4 py-4 font-mono text-xs text-muted-foreground">
                            {log.status_code ?? "—"}
                          </td>
                          <td className="px-4 py-4 text-right">
                            <Button
                              variant="ghost"
                              size="sm"
                              className="h-8 px-2 text-xs"
                              onClick={() => setSelectedId(log.id)}
                              aria-label={viewDetailLabel}
                              title={viewDetailLabel}
                            >
                              <Eye className="mr-1 size-3.5" aria-hidden="true" />
                              {tErr("detail")}
                            </Button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <div
                className="divide-y divide-paper-border/45 md:hidden"
                role="list"
                aria-label={tErr("compactList")}
              >
                {data.items.map((log: ErrorLog) => {
                  const selectRowLabel = tErr("selectRow", {
                    message: log.message,
                  });
                  const viewDetailLabel = tErr("viewDetail", {
                    message: log.message,
                  });

                  return (
                    <div
                      key={log.id}
                      className="space-y-3 px-4 py-4 active:bg-paper-muted/35"
                      role="listitem"
                    >
                      <div className="flex items-center justify-between gap-3">
                        <Badge
                          variant="outline"
                          className={LEVEL_COLORS[log.level] || ""}
                        >
                          {formatLevelLabel(log.level)}
                        </Badge>
                        <span className="rounded-full bg-paper-muted/55 px-2.5 py-1 text-[11px] text-muted-foreground">
                          {new Date(log.created_at).toLocaleString(locale)}
                        </span>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {formatSourceLabel(log.source)} · {log.path || "—"}
                      </p>
                      <p className="text-sm">{log.message}</p>
                      <div className="flex items-center justify-between gap-3">
                        <label className="inline-flex items-center gap-2 text-xs text-muted-foreground">
                          <input
                            type="checkbox"
                            checked={selectedIds.has(log.id)}
                            onChange={() => toggleSelect(log.id)}
                            className="rounded"
                            aria-label={selectRowLabel}
                            title={selectRowLabel}
                          />
                          {tErr("select")}
                        </label>
                        <Button
                          variant="ghost"
                          size="sm"
                          className="h-8 px-2 text-xs"
                          onClick={() => setSelectedId(log.id)}
                          aria-label={viewDetailLabel}
                          title={viewDetailLabel}
                        >
                          <Eye className="mr-1 size-3.5" aria-hidden="true" />
                          {tErr("detail")}
                        </Button>
                      </div>
                    </div>
                  );
                })}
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
                        replaceErrorsQuery({ page: nextPage });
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
                        replaceErrorsQuery({ page: nextPage });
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
        open={!!selectedId}
        onOpenChange={(open) => {
          if (!open) {
            clearCopiedTimer();
            setSelectedId(null);
            setCopiedField(null);
          }
        }}
      >
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>{tErr("detail")}</DialogTitle>
            <DialogDescription>
              {detail?.path || tErr("message")}
            </DialogDescription>
          </DialogHeader>
          {detailLoading ? (
            <Skeleton className="h-32 w-full" />
          ) : detailError ? (
            <div
              role="alert"
              className="rounded-[1rem] border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
            >
              {detailError}
            </div>
          ) : detail ? (
            <div className="space-y-4 text-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="h-8 gap-1.5 text-xs"
                    onClick={() =>
                      void handleCopyText(JSON.stringify(detail, null, 2), "json")
                    }
                  >
                    {copiedField === "json" ? (
                      <Check className="size-3.5 text-moss" aria-hidden="true" />
                    ) : (
                      <Copy className="size-3.5" aria-hidden="true" />
                    )}
                    {copiedField === "json" ? tCommon("copied") : tErr("copyJson")}
                  </Button>
                  {detail.request_id ? (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      className="h-8 gap-1.5 text-xs"
                      onClick={() =>
                        void handleCopyText(detail.request_id ?? "", "requestId")
                      }
                    >
                      {copiedField === "requestId" ? (
                        <Check className="size-3.5 text-moss" aria-hidden="true" />
                      ) : (
                        <Copy className="size-3.5" aria-hidden="true" />
                      )}
                      {copiedField === "requestId"
                        ? tCommon("copied")
                        : tErr("copyRequestId")}
                    </Button>
                  ) : null}
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-8 gap-1.5 border-destructive/30 text-xs text-destructive hover:bg-destructive/10 hover:text-destructive"
                  onClick={() => setDeleteSingleOpen(true)}
                  disabled={deletingSingle}
                >
                  <Trash2 className="size-3.5" aria-hidden="true" />
                  {tErr("deleteSingle")}
                </Button>
              </div>

              <div className="space-y-1">
                <p className="text-xs text-muted-foreground">{tErr("message")}</p>
                <p className="break-words font-medium">{detail.message}</p>
              </div>

              <dl className="grid gap-3 rounded-[1rem] bg-paper-muted/40 p-3.5 text-xs sm:grid-cols-2">
                <div>
                  <dt className="text-muted-foreground">{tErr("level")}</dt>
                  <dd className="mt-1">
                    <Badge
                      variant="outline"
                      className={LEVEL_COLORS[detail.level] || ""}
                    >
                      {formatLevelLabel(detail.level)}
                    </Badge>
                  </dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">{tErr("source")}</dt>
                  <dd className="mt-1 font-medium">
                    {formatSourceLabel(detail.source)}
                  </dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">{tErr("time")}</dt>
                  <dd className="mt-1 tabular-nums">
                    {new Date(detail.created_at).toLocaleString(locale)}
                  </dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">{tErr("statusCode")}</dt>
                  <dd className="mt-1 font-mono">
                    {detail.method ? `${detail.method} ` : ""}
                    {detail.status_code ?? "—"}
                  </dd>
                </div>
                <div className="sm:col-span-2">
                  <dt className="text-muted-foreground">{tErr("path")}</dt>
                  <dd className="mt-1 break-all font-mono">
                    {detail.path || "—"}
                  </dd>
                </div>
                {detail.request_id ? (
                  <div>
                    <dt className="text-muted-foreground">{tErr("requestId")}</dt>
                    <dd className="mt-1 break-all font-mono">
                      {detail.request_id}
                    </dd>
                  </div>
                ) : null}
                {detail.user_id ? (
                  <div>
                    <dt className="text-muted-foreground">{tErr("userId")}</dt>
                    <dd className="mt-1 break-all font-mono">{detail.user_id}</dd>
                  </div>
                ) : null}
                {detail.ip_address ? (
                  <div>
                    <dt className="text-muted-foreground">{tErr("ip")}</dt>
                    <dd className="mt-1 font-mono">{detail.ip_address}</dd>
                  </div>
                ) : null}
                {detail.user_agent ? (
                  <div className="sm:col-span-2">
                    <dt className="text-muted-foreground">{tErr("userAgent")}</dt>
                    <dd className="mt-1 break-words text-muted-foreground">
                      {detail.user_agent}
                    </dd>
                  </div>
                ) : null}
              </dl>

              {detail.stack_trace ? (
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between">
                    <p className="text-xs text-muted-foreground">
                      {tErr("stackTrace")}
                    </p>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="h-7 gap-1 px-2 text-xs"
                      onClick={() =>
                        void handleCopyText(detail.stack_trace ?? "", "stack")
                      }
                    >
                      {copiedField === "stack" ? (
                        <Check className="size-3.5 text-moss" aria-hidden="true" />
                      ) : (
                        <Copy className="size-3.5" aria-hidden="true" />
                      )}
                      {copiedField === "stack" ? tCommon("copied") : tCommon("copy")}
                    </Button>
                  </div>
                  <pre className="max-h-72 overflow-auto rounded-[1rem] bg-paper-muted/50 p-3 text-xs leading-6">
                    {detail.stack_trace}
                  </pre>
                </div>
              ) : null}

              {detail.context && Object.keys(detail.context).length > 0 ? (
                <div className="space-y-1">
                  <p className="text-xs text-muted-foreground">{tErr("context")}</p>
                  <pre className="max-h-60 overflow-auto rounded-[1rem] bg-paper-muted/40 p-3 text-xs leading-6 text-muted-foreground">
                    {JSON.stringify(detail.context, null, 2)}
                  </pre>
                </div>
              ) : null}

              <div className="space-y-1">
                <p className="text-xs text-muted-foreground">{tErr("rawJson")}</p>
                <pre className="max-h-60 overflow-auto rounded-[1rem] bg-paper-muted/40 p-3 font-mono text-xs leading-6 text-muted-foreground">
                  {JSON.stringify(detail, null, 2)}
                </pre>
              </div>
            </div>
          ) : null}
        </DialogContent>
      </Dialog>

      <AlertDialog
        open={deleteSingleOpen}
        onOpenChange={(open) => {
          if (!deletingSingle) setDeleteSingleOpen(open);
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tErr("deleteSingle")}</AlertDialogTitle>
            <AlertDialogDescription>
              {tErr("deleteSingleConfirm")}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deletingSingle}>
              {tCommon("cancel")}
            </AlertDialogCancel>
            <AlertDialogAction
              onClick={(event) => {
                event.preventDefault();
                void handleDeleteSingle();
              }}
              disabled={deletingSingle}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {deletingSingle ? tCommon("deleting") : tCommon("delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <AlertDialog
        open={deleteSelectedOpen}
        onOpenChange={(open) => {
          if (!deletingSelected) {
            setDeleteSelectedOpen(open);
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tErr("deleteSelected")}</AlertDialogTitle>
            <AlertDialogDescription>
              {tErr("deleteSelectedConfirm", { count: selectedIds.size })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deletingSelected}>
              {tCommon("cancel")}
            </AlertDialogCancel>
            <AlertDialogAction
              onClick={(event) => {
                event.preventDefault();
                void handleDeleteSelected();
              }}
              disabled={deletingSelected}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {deletingSelected ? tCommon("deleting") : tCommon("delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <AlertDialog
        open={cleanupConfirmOpen}
        onOpenChange={(open) => {
          if (!cleaningUp) {
            setCleanupConfirmOpen(open);
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tErr("cleanup")}</AlertDialogTitle>
            <AlertDialogDescription>
              {tErr("cleanupConfirm", { days: resolvedCleanupDays })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={cleaningUp}>
              {tCommon("cancel")}
            </AlertDialogCancel>
            <AlertDialogAction
              onClick={(event) => {
                event.preventDefault();
                void handleCleanup();
              }}
              disabled={cleaningUp}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {tCommon("confirm")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}

function resolveAdminErrorActionError(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}
