"use client";

import { useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { AlertTriangle, ChevronLeft, ChevronRight, Clock, Eye, Trash2 } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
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
import { useAdminErrorLogs, useAdminErrorLogDetail, adminDeleteErrorLogs, adminCleanupErrorLogs, type ErrorLog } from "@/hooks/use-admin-error-logs";
import { registerSessionReset } from "@/lib/session-reset";
import { toast } from "sonner";

const LEVEL_COLORS: Record<string, string> = {
  debug: "border-paper-border/70 bg-paper text-muted-foreground",
  info: "border-primary/20 bg-gold-soft/45 text-foreground",
  warning: "border-amber-500/30 bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-300",
  error: "border-red-500/25 bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300",
  critical: "border-purple-500/25 bg-purple-50 text-purple-700 dark:bg-purple-500/10 dark:text-purple-300",
};

const LEVELS = ["debug", "info", "warning", "error", "critical"] as const;
const SOURCES = ["backend", "frontend"] as const;

const LEVEL_LABEL_KEYS: Record<string, string> = {
  debug: "levelDebug",
  info: "levelInfo",
  warning: "levelWarning",
  error: "levelError",
  critical: "levelCritical",
};

const SOURCE_LABEL_KEYS: Record<string, string> = {
  backend: "sourceBackend",
  frontend: "sourceFrontend",
};

export default function AdminErrorLogsPage() {
  const t = useTranslations("admin");
  const tErr = useTranslations("admin.errorTable");
  const tCommon = useTranslations("common");
  const tPag = useTranslations("admin.pagination");

  const [page, setPage] = useState(1);
  const [levelFilter, setLevelFilter] = useState<string>("");
  const [sourceFilter, setSourceFilter] = useState<string>("");
  const [pathFilter, setPathFilter] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [cleanupDays, setCleanupDays] = useState(30);
  const [cleanupConfirmOpen, setCleanupConfirmOpen] = useState(false);
  const [cleaningUp, setCleaningUp] = useState(false);
  const sessionGenerationRef = useRef(0);

  const formatLevelLabel = (level: string) => {
    const key = LEVEL_LABEL_KEYS[level];
    return key ? tErr(key as Parameters<typeof tErr>[0]) : level;
  };

  const formatSourceLabel = (source: string) => {
    const key = SOURCE_LABEL_KEYS[source];
    return key ? tErr(key as Parameters<typeof tErr>[0]) : source;
  };

  const { data, loading, refetch } = useAdminErrorLogs({
    page,
    per_page: 20,
    level: levelFilter || undefined,
    source: sourceFilter || undefined,
    path: pathFilter || undefined,
  });

  const { data: detail, loading: detailLoading, error: detailError } = useAdminErrorLogDetail(selectedId);
  const totalPages = data ? Math.ceil(data.total / data.per_page) : 0;

  useEffect(
    () =>
      registerSessionReset(() => {
        sessionGenerationRef.current += 1;
        setPage(1);
        setLevelFilter("");
        setSourceFilter("");
        setPathFilter("");
        setSelectedId(null);
        setSelectedIds(new Set());
        setCleanupDays(30);
        setCleanupConfirmOpen(false);
        setCleaningUp(false);
      }),
    [],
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
    if (selectedIds.size === 0) return;
    const sessionGeneration = sessionGenerationRef.current;
    try {
      const res = await adminDeleteErrorLogs({ ids: Array.from(selectedIds) });
      if (sessionGeneration !== sessionGenerationRef.current) return;

      toast.success(tErr("deletedCount", { count: res.deleted }));
      setSelectedIds(new Set());
      void refetch();
    } catch (error) {
      if (sessionGeneration !== sessionGenerationRef.current) return;

      toast.error(resolveAdminErrorActionError(error, tCommon("deleteFailed")));
    }
  };

  const handleCleanup = async () => {
    const sessionGeneration = sessionGenerationRef.current;
    setCleaningUp(true);
    try {
      await adminCleanupErrorLogs(cleanupDays);
      if (sessionGeneration !== sessionGenerationRef.current) return;

      setCleanupConfirmOpen(false);
      setSelectedIds(new Set());
      toast.success(tErr("cleanupSuccess"));
      void refetch();
    } catch (error) {
      if (sessionGeneration !== sessionGenerationRef.current) return;

      toast.error(resolveAdminErrorActionError(error, tErr("cleanupFailed")));
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        setCleaningUp(false);
      }
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-5 px-4 py-5 md:px-6 md:py-6">
      <section className="paper-panel paper-shell rounded-[1.75rem] border-transparent bg-paper/80 px-5 py-5 shadow-none">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <h1 className="text-2xl font-semibold tracking-[0.01em]">{t("errorLogs")}</h1>
          <div className="flex flex-wrap items-center gap-2">
            {selectedIds.size > 0 ? (
              <Button variant="destructive" size="sm" onClick={handleDeleteSelected}>
                <Trash2 className="mr-1 size-4" />
                {tErr("deleteSelected")} ({selectedIds.size})
              </Button>
            ) : null}
            <div className="paper-note flex items-center gap-2 rounded-full border-transparent px-3 py-1.5">
              <label
                htmlFor="error-cleanup-days"
                className="text-xs whitespace-nowrap text-muted-foreground"
              >
                {tErr("cleanupRetention")}
              </label>
              <Input
                id="error-cleanup-days"
                type="number"
                min={1}
                max={365}
                value={cleanupDays}
                onChange={(e) => setCleanupDays(Math.max(1, Math.min(365, Number(e.target.value) || 30)))}
                aria-label={tErr("cleanupRetention")}
                className="h-8 w-16 text-xs tabular-nums"
              />
              <span className="text-xs text-muted-foreground">{tErr("cleanupDaysUnit")}</span>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setCleanupConfirmOpen(true)}
                disabled={cleaningUp}
              >
                <Clock className="mr-1 size-4" />
                {tErr("cleanup")}
              </Button>
            </div>
          </div>
        </div>
      </section>

      <section className="paper-note rounded-[1.75rem] border-transparent px-4 py-4 shadow-none">
        <div className="flex flex-wrap gap-2">
          <Select value={levelFilter} onValueChange={(v) => { setLevelFilter(v === "all" ? "" : v); setPage(1); }}>
            <SelectTrigger className="w-[160px]" aria-label={tErr("allLevels")}><SelectValue placeholder={tErr("allLevels")} /></SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{tErr("allLevels")}</SelectItem>
              {LEVELS.map((l) => <SelectItem key={l} value={l}>{formatLevelLabel(l)}</SelectItem>)}
            </SelectContent>
          </Select>
          <Select value={sourceFilter} onValueChange={(v) => { setSourceFilter(v === "all" ? "" : v); setPage(1); }}>
            <SelectTrigger className="w-[160px]" aria-label={tErr("allSources")}><SelectValue placeholder={tErr("allSources")} /></SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{tErr("allSources")}</SelectItem>
              {SOURCES.map((s) => <SelectItem key={s} value={s}>{formatSourceLabel(s)}</SelectItem>)}
            </SelectContent>
          </Select>
          <Input
            placeholder={tErr("path")}
            value={pathFilter}
            onChange={(e) => { setPathFilter(e.target.value); setPage(1); }}
            aria-label={tErr("path")}
            className="w-[220px]"
          />
        </div>
      </section>

      <Card className="rounded-[1.75rem] border-paper-border/25 bg-paper/80 shadow-none">
        <CardContent className="p-0">
          {loading ? (
            <div className="space-y-3 p-4">{Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-12 w-full" />)}</div>
          ) : !data?.items.length ? (
            <div className="flex flex-col items-center justify-center gap-3 py-16">
              <div className="flex h-16 w-16 items-center justify-center rounded-[1.35rem] bg-paper-muted/55 text-muted-foreground">
                <AlertTriangle className="size-8 text-muted-foreground/60" />
              </div>
              <p className="text-sm font-medium text-foreground">{tErr("noErrors")}</p>
            </div>
          ) : (
            <>
              <div className="hidden md:block overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-paper-border/60 text-left text-muted-foreground">
                      <th className="w-8 px-4 py-3">
                        <input
                          type="checkbox"
                          checked={selectedIds.size === data.items.length && data.items.length > 0}
                          onChange={(e) => e.target.checked ? setSelectedIds(new Set(data.items.map((l: ErrorLog) => l.id))) : setSelectedIds(new Set())}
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
                      const selectRowLabel = tErr("selectRow", { message: log.message });
                      const viewDetailLabel = tErr("viewDetail", { message: log.message });

                      return (
                        <tr key={log.id} className="border-b border-paper-border/45 transition-colors hover:bg-paper-muted/35">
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
                          <td className="px-4 py-4 text-xs text-muted-foreground whitespace-nowrap">{new Date(log.created_at).toLocaleString()}</td>
                          <td className="px-4 py-4"><Badge variant="outline" className={LEVEL_COLORS[log.level] || ""}>{formatLevelLabel(log.level)}</Badge></td>
                          <td className="px-4 py-4 text-xs text-muted-foreground">{formatSourceLabel(log.source)}</td>
                          <td className="px-4 py-4 max-w-[180px] truncate font-mono text-xs text-muted-foreground">{log.path || "—"}</td>
                          <td className="px-4 py-4 max-w-[320px] truncate text-xs text-muted-foreground">{log.message}</td>
                          <td className="px-4 py-4 font-mono text-xs text-muted-foreground">{log.status_code ?? "—"}</td>
                          <td className="px-4 py-4 text-right">
                            <Button
                              variant="ghost"
                              size="sm"
                              className="h-8 px-2 text-xs"
                              onClick={() => setSelectedId(log.id)}
                              aria-label={viewDetailLabel}
                              title={viewDetailLabel}
                            >
                              <Eye className="mr-1 size-3.5" />
                              {tErr("detail")}
                            </Button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <div className="divide-y divide-paper-border/45 md:hidden" role="list" aria-label={tErr("compactList")}>
                {data.items.map((log: ErrorLog) => {
                  const selectRowLabel = tErr("selectRow", { message: log.message });
                  const viewDetailLabel = tErr("viewDetail", { message: log.message });

                  return (
                    <div key={log.id} className="space-y-3 px-4 py-4 active:bg-paper-muted/35" role="listitem">
                      <div className="flex items-center justify-between gap-3">
                        <Badge variant="outline" className={LEVEL_COLORS[log.level] || ""}>{formatLevelLabel(log.level)}</Badge>
                        <span className="rounded-full bg-paper-muted/55 px-2.5 py-1 text-[11px] text-muted-foreground">{new Date(log.created_at).toLocaleString()}</span>
                      </div>
                      <p className="text-xs text-muted-foreground">{formatSourceLabel(log.source)} · {log.path || "—"}</p>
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
                          <Eye className="mr-1 size-3.5" />
                          {tErr("detail")}
                        </Button>
                      </div>
                    </div>
                  );
                })}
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

      <Dialog open={!!selectedId} onOpenChange={(open) => !open && setSelectedId(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{tErr("detail")}</DialogTitle>
            <DialogDescription>
              {detail?.path || tErr("message")}
            </DialogDescription>
          </DialogHeader>
          {detailLoading ? (
            <Skeleton className="h-32 w-full" />
          ) : detailError ? (
            <div role="alert" className="rounded-[1rem] border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">
              {detailError}
            </div>
          ) : detail ? (
            <div className="space-y-4 text-sm">
              <div className="space-y-1">
                <p className="text-xs text-muted-foreground">{tErr("message")}</p>
                <p>{detail.message}</p>
              </div>
              {detail.stack_trace ? (
                <div className="space-y-1">
                  <p className="text-xs text-muted-foreground">{tErr("stackTrace")}</p>
                  <pre className="max-h-80 overflow-auto rounded-[1rem] bg-paper-muted/50 p-3 text-xs leading-6">{detail.stack_trace}</pre>
                </div>
              ) : null}
              <pre className="max-h-80 overflow-auto rounded-[1rem] bg-paper-muted/40 p-3 text-xs leading-6 text-muted-foreground">{JSON.stringify(detail, null, 2)}</pre>
            </div>
          ) : null}
        </DialogContent>
      </Dialog>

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
              {tErr("cleanupConfirm", { days: cleanupDays })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={cleaningUp}>{tCommon("cancel")}</AlertDialogCancel>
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
