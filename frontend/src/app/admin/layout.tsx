"use client";

import { usePathname, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { LayoutDashboard, Users, FileText, ArrowLeft, Bot, AlertTriangle } from "lucide-react";
import { useAdminGuard } from "@/hooks/use-admin-guard";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";

const NAV_ITEMS = [
  { id: "dashboard", path: "/admin", icon: LayoutDashboard, labelKey: "dashboard" },
  { id: "users", path: "/admin/users", icon: Users, labelKey: "users" },
  { id: "modelPresets", path: "/admin/model-presets", icon: Bot, labelKey: "modelPresets.nav" },
  { id: "errors", path: "/admin/errors", icon: AlertTriangle, labelKey: "errorLogs" },
  { id: "logs", path: "/admin/logs", icon: FileText, labelKey: "auditLogs" },
] as const;

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const isAdmin = useAdminGuard();
  const router = useRouter();
  const pathname = usePathname();
  const t = useTranslations("admin");

  if (!isAdmin) return null;

  const activeId = NAV_ITEMS.find((item) =>
    item.id === "dashboard" ? pathname === "/admin" : pathname.startsWith(item.path)
  )?.id ?? "dashboard";

  return (
    <div className="flex h-dvh bg-background overflow-hidden">
      {/* Ambient warm glow background */}
      <div className="pointer-events-none absolute inset-0 z-0 dark:block hidden">
        <div className="absolute top-1/3 left-1/2 [transform:translate(-50%,-50%)] h-[600px] w-[900px] rounded-full bg-[var(--ambient-warm-1)] blur-[180px] opacity-60" />
        <div className="absolute bottom-0 left-1/4 h-[300px] w-[500px] rounded-full bg-[var(--ambient-warm-2)] blur-[150px] opacity-40" />
      </div>

      {/* ── Desktop Sidebar ─────────────────────── */}
      <aside className="relative z-10 hidden md:flex flex-col w-56 border-r border-sidebar-border bg-sidebar glass text-sidebar-foreground">
        {/* Header */}
        <div className="flex items-center gap-2 px-4 h-14 border-b border-sidebar-border shrink-0">
          <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-primary/10">
            <LayoutDashboard className="size-4 text-primary" />
          </div>
          <span className="text-sm font-semibold truncate">{t("title")}</span>
        </div>

        {/* Nav Items */}
        <nav className="flex-1 px-2 py-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const isActive = item.id === activeId;
            return (
              <button
                key={item.id}
                onClick={() => router.push(item.path)}
                className={cn(
                  "flex items-center gap-3 w-full px-3 py-2 rounded-lg text-sm transition-colors cursor-pointer",
                  isActive
                    ? "bg-primary text-primary-foreground font-medium"
                    : "text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
                )}
              >
                <item.icon className="size-4 shrink-0" />
                {t(item.labelKey)}
              </button>
            );
          })}
        </nav>

        {/* Back to App */}
        <div className="px-2 py-3 border-t border-sidebar-border">
          <Button
            variant="ghost"
            size="sm"
            className="w-full justify-start gap-2 text-muted-foreground"
            onClick={() => router.push("/")}
          >
            <ArrowLeft className="size-4" />
            {t("backToApp")}
          </Button>
        </div>
      </aside>

      {/* ── Mobile Header ─────────────────────── */}
      <div className="flex flex-col flex-1 min-w-0 relative z-10">
        <header className="flex md:hidden items-center justify-between px-4 h-14 border-b border-border bg-surface-header glass-sm shrink-0">
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="icon"
              className="h-9 w-9"
              onClick={() => router.push("/")}
            >
              <ArrowLeft className="size-5" />
            </Button>
            <span className="text-sm font-semibold">{t("title")}</span>
          </div>
        </header>

        {/* Main content */}
        <main className="flex-1 overflow-y-auto">
          {children}
        </main>

        {/* Mobile bottom nav */}
        <nav className="flex md:hidden items-center justify-around border-t border-border bg-surface-panel glass safe-area-pb">
          {NAV_ITEMS.map((item) => {
            const isActive = item.id === activeId;
            return (
              <button
                key={item.id}
                onClick={() => router.push(item.path)}
                className={cn(
                  "flex flex-col items-center gap-0.5 px-4 py-2 text-xs transition-colors cursor-pointer",
                  isActive ? "text-primary" : "text-muted-foreground active:text-primary"
                )}
              >
                <item.icon className={cn("size-5", isActive && "stroke-[2.5]")} />
                <span className={cn(isActive && "font-medium")}>{t(item.labelKey)}</span>
              </button>
            );
          })}
        </nav>
      </div>
    </div>
  );
}
