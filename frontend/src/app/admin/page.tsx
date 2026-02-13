"use client";

import { useTranslations } from "next-intl";
import { Users, MessageSquare, Activity, Shield, Clock } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAdminStats, useAdminAuditLogs, type AdminAuditLog } from "@/hooks/use-admin";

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
  const { data: stats, loading: statsLoading } = useAdminStats();
  const { data: logsData, loading: logsLoading } = useAdminAuditLogs({ page: 1, per_page: 8 });

  return (
    <div className="p-4 md:p-6 space-y-6 max-w-6xl mx-auto">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t("dashboard")}</h1>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        {STAT_CARDS.map(({ key, icon: Icon, color }) => (
          <Card key={key} className="border-border/50 bg-card/50 backdrop-blur-sm">
            <CardContent className="p-4">
              <div className="flex items-center gap-3">
                <div className={`flex items-center justify-center w-9 h-9 rounded-lg bg-muted/50 ${color}`}>
                  <Icon className="size-4" />
                </div>
                <div className="min-w-0">
                  {statsLoading ? (
                    <Skeleton className="h-7 w-12" />
                  ) : (
                    <p className="text-xl font-bold tabular-nums">
                      {stats ? (stats as unknown as Record<string, number>)[STAT_FIELD_MAP[key]] : 0}
                    </p>
                  )}
                  <p className="text-xs text-muted-foreground truncate">
                    {t(`stats.${key}` as Parameters<typeof t>[0])}
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Recent Activity */}
      <Card className="border-border/50 bg-card/50 backdrop-blur-sm">
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <Clock className="size-4 text-muted-foreground" />
            {t("recentActivity")}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {logsLoading ? (
            <div className="space-y-3">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-10 w-full" />
              ))}
            </div>
          ) : !logsData?.items.length ? (
            <p className="text-sm text-muted-foreground py-8 text-center">{tLog("noLogs")}</p>
          ) : (
            <div className="space-y-2">
              {logsData.items.map((log: AdminAuditLog) => (
                <div
                  key={log.id}
                  className="flex items-center gap-3 px-3 py-2 rounded-lg bg-muted/30 hover:bg-muted/50 transition-colors"
                >
                  <div className="flex items-center justify-center w-8 h-8 rounded-full bg-primary/10 shrink-0">
                    <Activity className="size-3.5 text-primary" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium truncate">
                      {tLog(`actions.${log.action}` as Parameters<typeof tLog>[0])}
                    </p>
                    {log.target_id && (
                      <p className="text-xs text-muted-foreground truncate">
                        {log.target_type}: {log.target_id}
                      </p>
                    )}
                  </div>
                  <span className="text-xs text-muted-foreground shrink-0">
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
