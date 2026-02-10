"use client";

import { useEffect, useCallback, useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import { useTranslations } from "next-intl";
import {
  MessageSquare,
  Users,
  Settings,
  LogOut,
  ChevronLeft,
} from "lucide-react";
import { isAuthenticated, clearTokens } from "@/lib/auth";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { ThemeToggle } from "@/components/theme-toggle";

// ── Tab Navigation Items ─────────────────────────────────────────

const TAB_ITEMS = [
  { id: "messages", path: "/", icon: MessageSquare, labelKey: "chat" },
  { id: "social", path: "/social", icon: Users, labelKey: "social" },
  { id: "settings", path: "/settings", icon: Settings, labelKey: "settings" },
] as const;

type TabId = (typeof TAB_ITEMS)[number]["id"];

// ── AppLayout ─────────────────────────────────────────────────────

interface AppLayoutProps {
  children: React.ReactNode;
  /** Content shown in the left panel on desktop (e.g., ContactList) */
  leftPanel?: React.ReactNode;
  /** Whether to show back button on mobile (for chat view) */
  mobileShowBack?: boolean;
  /** Mobile back handler */
  onMobileBack?: () => void;
  /** Title for mobile header */
  mobileTitle?: string;
  /** Avatar for mobile chat header */
  mobileAvatar?: { src?: string; fallback: string };
  /** Hide bottom tab bar on mobile (e.g., in chat view) */
  hideBottomNav?: boolean;
}

export function AppLayout({
  children,
  leftPanel,
  mobileShowBack,
  onMobileBack,
  mobileTitle,
  mobileAvatar,
  hideBottomNav,
}: AppLayoutProps) {
  const router = useRouter();
  const pathname = usePathname();
  const [authed, setAuthed] = useState(false);

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/auth/login");
    } else {
      setAuthed(true);
    }
  }, [router]);

  if (!authed) {
    return null;
  }

  const activeTab = getActiveTab(pathname);

  return (
    <div className="relative flex h-dvh bg-background overflow-hidden">
      {/* Ambient warm glow background — z-0 so it stays behind content */}
      <div className="pointer-events-none absolute inset-0 z-0 dark:block hidden">
        <div className="absolute top-1/3 left-1/2 [transform:translate(-50%,-50%)] h-[600px] w-[900px] rounded-full bg-[oklch(0.20_0.03_45)] blur-[180px] opacity-60" />
        <div className="absolute bottom-0 left-1/4 h-[300px] w-[500px] rounded-full bg-[oklch(0.16_0.02_30)] blur-[150px] opacity-40" />
      </div>

      {/* ── Desktop Layout ─────────────────────── */}

      {/* Desktop Left Panel — Glass, relative z-10 to sit above glow */}
      <aside
        className={cn(
          "relative z-10 hidden md:flex flex-col border-r border-sidebar-border bg-sidebar glass text-sidebar-foreground",
          leftPanel ? "w-[340px]" : "w-14"
        )}
      >
        {leftPanel ? (
          <DesktopLeftPanelWithContent
            activeTab={activeTab}
          >
            {leftPanel}
          </DesktopLeftPanelWithContent>
        ) : (
          <DesktopTabSidebar activeTab={activeTab} />
        )}
      </aside>

      {/* ── Main Content ─────────────────────── */}
      <main className="relative z-10 flex flex-1 flex-col min-w-0">
        {/* Mobile Header (for chat view with back button) */}
        {mobileShowBack && (
          <div className="flex md:hidden items-center gap-2 border-b border-border px-2 py-2 bg-background/80 glass-sm">
            <Button
              variant="ghost"
              size="icon"
              onClick={onMobileBack}
              className="h-9 w-9 shrink-0"
            >
              <ChevronLeft className="size-5" />
            </Button>
            {mobileAvatar && (
              <Avatar className="h-8 w-8">
                <AvatarImage src={mobileAvatar.src} />
                <AvatarFallback className="text-xs bg-primary/10 text-primary">
                  {mobileAvatar.fallback}
                </AvatarFallback>
              </Avatar>
            )}
            {mobileTitle && (
              <span className="text-sm font-semibold truncate">{mobileTitle}</span>
            )}
          </div>
        )}

        {/* Content */}
        <div className={cn("flex flex-1 flex-col min-h-0", !hideBottomNav && "pb-[calc(3.5rem+env(safe-area-inset-bottom))] md:pb-0")}>
          {children}
        </div>
      </main>

      {/* ── Mobile Bottom Tab Bar ─────────────── */}
      {!hideBottomNav && (
        <MobileBottomNav activeTab={activeTab} />
      )}
    </div>
  );
}

