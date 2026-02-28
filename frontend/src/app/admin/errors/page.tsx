"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { AlertTriangle, ChevronLeft, ChevronRight, Trash2, Clock } from "lucide-react";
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
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  useAdminErrorLogs,
  useAdminErrorLogDetail,
  adminDeleteErrorLogs,
  adminCleanupErrorLogs,
  type ErrorLog,
} from "@/hooks/use-admin-error-logs";
import { toast } from "sonner";

const LEVEL_COLORS: Record<string, string> = {
  debug: "border-gray-500/30 text-gray-600 dark:text-gray-400",
  info: "border-blue-500/30 text-blue-600 dark:text-blue-400",
  warning: "border-amber-500/30 text-amber-600 dark:text-amber-400",
  error: "border-red-500/30 text-red-600 dark:text-red-400",
  critical: "border-purple-500/30 text-purple-600 dark:text-purple-400",
};

const LEVELS = ["debug", "info", "warning", "error", "critical"] as const;
const SOURCES = ["backend", "frontend"] as const;

export default function AdminErrorLogsPage() {
  const t = useTranslations("admin");
  const tErr = useTranslations("admin.errorTable");
  const tPag = useTranslations("admin.pagination");

  const [page, setPage] = useState(1);
  const [levelFilter, setLevelFilter] = useState<string>("");
  const [sourceFilter, setSourceFilter] = useState<string>("");
  const [pathFilter, setPathFilter] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [cleanupDays, setCleanupDays] = useState(30);

  const { data, loading, refetch } = useAdminErrorLogs({
    page,
    per_page: 20,
    level: levelFilter || undefined,
    source: sourceFilter || undefined,
    path: pathFilter || undefined,
  });

  const { data: detail, loading: detailLoading } = useAdminErrorLogDetail(selectedId);

  const totalPages = data ? Math.ceil(data.total / data.per_page) : 0;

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
    try {
      const res = await adminDeleteErrorLogs({ ids: Array.from(selectedIds) });
      toast.success(`${res.deleted} deleted`);
      setSelectedIds(new Set());
      refetch();
    } catch {
      toast.error("Delete failed");
    }
  };

  const handleCleanup = async () => {
    try {
      await adminCleanupErrorLogs(cleanupDays);
      toast.success(tErr("cleanupSuccess"));
    } catch {
      toast.error("Cleanup failed");
    }
  };

  return (
    <div className="p-4 md:p-6 space-y-4 max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between gap-4 flex-wrap">
        <h1 className="text-2xl font-bold tracking-tight">{t("errorLogs")}</h1>
        <div className="flex items-center gap-2 flex-wrap">
          {selectedIds.size > 0 && (
            <Button variant="destructive" size="sm" onClick={handleDeleteSelected}>
              <Trash2 className="size-4 mr-1" />
              {tErr("deleteSelected")} ({selectedIds.size})
            </Button>
          )}
          <div className="flex items-center gap-1">
            <Input
              type="number"
              min={1}
              max={365}
              value={cleanupDays}
              onChange={(e) => setCleanupDays(Number(e.target.value) || 30)}
              className="w-20 h-8 text-xs"
            />
            <Button variant="outline" size="sm" onClick={handleCleanup}>
              <Clock className="size-4 mr-1" />
              {tErr("cleanup")}
            </Button>
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="flex gap-2 flex-wrap">
        <Select
          value={levelFilter}
          onValueChange={(v) => { setLevelFilter(v === "all" ? "" : v); setPage(1); }}
        >
          <SelectTrigger className="w-[160px]">
            <SelectValue placeholder={tErr("allLevels")} />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">{tErr("allLevels")}</SelectItem>
            {LEVELS.map((l) => (
              <SelectItem key={l} value={l}>
                {tErr(`level${l.charAt(0).toUpperCase() + l.slice(1)}` as Parameters<typeof tErr>[0])}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Select
          value={sourceFilter}
          onValueChange={(v) => { setSourceFilter(v === "all" ? "" : v); setPage(1); }}
        >
          <SelectTrigger className="w-[160px]">
            <SelectValue placeholder={tErr("allSources")} />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">{tErr("allSources")}</SelectItem>
            {SOURCES.map((s) => (
              <SelectItem key={s} value={s}>
                {tErr(`source${s.charAt(0).toUpperCase() + s.slice(1)}` as Parameters<typeof tErr>[0])}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Input
          placeholder={tErr("path")}
          value={pathFilter}
          onChange={(e) => { setPathFilter(e.target.value); setPage(1); }}
          className="w-[200px]"
        />
      </div>

      {/* Table */}
      <Card className="border-border/50 bg-card/50 backdrop-blur-sm">
        <CardContent className="p-0">
          {loading ? (
            <div className="p-4 space-y-3">
              {Array.from({ length: 8 }).map((_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : !data?.items.length ? (
            <div className="flex flex-col items-center justify-center py-16 gap-3">
              <AlertTriangle className="size-10 text-muted-foreground/50" />
              <p className="text-sm text-muted-foreground">{tErr("noErrors")}</p>
            </div>
          ) : (
            <>
              {/* Desktop table */}
              <div className="hidden md:block overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border/50">
                      <th className="w-8 px-4 py-3">
                        <input
                          type="checkbox"
                          checked={selectedIds.size === data.items.length && data.items.length > 0}
                          onChange={(e) => {
                            if (e.target.checked) {
                              setSelectedIds(new Set(data.items.map((l: ErrorLog) => l.id)));
                            } else {
                              setSelectedIds(new Set());
                            }
                          }}
                          className="rounded"
                        />
                      </th>
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tErr("time")}</th>
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tErr("level")}</th>
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tErr("source")}</th>
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tErr("path")}</th>
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tErr("message")}</th>
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tErr("statusCode")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((log: ErrorLog) => (
                      <tr
                        key={log.id}
                        className="border-b border-border/30 hover:bg-muted/30 transition-colors cursor-pointer"
                        onClick={() => setSelectedId(log.id)}
                      >
                        <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                          <input
                            type="checkbox"
                            checked={selectedIds.has(log.id)}
                            onChange={() => toggleSelect(log.id)}
                            className="rounded"
                          />
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground whitespace-nowrap">
                          {new Date(log.created_at).toLocaleString()}
                        </td>
                        <td className="px-4 py-3">
                          <Badge variant="outline" className={LEVEL_COLORS[log.level] || ""}>
                            {log.level}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">{log.source}</td>
                        <td className="px-4 py-3 text-xs text-muted-foreground max-w-[160px] truncate font-mono">
                          {log.path || "—"}
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground max-w-[300px] truncate">
                          {log.message}
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground font-mono">
                          {log.status_code ?? "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Mobile cards */}
              <div className="md:hidden divide-y divide-border/30">
                {data.items.map((log: ErrorLog) => (
                  <div
                    key={log.id}
                    className="p-4 space-y-2 cursor-pointer active:bg-muted/30"
                    onClick={() => setSelectedId(log.id)}
                  >
                    <div className="flex items-center justify-between">
                      <Badge variant="outline" className={LEVEL_COLORS[log.level] || ""}>
                        {log.level}
                      </Badge>
                      <span className="text-xs text-muted-foreground">
                        {new Date(log.created_at).toLocaleString()}
                      </span>
                    </div>
                    <p className="text-sm truncate">{log.message}</p>
                    <div className="flex items-center gap-2 text-xs text-muted-foreground">
                      <span>{log.source}</span>
                      {log.path && <span className="font-mono truncate">{log.path}</span>}
                      {log.status_code && <span className="font-mono">{log.status_code}</span>}
                    </div>
                  </div>
                ))}
              </div>

              {/* Pagination */}
              {totalPages > 1 && (
                <div className="flex items-center justify-between px-4 py-3 border-t border-border/50">
                  <span className="text-xs text-muted-foreground">
                    {tPag("page", { current: page, total: totalPages })}
                  </span>
                  <div className="flex gap-1">
                    <Button variant="outline" size="icon" className="h-8 w-8" disabled={page <= 1} onClick={() => setPage(page - 1)}>
                      <ChevronLeft className="size-4" />
                    </Button>
                    <Button variant="outline" size="icon" className="h-8 w-8" disabled={page >= totalPages} onClick={() => setPage(page + 1)}>
                      <ChevronRight className="size-4" />
                    </Button>
                  </div>
                </div>
              )}
            </>
          )}
        </CardContent>
      </Card>

      {/* Detail Dialog */}
      <Dialog open={!!selectedId} onOpenChange={(open) => { if (!open) setSelectedId(null); }}>
        <DialogContent className="max-w-2xl max-h-[80vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>{tErr("detail")}</DialogTitle>
          </DialogHeader>
          {detailLoading ? (
            <div className="space-y-3">
              {Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="h-6 w-full" />
              ))}
            </div>
          ) : detail ? (
            <div className="space-y-4 text-sm">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <p className="text-muted-foreground text-xs">{tErr("level")}</p>
                  <Badge variant="outline" className={LEVEL_COLORS[detail.level] || ""}>{detail.level}</Badge>
                </div>
                <div>
                  <p className="text-muted-foreground text-xs">{tErr("source")}</p>
                  <p>{detail.source}</p>
                </div>
                <div>
                  <p className="text-muted-foreground text-xs">{tErr("time")}</p>
                  <p>{new Date(detail.created_at).toLocaleString()}</p>
                </div>
                <div>
                  <p className="text-muted-foreground text-xs">{tErr("statusCode")}</p>
                  <p className="font-mono">{detail.status_code ?? "—"}</p>
                </div>
                <div>
                  <p className="text-muted-foreground text-xs">{tErr("path")}</p>
                  <p className="font-mono truncate">{detail.path || "—"}</p>
                </div>
                <div>
                  <p className="text-muted-foreground text-xs">{tErr("requestId")}</p>
                  <p className="font-mono text-xs truncate">{detail.request_id || "—"}</p>
                </div>
                <div>
                  <p className="text-muted-foreground text-xs">{tErr("userId")}</p>
                  <p className="font-mono text-xs truncate">{detail.user_id || "—"}</p>
                </div>
                <div>
                  <p className="text-muted-foreground text-xs">{tErr("ip")}</p>
                  <p className="font-mono">{detail.ip_address || "—"}</p>
                </div>
              </div>
              <div>
                <p className="text-muted-foreground text-xs mb-1">{tErr("message")}</p>
                <p className="bg-muted/50 rounded-md p-3 break-all">{detail.message}</p>
              </div>
              {detail.user_agent && (
                <div>
                  <p className="text-muted-foreground text-xs mb-1">{tErr("userAgent")}</p>
                  <p className="text-xs text-muted-foreground break-all">{detail.user_agent}</p>
                </div>
              )}
              {detail.stack_trace && (
                <div>
                  <p className="text-muted-foreground text-xs mb-1">{tErr("stackTrace")}</p>
                  <pre className="bg-muted/50 rounded-md p-3 text-xs font-mono overflow-x-auto whitespace-pre-wrap break-all max-h-[300px] overflow-y-auto">
                    {detail.stack_trace}
                  </pre>
                </div>
              )}
              {detail.context && (
                <div>
                  <p className="text-muted-foreground text-xs mb-1">{tErr("context")}</p>
                  <pre className="bg-muted/50 rounded-md p-3 text-xs font-mono overflow-x-auto whitespace-pre-wrap">
                    {JSON.stringify(detail.context, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}
