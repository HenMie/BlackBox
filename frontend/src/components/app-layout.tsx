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

const TAB_ITEMS = [
  { id: "messages", path: "/", icon: MessageSquare, labelKey: "chat" },
  { id: "social", path: "/social", icon: Users, labelKey: "social" },
  { id: "settings", path: "/settings", icon: Settings, labelKey: "settings" },
] as const;

type TabId = (typeof TAB_ITEMS)[number]["id"];

const DESKTOP_TOP_TAB_ITEMS = TAB_ITEMS.filter((item) => item.id !== "settings");
const DESKTOP_BOTTOM_TAB_ITEMS = TAB_ITEMS.filter((item) => item.id === "settings");

interface AppLayoutProps {
  children: React.ReactNode;
  leftPanel?: React.ReactNode;
  mobileShowBack?: boolean;
  onMobileBack?: () => void;
  mobileTitle?: string;
  mobileAvatar?: { src?: string; fallback: string };
  mobileShowChat?: boolean;
  hideBottomNav?: boolean;
  leftPanelCollapsed?: boolean;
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
  const dataModule = pathname.startsWith("/social")
    ? "social"
    : pathname.startsWith("/settings")
      ? "settings"
      : "chat";

  return (
    <MotionConfig reducedMotion="user">
      <div className="relative flex h-dvh overflow-hidden bg-transparent">
        <a
          href="#main-content"
          className="sr-only focus-visible:not-sr-only focus-visible:absolute focus-visible:z-50 focus-visible:top-2 focus-visible:left-2 focus-visible:rounded-full focus-visible:bg-primary focus-visible:px-4 focus-visible:py-2 focus-visible:text-sm focus-visible:font-medium focus-visible:text-primary-foreground focus-visible:shadow-lg focus-visible:outline-none"
        >
          {t("skipToContent")}
        </a>

        <div className="pointer-events-none absolute inset-0 z-0">
          <div className="absolute inset-[20px] rounded-[2rem] border border-paper-border/60 bg-paper/55 shadow-[0_24px_64px_oklch(0.31_0.03_55/0.08)] md:inset-[18px]" />
          <div className="absolute inset-x-8 top-6 h-24 rounded-full bg-[radial-gradient(circle,oklch(0.84_0.07_76/0.24),transparent_68%)] blur-3xl" />
        </div>

        <aside
          className={cn(
            "relative z-10 hidden overflow-hidden border-r border-sidebar-border/80 bg-sidebar/85 text-sidebar-foreground shadow-[inset_-1px_0_0_oklch(1_0_0/0.16)] backdrop-blur-xl md:flex md:flex-col",
            leftPanel && !leftPanelCollapsed ? "w-[360px]" : "w-16",
          )}
        >
          {leftPanel ? (
            <DesktopLeftPanelWithContent activeTab={activeTab} collapsed={leftPanelCollapsed}>
              {leftPanel}
            </DesktopLeftPanelWithContent>
          ) : (
            <DesktopTabSidebar activeTab={activeTab} />
          )}
        </aside>

        <main
          id="main-content"
          tabIndex={-1}
          data-module={dataModule}
          className="relative z-10 flex min-w-0 flex-1 flex-col focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 focus-visible:ring-inset"
        >
          <div className="paper-divider border-b border-paper-border/70 bg-surface-header/80 px-4 py-3 backdrop-blur-xl md:hidden">
            <div className="flex items-center justify-between gap-3">
              <div className="min-w-0">
                <p className="paper-eyebrow text-[10px] font-medium">BlackBox · Scrapbook</p>
                <p className="truncate text-sm font-semibold text-foreground">
                  {mobileShowBack ? mobileTitle : t(TAB_ITEMS.find((item) => item.id === activeTab)?.labelKey ?? "chat")}
                </p>
              </div>
              {!mobileShowBack ? <div className="paper-chip rounded-full px-3 py-1 text-[11px]">{t("settings") === t("settings") ? "Workspace" : "Workspace"}</div> : null}
            </div>
          </div>

          {mobileShowBack && (
            <div className="paper-divider flex items-center gap-2 border-b border-paper-border/70 bg-surface-header/82 px-3 py-3 backdrop-blur-xl md:hidden">
              <Button
                variant="outline"
                size="icon"
                onClick={onMobileBack}
                className="h-10 w-10 shrink-0"
                aria-label={t("backToList")}
                title={t("backToList")}
              >
                <ChevronLeft className="size-5" />
              </Button>
              {mobileAvatar && (
                <div className="relative">
                  <Avatar className="h-9 w-9 border border-paper-border/70 shadow-sm">
                    <AvatarImage src={mobileAvatar.src} />
                    <AvatarFallback className="bg-primary/12 text-primary text-xs font-semibold">
                      {mobileAvatar.fallback}
                    </AvatarFallback>
                  </Avatar>
                  <span
                    aria-hidden="true"
                    className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full border-[1.5px] border-paper bg-emerald-500"
                  />
                </div>
              )}
              <div className="min-w-0 flex-1">
                <p className="paper-eyebrow text-[10px] font-medium">Conversation</p>
                {mobileTitle && <span className="block truncate text-sm font-semibold">{mobileTitle}</span>}
              </div>
              {mobileHeaderExtra}
            </div>
          )}

          {leftPanel && !mobileShowChat && (
            <div className="flex min-h-0 flex-1 flex-col md:hidden">{leftPanel}</div>
          )}

          <AnimatePresence mode="wait">
            <motion.div
              key={pathname}
              variants={pageVariants}
              initial="initial"
              animate="animate"
              exit="exit"
              transition={{ duration: MOTION_DURATION.normal, ease: MOTION_EASE.out }}
              className={cn(
                "flex min-h-0 flex-1 flex-col",
                !hideBottomNav && "pb-[calc(var(--bottom-nav-height)+env(safe-area-inset-bottom))] md:pb-0",
                leftPanel && !mobileShowChat && "hidden md:flex",
              )}
            >
              <div className="flex min-h-0 flex-1 flex-col md:p-4">
                <div className="paper-panel paper-shell flex min-h-0 flex-1 flex-col overflow-hidden rounded-none border-x-0 border-b-0 border-t border-paper-border/70 md:rounded-[2rem] md:border md:bg-paper/72">
                  {children}
                </div>
              </div>
            </motion.div>
          </AnimatePresence>
        </main>

        {canInstall && !hideBottomNav && (
          <div className="fixed bottom-[var(--bottom-nav-height)] left-0 right-0 z-50 flex items-center gap-2 border-t border-paper-border bg-paper/92 px-3 py-2 shadow-[0_-8px_20px_oklch(0.31_0.03_55/0.08)] backdrop-blur-xl md:hidden safe-area-pb">
            <Download className="size-4 shrink-0 text-primary" />
            <span className="flex-1 truncate text-sm text-foreground">{t("installApp")}</span>
            <button
              onClick={promptInstall}
              className="ui-paper-button rounded-full px-3 py-1 text-xs font-medium text-primary-foreground"
            >
              {t("install")}
            </button>
            <button
              onClick={dismiss}
              className="rounded-full p-1 text-muted-foreground transition-colors hover:bg-gold-soft hover:text-foreground"
              aria-label={tc("close")}
              title={tc("close")}
            >
              <X className="size-4" />
            </button>
          </div>
        )}

        {!hideBottomNav && <MobileBottomNav activeTab={activeTab} />}
      </div>
    </MotionConfig>
  );
}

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
      <div className="paper-divider flex h-full w-16 shrink-0 flex-col items-center gap-2 border-r border-sidebar-border/70 px-2 py-4">
        <div className="paper-chip rounded-full px-2.5 py-1 text-[10px] font-medium">BB</div>
        <TooltipProvider>
          {DESKTOP_TOP_TAB_ITEMS.map((item) => {
            const isActive = item.id === activeTab;
            return (
              <Tooltip key={item.id}>
                <TooltipTrigger asChild>
                  <motion.button
                    onClick={() => router.push(item.path)}
                    className={cn(
                      "flex h-11 w-11 items-center justify-center rounded-[1.1rem] border transition-colors cursor-pointer",
                      isActive
                        ? "border-primary/40 bg-primary text-primary-foreground shadow-[0_14px_24px_oklch(0.58_0.07_63/0.18)]"
                        : "border-transparent text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground",
                    )}
                    aria-label={t(item.labelKey)}
                    aria-current={isActive ? "page" : undefined}
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.94 }}
                    transition={{ type: "spring", stiffness: 400, damping: 25 }}
                  >
                    <item.icon className="size-[18px]" />
                  </motion.button>
                </TooltipTrigger>
                <TooltipContent side="right">{t(item.labelKey)}</TooltipContent>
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
                      "flex h-11 w-11 items-center justify-center rounded-[1.1rem] border transition-colors cursor-pointer",
                      isActive
                        ? "border-primary/40 bg-primary text-primary-foreground shadow-[0_14px_24px_oklch(0.58_0.07_63/0.18)]"
                        : "border-transparent text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground",
                    )}
                    aria-label={t(item.labelKey)}
                    aria-current={isActive ? "page" : undefined}
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.94 }}
                    transition={{ type: "spring", stiffness: 400, damping: 25 }}
                  >
                    <item.icon className="size-[18px]" />
                  </motion.button>
                </TooltipTrigger>
                <TooltipContent side="right">{t(item.labelKey)}</TooltipContent>
              </Tooltip>
            );
          })}
        </TooltipProvider>

        {getUserRole() === "admin" && (
          <TooltipProvider>
            <Tooltip>
              <TooltipTrigger asChild>
                <button
                  onClick={() => router.push("/admin")}
                  className="flex h-11 w-11 items-center justify-center rounded-[1.1rem] border border-transparent text-muted-foreground transition-colors cursor-pointer hover:bg-sidebar-accent hover:text-sidebar-foreground"
                  aria-label={t("admin" as Parameters<typeof t>[0])}
                >
                  <Shield className="size-[18px]" />
                </button>
              </TooltipTrigger>
              <TooltipContent side="right">{t("admin" as Parameters<typeof t>[0])}</TooltipContent>
            </Tooltip>
          </TooltipProvider>
        )}
      </div>

      <div
        className={cn(
          "flex-1 min-h-0 min-w-0 overflow-hidden transition-opacity duration-200 ease-in-out",
          collapsed ? "pointer-events-none opacity-0" : "opacity-100",
        )}
      >
        {children}
      </div>
    </div>
  );
}