// ── Desktop Left Panel with Content ──────────────────────────────

function DesktopLeftPanelWithContent({
  activeTab,
  children,
}: {
  activeTab: TabId;
  children: React.ReactNode;
}) {
  const router = useRouter();
  const t = useTranslations("nav");

  const handleLogout = useCallback(() => {
    clearTokens();
    router.replace("/auth/login");
  }, [router]);

  return (
    <div className="flex h-full">
      {/* Vertical icon nav rail */}
      <div className="flex flex-col items-center w-14 shrink-0 py-3 gap-1.5 border-r border-sidebar-border">
        {TAB_ITEMS.map((item) => {
          const isActive = item.id === activeTab;
          return (
            <button
              key={item.id}
              onClick={() => router.push(item.path)}
              className={cn(
                "flex items-center justify-center w-10 h-10 rounded-xl transition-colors cursor-pointer",
                isActive
                  ? "bg-primary text-primary-foreground"
                  : "text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
              )}
              title={t(item.labelKey)}
            >
              <item.icon className="size-[18px]" />
            </button>
          );
        })}

        <div className="flex-1" />

        <ThemeToggle />
        <button
          onClick={handleLogout}
          className="flex items-center justify-center w-10 h-10 rounded-xl text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground transition-colors cursor-pointer"
          title={t("logout")}
        >
          <LogOut className="size-[18px]" />
        </button>
      </div>

      {/* Panel content (e.g., ContactList) */}
      <div className="flex-1 min-h-0 min-w-0">
        {children}
      </div>
    </div>
  );
}

// ── Desktop Tab Sidebar (narrow, no left panel content) ──────────

function DesktopTabSidebar({
  activeTab,
}: {
  activeTab: TabId;
}) {
  const router = useRouter();
  const t = useTranslations("nav");

  const handleLogout = useCallback(() => {
    clearTokens();
    router.replace("/auth/login");
  }, [router]);

  return (
    <div className="flex flex-col items-center py-3 gap-1.5">
      {TAB_ITEMS.map((item) => {
        const isActive = item.id === activeTab;
        return (
          <button
            key={item.id}
            onClick={() => router.push(item.path)}
            className={cn(
              "flex items-center justify-center w-10 h-10 rounded-xl transition-colors cursor-pointer",
              isActive
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
            )}
            title={t(item.labelKey)}
          >
            <item.icon className="size-[18px]" />
          </button>
        );
      })}

      <div className="flex-1" />

      <ThemeToggle />
      <button
        onClick={handleLogout}
        className="flex items-center justify-center w-10 h-10 rounded-xl text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground transition-colors cursor-pointer"
        title={t("logout")}
      >
        <LogOut className="size-[18px]" />
      </button>
    </div>
  );
}

// ── Mobile Bottom Navigation ──────────────────────────────────────

function MobileBottomNav({
  activeTab,
}: {
  activeTab: TabId;
}) {
  const router = useRouter();
  const t = useTranslations("nav");

  return (
    <nav className="fixed bottom-0 left-0 right-0 z-50 flex md:hidden items-center justify-around border-t border-border bg-background/70 glass safe-area-pb">
      {TAB_ITEMS.map((item) => {
        const isActive = item.id === activeTab;
        return (
          <button
            key={item.id}
            onClick={() => router.push(item.path)}
            className={cn(
              "flex flex-col items-center gap-0.5 px-4 py-2 text-xs transition-colors cursor-pointer",
              isActive
                ? "text-primary"
                : "text-muted-foreground active:text-primary"
            )}
          >
            <item.icon className={cn("size-5", isActive && "stroke-[2.5]")} />
            <span className={cn(isActive && "font-medium")}>{t(item.labelKey)}</span>
          </button>
        );
      })}
    </nav>
  );
}

// ── Helpers ───────────────────────────────────────────────────────

function getActiveTab(pathname: string): TabId {
  if (pathname.startsWith("/social") || pathname.startsWith("/diary") || pathname.startsWith("/moments")) {
    return "social";
  }
  if (pathname.startsWith("/settings")) {
    return "settings";
  }
  return "messages";
}
