"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { FileText, ChevronLeft, ChevronRight } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useAdminAuditLogs, type AdminAuditLog } from "@/hooks/use-admin";

const ACTION_TYPES = [
  "user.create",
  "user.role_change",
  "user.status_change",
  "user.delete",
] as const;

const ACTION_COLORS: Record<string, string> = {
  "user.create": "border-green-500/30 text-green-600 dark:text-green-400",
  "user.role_change": "border-amber-500/30 text-amber-600 dark:text-amber-400",
  "user.status_change": "border-blue-500/30 text-blue-600 dark:text-blue-400",
  "user.delete": "border-red-500/30 text-red-600 dark:text-red-400",
};

export default function AdminLogsPage() {
  const t = useTranslations("admin");
  const tLog = useTranslations("admin.logTable");
  const tPag = useTranslations("admin.pagination");

  const [actionFilter, setActionFilter] = useState<string>("");
  const [page, setPage] = useState(1);

  const { data, loading } = useAdminAuditLogs({
    page,
    per_page: 20,
    action: actionFilter || undefined,
  });

  const totalPages = data ? Math.ceil(data.total / data.per_page) : 0;

  return (
    <div className="p-4 md:p-6 space-y-4 max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between gap-4">
        <h1 className="text-2xl font-bold tracking-tight">{t("auditLogs")}</h1>
        <Select value={actionFilter} onValueChange={(v) => { setActionFilter(v === "all" ? "" : v); setPage(1); }}>
          <SelectTrigger className="w-[180px]">
            <SelectValue placeholder={tLog("allActions")} />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">{tLog("allActions")}</SelectItem>
            {ACTION_TYPES.map((action) => (
              <SelectItem key={action} value={action}>
                {tLog(`actions.${action.replace(".", "_")}` as Parameters<typeof tLog>[0])}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {/* Logs Table */}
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
              <FileText className="size-10 text-muted-foreground/50" />
              <p className="text-sm text-muted-foreground">{tLog("noLogs")}</p>
            </div>
          ) : (
            <>
              {/* Desktop table */}
              <div className="hidden md:block overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border/50">
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tLog("time")}</th>
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tLog("action")}</th>
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tLog("target")}</th>
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tLog("detail")}</th>
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tLog("ip")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((log: AdminAuditLog) => (
                      <tr key={log.id} className="border-b border-border/30 hover:bg-muted/30 transition-colors">
                        <td className="px-4 py-3 text-xs text-muted-foreground whitespace-nowrap">
                          {new Date(log.created_at).toLocaleString()}
                        </td>
                        <td className="px-4 py-3">
                          <Badge variant="outline" className={ACTION_COLORS[log.action] || ""}>
                            {tLog(`actions.${log.action.replace(".", "_")}` as Parameters<typeof tLog>[0])}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {log.target_type && (
                            <span>{log.target_type}: {log.target_id?.slice(0, 8)}...</span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground max-w-[200px] truncate">
                          {log.detail ? JSON.stringify(log.detail) : "—"}
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground font-mono">
                          {log.ip_address || "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Mobile cards */}
              <div className="md:hidden divide-y divide-border/30">
                {data.items.map((log: AdminAuditLog) => (
                  <div key={log.id} className="p-4 space-y-2">
                    <div className="flex items-center justify-between">
                      <Badge variant="outline" className={ACTION_COLORS[log.action] || ""}>
                        {tLog(`actions.${log.action.replace(".", "_")}` as Parameters<typeof tLog>[0])}
                      </Badge>
                      <span className="text-xs text-muted-foreground">
                        {new Date(log.created_at).toLocaleString()}
                      </span>
                    </div>
                    {log.target_type && (
                      <p className="text-xs text-muted-foreground">
                        {log.target_type}: {log.target_id?.slice(0, 8)}...
                      </p>
                    )}
                    {log.detail && (
                      <p className="text-xs text-muted-foreground truncate">
                        {JSON.stringify(log.detail)}
                      </p>
                    )}
                    {log.ip_address && (
                      <p className="text-xs text-muted-foreground font-mono">{log.ip_address}</p>
                    )}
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
    </div>
  );
}
