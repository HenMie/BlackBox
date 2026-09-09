"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { LayoutDashboard, Users, FileText, LogOut, Bot, AlertTriangle, NotebookPen } from "lucide-react";
import { useAdminGuard } from "@/hooks/use-admin-guard";
import { clearTokens } from "@/lib/auth";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { id: "dashboard", path: "/admin", icon: LayoutDashboard, labelKey: "dashboard" },
  { id: "users", path: "/admin/users", icon: Users, labelKey: "users" },
  { id: "modelPresets", path: "/admin/model-presets", icon: Bot, labelKey: "modelPresets.nav" },
  { id: "errors", path: "/admin/errors", icon: AlertTriangle, labelKey: "errorLogs" },
  { id: "logs", path: "/admin/logs", icon: FileText, labelKey: "auditLogs" },
] as const;

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const isAdmin = useAdminGuard();
  const pathname = usePathname();
  const router = useRouter();
  const t = useTranslations("admin");
  const tn = useTranslations("nav");

  const handleLogout = () => {
    clearTokens();
    router.replace("/auth/login");
  };

  if (!isAdmin) return null;

  const activeId = NAV_ITEMS.find((item) =>
    item.id === "dashboard" ? pathname === "/admin" : pathname.startsWith(item.path),
  )?.id ?? "dashboard";

  return (
    <div className="flex h-dvh overflow-hidden bg-[linear-gradient(180deg,color-mix(in_oklab,var(--paper-strong)_88%,white),var(--paper)_72%)] text-foreground">
      <aside className="paper-divider relative hidden w-64 shrink-0 flex-col border-r border-paper-border/45 bg-paper/80 px-4 py-5 backdrop-blur-xl md:flex">
        <div className="paper-divider mb-5 border-b border-paper-border/60 pb-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-[1rem] bg-gold-soft/80 text-primary">
              <LayoutDashboard className="size-5" />
            </div>
            <div className="space-y-1">
              <p className="text-sm font-semibold tracking-[0.02em] text-foreground">{t("title")}</p>
              <p className="text-xs leading-5 text-muted-foreground">把用户、日志与默认模型整理成一页页可翻阅的工作札记。</p>
            </div>
          </div>
        </div>

        <nav className="flex-1 space-y-1.5">
          {NAV_ITEMS.map((item) => {
            const isActive = item.id === activeId;
            return (
              <Link
                key={item.id}
                href={item.path}
                aria-current={isActive ? "page" : undefined}
                className={cn(
                  "flex items-center gap-3 rounded-[1.2rem] px-3 py-3 text-sm transition-colors",
                  isActive
                    ? "bg-gold-soft/70 text-foreground"
                    : "text-muted-foreground hover:bg-paper-muted/65 hover:text-foreground",
                )}
              >
                <item.icon className="size-4 shrink-0" />
                <span className={cn(isActive && "font-medium")}>{t(item.labelKey)}</span>
              </Link>
            );
          })}
        </nav>

        <div className="paper-note mb-4 rounded-[1.35rem] border-transparent px-3 py-3">
          <div className="flex items-start gap-3">
            <div className="mt-0.5 flex h-8 w-8 items-center justify-center rounded-[0.95rem] bg-paper-muted/75 text-primary">
              <NotebookPen className="size-4" />
            </div>
            <div className="space-y-1">
              <p className="text-xs font-medium text-foreground">管理侧边札记</p>
              <p className="text-xs leading-5 text-muted-foreground">先看总览，再按用户、方案、错误与日志逐页收束，不必来回切换。
              </p>
            </div>
          </div>
        </div>

        <div className="paper-divider mt-5 border-t border-paper-border/60 pt-4">
          <button
            type="button"
            onClick={handleLogout}
            className={cn(buttonVariants({ variant: "ghost", size: "sm" }), "w-full justify-start gap-2 rounded-[1.1rem] text-muted-foreground")}
          >
            <LogOut className="size-4" />
            {tn("logout")}
          </button>
        </div>
      </aside>

      <div className="relative flex min-w-0 flex-1 flex-col">
        <header className="paper-divider border-b border-paper-border/70 bg-surface-header/86 px-4 py-3 backdrop-blur-xl md:hidden">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2">
            <button type="button" onClick={handleLogout} className={cn(buttonVariants({ variant: "ghost", size: "icon" }), "h-9 w-9 rounded-full")} aria-label={tn("logout")} title={tn("logout")}>
              <LogOut className="size-5" />
            </button>
            <span className="text-sm font-semibold">{t("title")}</span>
            </div>
          </div>
          <p className="mt-2 text-xs leading-5 text-muted-foreground">把管理动作收成同一册，切页时也能保留上下文。</p>
        </header>

        <main className="min-h-0 flex-1 overflow-y-auto">{children}</main>

        <nav className="paper-divider flex items-center justify-around border-t border-paper-border/70 bg-paper/92 px-2 py-2 backdrop-blur-xl md:hidden safe-area-pb">
          {NAV_ITEMS.map((item) => {
            const isActive = item.id === activeId;
            return (
              <Link
                key={item.id}
                href={item.path}
                aria-current={isActive ? "page" : undefined}
                className={cn(
                  "flex min-w-0 flex-col items-center gap-1 rounded-[1rem] px-3 py-2 text-[11px] transition-colors",
                  isActive ? "bg-gold-soft/80 text-foreground" : "text-muted-foreground active:text-foreground",
                )}
              >
                <item.icon className={cn("size-4", isActive && "stroke-[2.4]")} />
                <span className={cn("truncate", isActive && "font-medium")}>{t(item.labelKey)}</span>
              </Link>
            );
          })}
        </nav>
      </div>
    </div>
  );
}
