"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import {
  LayoutDashboard,
  Users,
  FileText,
  LogOut,
  Bot,
  AlertTriangle,
  ShieldOff,
} from "lucide-react";
import { LocaleSwitcher } from "@/components/locale-switcher";
import { ThemeToggle } from "@/components/theme-toggle";
import { useAdminGuard } from "@/hooks/use-admin-guard";
import { logoutAllSessions, logoutSession } from "@/lib/auth";
import { buttonVariants } from "@/components/ui/button";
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
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  {
    id: "dashboard",
    path: "/admin",
    icon: LayoutDashboard,
    labelKey: "dashboard",
    mobileLabelKey: "mobileNav.dashboard",
  },
  {
    id: "users",
    path: "/admin/users",
    icon: Users,
    labelKey: "users",
    mobileLabelKey: "mobileNav.users",
  },
  {
    id: "modelPresets",
    path: "/admin/model-presets",
    icon: Bot,
    labelKey: "modelProviders.title",
    mobileLabelKey: "mobileNav.models",
  },
  {
    id: "errors",
    path: "/admin/errors",
    icon: AlertTriangle,
    labelKey: "errorLogs",
    mobileLabelKey: "mobileNav.errors",
  },
  {
    id: "logs",
    path: "/admin/logs",
    icon: FileText,
    labelKey: "auditLogs",
    mobileLabelKey: "mobileNav.logs",
  },
] as const;

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const isAdmin = useAdminGuard();
  const pathname = usePathname();
  const router = useRouter();
  const t = useTranslations("admin");
  const tn = useTranslations("nav");
  const tc = useTranslations("common");
  const [logoutAllOpen, setLogoutAllOpen] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  const handleLogout = async () => {
    if (loggingOut) return;
    setLoggingOut(true);
    try {
      await logoutSession();
      router.replace("/auth/login");
    } finally {
      setLoggingOut(false);
    }
  };

  const handleLogoutAll = async () => {
    if (loggingOut) return;
    setLoggingOut(true);
    try {
      await logoutAllSessions();
    } catch (error) {
      toast.error(
        error instanceof Error && error.message.trim()
          ? error.message
          : tc("error"),
      );
    } finally {
      setLogoutAllOpen(false);
      setLoggingOut(false);
      router.replace("/auth/login");
    }
  };

  if (!isAdmin) return null;

  const activeId =
    NAV_ITEMS.find((item) =>
      item.id === "dashboard" ? pathname === "/admin" : pathname.startsWith(item.path),
    )?.id ?? "dashboard";

  return (
    <div className="flex h-dvh overflow-hidden bg-background text-foreground">
      <a
        href="#admin-main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground"
      >
        {tn("skipToContent")}
      </a>

      <aside className="paper-divider relative hidden w-64 shrink-0 flex-col border-r border-paper-border/55 bg-paper/85 px-4 py-5 backdrop-blur-xl md:flex">
        <div className="paper-divider mb-5 border-b border-paper-border/60 pb-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-[1rem] bg-gold-soft/80 text-primary">
              <LayoutDashboard className="size-5" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold tracking-[0.02em] text-foreground">
                {t("title")}
              </p>
              <p className="truncate text-xs text-muted-foreground">{t("brandName")}</p>
            </div>
          </div>
        </div>

        <nav className="flex-1 space-y-1.5" aria-label={t("title")}>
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
                    ? "bg-gold-soft/75 text-foreground"
                    : "text-muted-foreground hover:bg-paper-muted/65 hover:text-foreground",
                )}
              >
                <item.icon className="size-4 shrink-0" aria-hidden="true" />
                <span className={cn(isActive && "font-medium")}>{t(item.labelKey)}</span>
              </Link>
            );
          })}
        </nav>

        <div className="paper-divider mt-5 space-y-2 border-t border-paper-border/60 pt-4">
          <div className="flex items-center gap-2">
            <LocaleSwitcher className="h-9 flex-1" />
            <ThemeToggle />
          </div>
          <button
            type="button"
            disabled={loggingOut}
            onClick={() => void handleLogout()}
            className={cn(
              buttonVariants({ variant: "ghost", size: "sm" }),
              "w-full justify-start gap-2 rounded-[1.1rem] text-muted-foreground",
            )}
          >
            <LogOut className="size-4" aria-hidden="true" />
            {tn("logout")}
          </button>
          <button
            type="button"
            disabled={loggingOut}
            onClick={() => setLogoutAllOpen(true)}
            className={cn(
              buttonVariants({ variant: "ghost", size: "sm" }),
              "w-full justify-start gap-2 rounded-[1.1rem] text-xs text-muted-foreground hover:text-destructive",
            )}
          >
            <ShieldOff className="size-3.5" aria-hidden="true" />
            {tn("logoutAll")}
          </button>
        </div>
      </aside>

      <div className="relative flex min-w-0 flex-1 flex-col">
        <header className="paper-divider border-b border-paper-border/70 bg-surface-header/90 px-4 py-3 backdrop-blur-xl md:hidden">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={loggingOut}
                onClick={() => void handleLogout()}
                className={cn(
                  buttonVariants({ variant: "ghost", size: "icon" }),
                  "h-9 w-9 rounded-full",
                )}
                aria-label={tn("logout")}
                title={tn("logout")}
              >
                <LogOut className="size-5" aria-hidden="true" />
              </button>
              <button
                type="button"
                disabled={loggingOut}
                onClick={() => setLogoutAllOpen(true)}
                className={cn(
                  buttonVariants({ variant: "ghost", size: "icon" }),
                  "h-9 w-9 rounded-full text-muted-foreground",
                )}
                aria-label={tn("logoutAll")}
                title={tn("logoutAll")}
              >
                <ShieldOff className="size-4" aria-hidden="true" />
              </button>
              <span className="text-sm font-semibold">{t("title")}</span>
            </div>
            <div className="flex items-center gap-1.5">
              <LocaleSwitcher className="h-9 w-[104px]" />
              <ThemeToggle />
            </div>
          </div>
        </header>

        <main id="admin-main-content" className="min-h-0 flex-1 overflow-y-auto">
          {children}
        </main>

        <nav
          aria-label={t("title")}
          className="paper-divider flex items-center justify-around border-t border-paper-border/70 bg-paper/95 px-1.5 py-2 backdrop-blur-xl md:hidden safe-area-pb"
        >
          {NAV_ITEMS.map((item) => {
            const isActive = item.id === activeId;
            return (
              <Link
                key={item.id}
                href={item.path}
                aria-current={isActive ? "page" : undefined}
                className={cn(
                  "flex min-w-0 flex-col items-center gap-1 rounded-[1rem] px-2.5 py-2 text-[11px] transition-colors",
                  isActive
                    ? "bg-gold-soft/80 text-foreground"
                    : "text-muted-foreground active:text-foreground",
                )}
              >
                <item.icon className={cn("size-4", isActive && "stroke-[2.4]")} aria-hidden="true" />
                <span className={cn("truncate", isActive && "font-medium")}>
                  {t(item.mobileLabelKey)}
                </span>
              </Link>
            );
          })}
        </nav>
      </div>

      <AlertDialog
        open={logoutAllOpen}
        onOpenChange={(open) => {
          if (!loggingOut) setLogoutAllOpen(open);
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tn("logoutAll")}</AlertDialogTitle>
            <AlertDialogDescription>{tn("logoutAllConfirm")}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={loggingOut}>{tc("cancel")}</AlertDialogCancel>
            <AlertDialogAction
              disabled={loggingOut}
              onClick={(event) => {
                event.preventDefault();
                void handleLogoutAll();
              }}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {tc("confirm")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