function DesktopTabSidebar({
  activeTab,
}: {
  activeTab: TabId;
}) {
  const router = useRouter();
  const t = useTranslations("nav");

  return (
    <div className="flex h-full flex-col items-center gap-2 px-2 py-4">
      <div className="paper-chip rounded-full px-2.5 py-1 text-[10px] font-medium">BB</div>
      <TooltipProvider>
        {DESKTOP_TOP_TAB_ITEMS.map((item) => {
          const isActive = item.id === activeTab;
          return (
            <Tooltip key={item.id}>
              <TooltipTrigger asChild>
                <motion.button
                  onClick={() => router.push(item.path)}
                  className={cn(
                    "flex h-11 w-11 items-center justify-center rounded-[1.1rem] border transition-colors cursor-pointer",
                    isActive
                      ? "border-primary/40 bg-primary text-primary-foreground shadow-[0_14px_24px_oklch(0.58_0.07_63/0.18)]"
                      : "border-transparent text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground",
                  )}
                  aria-label={t(item.labelKey)}
                  aria-current={isActive ? "page" : undefined}
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.94 }}
                  transition={{ type: "spring", stiffness: 400, damping: 25 }}
                >
                  <item.icon className="size-[18px]" />
                </motion.button>
              </TooltipTrigger>
              <TooltipContent side="right">{t(item.labelKey)}</TooltipContent>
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
                    "flex h-11 w-11 items-center justify-center rounded-[1.1rem] border transition-colors cursor-pointer",
                    isActive
                      ? "border-primary/40 bg-primary text-primary-foreground shadow-[0_14px_24px_oklch(0.58_0.07_63/0.18)]"
                      : "border-transparent text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground",
                  )}
                  aria-label={t(item.labelKey)}
                  aria-current={isActive ? "page" : undefined}
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.94 }}
                  transition={{ type: "spring", stiffness: 400, damping: 25 }}
                >
                  <item.icon className="size-[18px]" />
                </motion.button>
              </TooltipTrigger>
              <TooltipContent side="right">{t(item.labelKey)}</TooltipContent>
            </Tooltip>
          );
        })}
      </TooltipProvider>

      {getUserRole() === "admin" && (
        <TooltipProvider>
          <Tooltip>
            <TooltipTrigger asChild>
              <button
                onClick={() => router.push("/admin")}
                className="flex h-11 w-11 items-center justify-center rounded-[1.1rem] border border-transparent text-muted-foreground transition-colors cursor-pointer hover:bg-sidebar-accent hover:text-sidebar-foreground"
                aria-label={t("admin" as Parameters<typeof t>[0])}
              >
                <Shield className="size-[18px]" />
              </button>
            </TooltipTrigger>
            <TooltipContent side="right">{t("admin" as Parameters<typeof t>[0])}</TooltipContent>
          </Tooltip>
        </TooltipProvider>
      )}
    </div>
  );
}

