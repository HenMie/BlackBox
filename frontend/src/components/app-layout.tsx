"use client";

import { useRouter, usePathname } from "next/navigation";
import { useTranslations } from "next-intl";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import { pageVariants, MOTION_DURATION, MOTION_EASE } from "@/components/motion";
import {
  MessageSquare,
  Users,
  Settings,
  ChevronLeft,
  Download,
  X,
  Shield,
} from "lucide-react";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { usePwaInstall } from "@/hooks/use-pwa-install";
import { getUserRole } from "@/lib/auth";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";

// ── Tab Navigation Items ─────────────────────────────────────────

const TAB_ITEMS = [
  { id: "messages", path: "/", icon: MessageSquare, labelKey: "chat" },
  { id: "social", path: "/social", icon: Users, labelKey: "social" },
  { id: "settings", path: "/settings", icon: Settings, labelKey: "settings" },
] as const;

type TabId = (typeof TAB_ITEMS)[number]["id"];

const DESKTOP_TOP_TAB_ITEMS = TAB_ITEMS.filter((item) => item.id !== "settings");
const DESKTOP_BOTTOM_TAB_ITEMS = TAB_ITEMS.filter((item) => item.id === "settings");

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
  /** Whether mobile is showing chat view (hides left panel) */
  mobileShowChat?: boolean;
  /** Hide bottom tab bar on mobile (e.g., in chat view) */
  hideBottomNav?: boolean;
  /** Whether the left panel is collapsed on desktop (keeps icon rail visible) */
  leftPanelCollapsed?: boolean;
  /** Extra content rendered in the mobile chat header (e.g., conversation switcher) */
  mobileHeaderExtra?: React.ReactNode;
}

export function AppLayout({
  children,
  leftPanel,
  mobileShowBack,
  onMobileBack,
  mobileTitle,
  mobileAvatar,
  mobileShowChat,
  hideBottomNav,
  leftPanelCollapsed,
  mobileHeaderExtra,
}: AppLayoutProps) {
  const pathname = usePathname();
  const authed = useAuthGuard();
  const t = useTranslations("nav");
  const tc = useTranslations("common");
  const { canInstall, promptInstall, dismiss } = usePwaInstall();

  if (!authed) {
    return null;
  }

  const activeTab = getActiveTab(pathname);
  const dataModule = pathname.startsWith("/social") ? "social" : pathname.startsWith("/settings") ? "settings" : "chat";

  return (
    <MotionConfig reducedMotion="user">
    <div className="relative flex h-dvh bg-background overflow-hidden">
      {/* Skip-to-content link for keyboard navigation (WCAG 2.4.1) */}
      <a
        href="#main-content"
        className="sr-only focus-visible:not-sr-only focus-visible:absolute focus-visible:z-50 focus-visible:top-2 focus-visible:left-2 focus-visible:px-4 focus-visible:py-2 focus-visible:rounded-lg focus-visible:bg-primary focus-visible:text-primary-foreground focus-visible:text-sm focus-visible:font-medium focus-visible:shadow-lg focus-visible:outline-none"
      >
        {t("skipToContent")}
      </a>
      {/* Ambient warm glow background — z-0 so it stays behind content */}
      <div className="pointer-events-none absolute inset-0 z-0 dark:block hidden">
        <div className="absolute top-1/3 left-1/2 [transform:translate(-50%,-50%)] h-[600px] w-[900px] rounded-full bg-[var(--ambient-warm-1)] blur-[180px] opacity-40" />
        <div className="absolute bottom-0 left-1/4 h-[300px] w-[500px] rounded-full bg-[var(--ambient-warm-2)] blur-[150px] opacity-30" />
      </div>

      {/* ── Desktop Layout ─────────────────────── */}

      {/* Desktop Left Panel — relative z-10 to sit above glow */}
      <aside
        className={cn(
          "relative z-10 hidden md:flex flex-col border-r border-sidebar-border bg-sidebar text-sidebar-foreground transition-[width] duration-200 ease-in-out overflow-hidden",
          leftPanel && !leftPanelCollapsed ? "w-[340px]" : "w-14"
        )}
      >
        {leftPanel ? (
          <DesktopLeftPanelWithContent
            activeTab={activeTab}
            collapsed={leftPanelCollapsed}
          >
            {leftPanel}
          </DesktopLeftPanelWithContent>
        ) : (
          <DesktopTabSidebar activeTab={activeTab} />
        )}
      </aside>

      {/* ── Main Content ─────────────────────── */}
      <main
        id="main-content"
        tabIndex={-1}
        data-module={dataModule}
        className="relative z-10 flex flex-1 flex-col min-w-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 focus-visible:ring-inset"
      >
        {/* Mobile Header (for chat view with back button) */}
        {mobileShowBack && (
          <div className="flex md:hidden items-center gap-2 border-b border-border px-2 py-2 bg-surface-header">
            <Button
              variant="ghost"
              size="icon"
              onClick={onMobileBack}
              className="h-9 w-9 shrink-0"
              aria-label={t("backToList")}
              title={t("backToList")}
            >
              <ChevronLeft className="size-5" />
            </Button>
            {mobileAvatar && (
              <div className="relative">
                <Avatar className="h-8 w-8">
                  <AvatarImage src={mobileAvatar.src} />
                  <AvatarFallback className="text-xs bg-primary/10 text-primary">
                    {mobileAvatar.fallback}
                  </AvatarFallback>
                </Avatar>
                <span aria-hidden="true" className="absolute bottom-0 right-0 h-2 w-2 rounded-full border-[1.5px] border-background bg-green-500" />
              </div>
            )}
            {mobileTitle && (
              <span className="text-sm font-semibold truncate">{mobileTitle}</span>
            )}
            {mobileHeaderExtra}
          </div>
        )}

        {/* Mobile: Left panel content (e.g., contact list) */}
        {leftPanel && !mobileShowChat && (
          <div className="flex flex-1 flex-col md:hidden min-h-0">
            {leftPanel}
          </div>
        )}

        {/* Content */}
        <AnimatePresence mode="wait">
          <motion.div
            key={pathname}
            variants={pageVariants}
            initial="initial"
            animate="animate"
            exit="exit"
            transition={{ duration: MOTION_DURATION.normal, ease: MOTION_EASE.out }}
            className={cn(
            "flex flex-1 flex-col min-h-0",
            !hideBottomNav && "pb-[calc(var(--bottom-nav-height)+env(safe-area-inset-bottom))] md:pb-0",
            leftPanel && !mobileShowChat && "hidden md:flex"
          )}>
            {children}
          </motion.div>
        </AnimatePresence>
      </main>

      {/* ── PWA Install Banner (mobile only) ──── */}
      {canInstall && !hideBottomNav && (
        <div className="fixed bottom-[var(--bottom-nav-height)] left-0 right-0 z-50 flex md:hidden items-center gap-2 px-3 py-2 border-t border-border bg-surface-panel safe-area-pb">
          <Download className="size-4 shrink-0 text-primary" />
          <span className="flex-1 text-sm text-foreground truncate">{t("installApp")}</span>
          <button
            onClick={promptInstall}
            className="shrink-0 rounded-md bg-primary px-3 py-1 text-xs font-medium text-primary-foreground"
          >
            {t("install")}
          </button>
          <button
            onClick={dismiss}
            className="shrink-0 p-1 text-muted-foreground hover:text-foreground"
            aria-label={tc("close")}
            title={tc("close")}
          >
            <X className="size-4" />
          </button>
        </div>
      )}

      {/* ── Mobile Bottom Tab Bar ─────────────── */}
      {!hideBottomNav && (
        <MobileBottomNav activeTab={activeTab} />
      )}
    </div>
    </MotionConfig>
  );
}