function MobileBottomNav({
  activeTab,
}: {
  activeTab: TabId;
}) {
  const router = useRouter();
  const t = useTranslations("nav");

  return (
    <nav
      aria-label="Main navigation"
      className="fixed bottom-0 left-0 right-0 z-50 flex items-center justify-around border-t border-paper-border bg-paper/94 shadow-[0_-10px_24px_oklch(0.31_0.03_55/0.08)] backdrop-blur-xl md:hidden safe-area-pb"
    >
      {TAB_ITEMS.map((item) => {
        const isActive = item.id === activeTab;
        return (
          <motion.button
            key={item.id}
            onClick={() => router.push(item.path)}
            aria-label={t(item.labelKey)}
            aria-current={isActive ? "page" : undefined}
            className={cn(
              "flex flex-col items-center gap-1 px-4 py-2 text-xs transition-colors cursor-pointer",
              isActive ? "text-primary" : "text-muted-foreground active:text-primary",
            )}
            whileTap={{ scale: 0.92 }}
            transition={{ type: "spring", stiffness: 400, damping: 25 }}
          >
            <motion.div
              className={cn(
                "flex h-8 w-8 items-center justify-center rounded-full",
                isActive && "bg-gold-soft text-primary",
              )}
              animate={isActive ? { scale: [1, 1.08, 1] } : { scale: 1 }}
              transition={{ duration: 0.3 }}
            >
              <item.icon className={cn("size-5", isActive && "stroke-[2.4]")} />
            </motion.div>
            <span className={cn(isActive && "font-medium")}>{t(item.labelKey)}</span>
          </motion.button>
        );
      })}
    </nav>
  );
}

function getActiveTab(pathname: string): TabId {
  if (pathname.startsWith("/social") || pathname.startsWith("/diary") || pathname.startsWith("/moments")) {
    return "social";
  }
  if (pathname.startsWith("/settings")) {
    return "settings";
  }
  return "messages";
}