// ── Desktop Left Panel with Content ──────────────────────────────

function DesktopLeftPanelWithContent({
  activeTab,
  children,
  collapsed,
}: {
  activeTab: TabId;
  children: React.ReactNode;
  collapsed?: boolean;
}) {
  const router = useRouter();
  const t = useTranslations("nav");

  return (
    <div className="flex h-full">
      {/* Vertical icon nav rail */}
      <div className="flex h-full flex-col items-center w-14 shrink-0 py-3 gap-1.5 border-r border-sidebar-border">
        <TooltipProvider>
          {DESKTOP_TOP_TAB_ITEMS.map((item) => {
            const isActive = item.id === activeTab;
            return (
              <Tooltip key={item.id}>
                <TooltipTrigger asChild>
                  <motion.button
                    onClick={() => router.push(item.path)}
                    className={cn(
                      "flex items-center justify-center w-10 h-10 rounded-xl transition-colors cursor-pointer",
                      isActive
                        ? "bg-primary text-primary-foreground"
                        : "text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
                    )}
                    aria-label={t(item.labelKey)}
                    aria-current={isActive ? "page" : undefined}
                    whileHover={{ scale: 1.08 }}
                    whileTap={{ scale: 0.93 }}
                    transition={{ type: "spring", stiffness: 400, damping: 25 }}
                  >
                    <item.icon className="size-[18px]" />
                  </motion.button>
                </TooltipTrigger>
                <TooltipContent side="right">
                  {t(item.labelKey)}
                </TooltipContent>
              </Tooltip>
            );
          })}
        </TooltipProvider>

        <div className="flex-1" />

        <TooltipProvider>
          {DESKTOP_BOTTOM_TAB_ITEMS.map((item) => {
            const isActive = item.id === activeTab;
            return (
              <Tooltip key={item.id}>
                <TooltipTrigger asChild>
                  <motion.button
                    onClick={() => router.push(item.path)}
                    className={cn(
                      "flex items-center justify-center w-10 h-10 rounded-xl transition-colors cursor-pointer",
                      isActive
                        ? "bg-primary text-primary-foreground"
                        : "text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
                    )}
                    aria-label={t(item.labelKey)}
                    aria-current={isActive ? "page" : undefined}
                    whileHover={{ scale: 1.08 }}
                    whileTap={{ scale: 0.93 }}
                    transition={{ type: "spring", stiffness: 400, damping: 25 }}
                  >
                    <item.icon className="size-[18px]" />
                  </motion.button>
                </TooltipTrigger>
                <TooltipContent side="right">
                  {t(item.labelKey)}
                </TooltipContent>
              </Tooltip>
            );
          })}
        </TooltipProvider>

        {/* Admin link (visible only to admins) */}
        {getUserRole() === "admin" && (
          <TooltipProvider>
            <Tooltip>
              <TooltipTrigger asChild>
                <button
                  onClick={() => router.push("/admin")}
                  className="flex items-center justify-center w-10 h-10 rounded-xl transition-colors cursor-pointer text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
                  aria-label={t("admin" as Parameters<typeof t>[0])}
                >
                  <Shield className="size-[18px]" />
                </button>
              </TooltipTrigger>
              <TooltipContent side="right">
                {t("admin" as Parameters<typeof t>[0])}
              </TooltipContent>
            </Tooltip>
          </TooltipProvider>
        )}
      </div>

      {/* Panel content (e.g., ContactList) */}
      <div className={cn(
        "flex-1 min-h-0 min-w-0 overflow-hidden transition-opacity duration-200 ease-in-out",
        collapsed ? "opacity-0 pointer-events-none" : "opacity-100"
      )}>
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

  return (
    <div className="flex h-full flex-col items-center py-3 gap-1.5">
      <TooltipProvider>
        {DESKTOP_TOP_TAB_ITEMS.map((item) => {
          const isActive = item.id === activeTab;
          return (
            <Tooltip key={item.id}>
              <TooltipTrigger asChild>
                <motion.button
                  onClick={() => router.push(item.path)}
                  className={cn(
                    "flex items-center justify-center w-10 h-10 rounded-xl transition-colors cursor-pointer",
                    isActive
                      ? "bg-primary text-primary-foreground"
                      : "text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
                  )}
                  aria-label={t(item.labelKey)}
                  aria-current={isActive ? "page" : undefined}
                  whileHover={{ scale: 1.08 }}
                  whileTap={{ scale: 0.93 }}
                  transition={{ type: "spring", stiffness: 400, damping: 25 }}
                >
                  <item.icon className="size-[18px]" />
                </motion.button>
              </TooltipTrigger>
              <TooltipContent side="right">
                {t(item.labelKey)}
              </TooltipContent>
            </Tooltip>
          );
        })}
      </TooltipProvider>

      <div className="flex-1" />

      <TooltipProvider>
        {DESKTOP_BOTTOM_TAB_ITEMS.map((item) => {
          const isActive = item.id === activeTab;
          return (
            <Tooltip key={item.id}>
              <TooltipTrigger asChild>
                <motion.button
                  onClick={() => router.push(item.path)}
                  className={cn(
                    "flex items-center justify-center w-10 h-10 rounded-xl transition-colors cursor-pointer",
                    isActive
                      ? "bg-primary text-primary-foreground"
                      : "text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
                  )}
                  aria-label={t(item.labelKey)}
                  aria-current={isActive ? "page" : undefined}
                  whileHover={{ scale: 1.08 }}
                  whileTap={{ scale: 0.93 }}
                  transition={{ type: "spring", stiffness: 400, damping: 25 }}
                >
                  <item.icon className="size-[18px]" />
                </motion.button>
              </TooltipTrigger>
              <TooltipContent side="right">
                {t(item.labelKey)}
              </TooltipContent>
            </Tooltip>
          );
        })}
      </TooltipProvider>

      {/* Admin link (visible only to admins) */}
      {getUserRole() === "admin" && (
        <TooltipProvider>
          <Tooltip>
            <TooltipTrigger asChild>
              <button
                onClick={() => router.push("/admin")}
                className="flex items-center justify-center w-10 h-10 rounded-xl transition-colors cursor-pointer text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
                aria-label={t("admin" as Parameters<typeof t>[0])}
              >
                <Shield className="size-[18px]" />
              </button>
            </TooltipTrigger>
            <TooltipContent side="right">
              {t("admin" as Parameters<typeof t>[0])}
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>
      )}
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
    <nav aria-label="Main navigation" className="fixed bottom-0 left-0 right-0 z-50 flex md:hidden items-center justify-around border-t border-border bg-surface-panel glass-sm safe-area-pb">
      {TAB_ITEMS.map((item) => {
        const isActive = item.id === activeTab;
        return (
          <motion.button
            key={item.id}
            onClick={() => router.push(item.path)}
            aria-label={t(item.labelKey)}
            aria-current={isActive ? "page" : undefined}
            className={cn(
              "flex flex-col items-center gap-0.5 px-4 py-2 text-xs transition-colors cursor-pointer",
              isActive
                ? "text-primary"
                : "text-muted-foreground active:text-primary"
            )}
            whileTap={{ scale: 0.92 }}
            transition={{ type: "spring", stiffness: 400, damping: 25 }}
          >
            <motion.div
              animate={isActive ? { scale: [1, 1.15, 1] } : { scale: 1 }}
              transition={{ duration: 0.3 }}
            >
              <item.icon className={cn("size-5", isActive && "stroke-[2.5]")} />
            </motion.div>
            <span className={cn(isActive && "font-medium")}>{t(item.labelKey)}</span>
          </motion.button>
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
