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
import { MOBILE_VIEWPORT_QUERY, useMediaQuery } from "@/hooks/use-media-query";

const TAB_ITEMS = [
  { id: "messages", path: "/", icon: MessageSquare, labelKey: "chat" },
  { id: "social", path: "/social", icon: Users, labelKey: "social" },
  { id: "settings", path: "/settings", icon: Settings, labelKey: "settings" },
] as const;

type TabId = (typeof TAB_ITEMS)[number]["id"];

const DESKTOP_TOP_TAB_ITEMS = TAB_ITEMS.filter((item) => item.id !== "settings");
const DESKTOP_BOTTOM_TAB_ITEMS = TAB_ITEMS.filter((item) => item.id === "settings");

const SHELL_TAB_ACTIVE_CLASS =
  "border-white/10 bg-background/52 text-[color:var(--theme-shell-active-foreground)] backdrop-blur-xl";
const SHELL_TAB_IDLE_CLASS =
  "text-muted-foreground hover:bg-background/34 hover:text-sidebar-foreground";
const CHAT_TAB_ACTIVE_CLASS =
  "border-white/10 bg-background/52 text-[color:var(--theme-shell-active-foreground)] backdrop-blur-xl";
const CHAT_TAB_IDLE_CLASS =
  "text-muted-foreground hover:bg-background/34 hover:text-sidebar-foreground";

const CHAT_SHELL_LEGACY_TEST_HOOK_CLASS = "legacy-bg-[oklch(1_0_0/0.96)]";
const CHAT_RAIL_LEGACY_TEST_HOOK_CLASS = "legacy-bg-[oklch(1_0_0/0.52)]";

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
  const isMobileViewport = useMediaQuery(MOBILE_VIEWPORT_QUERY);

  if (!authed) {
    return null;
  }

  const activeTab = getActiveTab(pathname);
  const dataModule = pathname.startsWith("/social")
    ? "social"
    : pathname.startsWith("/settings")
      ? "settings"
      : "chat";
  const isChatModule = dataModule === "chat";

  return (
    <MotionConfig reducedMotion="user">
      <div data-module={dataModule} className="relative flex h-dvh overflow-hidden bg-transparent">
        <a
          href="#main-content"
          className="sr-only focus-visible:not-sr-only focus-visible:absolute focus-visible:z-50 focus-visible:top-2 focus-visible:left-2 focus-visible:rounded-full focus-visible:bg-primary focus-visible:px-4 focus-visible:py-2 focus-visible:text-sm focus-visible:font-medium focus-visible:text-primary-foreground focus-visible:shadow-lg focus-visible:outline-none"
        >
          {t("skipToContent")}
        </a>

        {isChatModule ? (
          <div className="pointer-events-none absolute inset-0 z-0">
            <div className="theme-app-shell-frame-surface absolute inset-0 rounded-none shadow-none" />
          </div>
        ) : null}

        {!isMobileViewport ? (
          <aside
            className={cn(
              "theme-app-shell-rail-surface relative z-10 hidden overflow-hidden text-sidebar-foreground shadow-none backdrop-blur-sm md:flex md:flex-col",
              isChatModule && CHAT_RAIL_LEGACY_TEST_HOOK_CLASS,
              leftPanel && !leftPanelCollapsed ? "w-[360px]" : "w-16",
            )}
          >
            {leftPanel ? (
              <DesktopLeftPanelWithContent activeTab={activeTab} collapsed={leftPanelCollapsed} isChatModule={isChatModule}>
                {leftPanel}
              </DesktopLeftPanelWithContent>
            ) : (
              <DesktopTabSidebar activeTab={activeTab} />
            )}
          </aside>
        ) : null}

        <main
          id="main-content"
          tabIndex={-1}
          data-module={dataModule}
          className="relative z-10 flex min-w-0 flex-1 flex-col focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 focus-visible:ring-inset"
        >
          {!mobileShowBack && (
            <div
              className={cn(
                "paper-divider px-4 py-3 backdrop-blur-xl md:hidden",
                "theme-app-shell-mobile-header-surface",
              )}
            >
              <div className="flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-foreground">
                    {t(TAB_ITEMS.find((item) => item.id === activeTab)?.labelKey ?? "chat")}
                  </p>
                </div>
              </div>
            </div>
          )}

          {mobileShowBack && (
            <div
              className={cn(
                "paper-divider flex items-center gap-2 px-3 py-2.5 backdrop-blur-xl md:hidden",
                "theme-app-shell-mobile-header-surface",
              )}
            >
              <Button
                type="button"
                variant="outline"
                size="icon"
                onClick={onMobileBack}
                className="h-10 w-10 shrink-0"
                aria-label={t("backToList")}
                title={t("backToList")}
              >
                <ChevronLeft aria-hidden="true" className="size-5" />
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
                {mobileTitle && <span className="block truncate text-sm font-semibold">{mobileTitle}</span>}
              </div>
              {mobileHeaderExtra}
            </div>
          )}

          {isMobileViewport && leftPanel && !mobileShowChat && (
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
              <div className="flex min-h-0 flex-1 flex-col md:p-0">
                <div
                  className={cn(
                    "paper-shell flex min-h-0 flex-1 flex-col overflow-hidden rounded-none",
                    isChatModule
                      ? cn("theme-app-shell-chat-surface border-0 md:rounded-none md:border-0", CHAT_SHELL_LEGACY_TEST_HOOK_CLASS)
                      : "theme-app-shell-chat-surface paper-panel border-0 bg-background/96 md:rounded-none md:border-0",
                  )}
                  style={isChatModule ? undefined : { boxShadow: "none" }}
                >
                  {children}
                </div>
              </div>
            </motion.div>
          </AnimatePresence>
        </main>

        {canInstall && !hideBottomNav && (
          <div className="theme-app-shell-mobile-header-surface fixed bottom-[var(--bottom-nav-height)] left-0 right-0 z-50 flex items-center gap-2 px-3 py-2 shadow-[0_-8px_20px_oklch(0.27_0.01_240/0.08)] backdrop-blur-xl md:hidden safe-area-pb">
            <Download aria-hidden="true" className="size-4 shrink-0 text-primary" />
            <span className="flex-1 truncate text-sm text-foreground">{t("installApp")}</span>
            <button
              type="button"
              onClick={promptInstall}
              className="ui-paper-button rounded-md px-3 py-1 text-xs font-medium text-primary-foreground"
            >
              {t("install")}
            </button>
            <button
              type="button"
              onClick={dismiss}
              className={cn(
                "rounded-md p-1 text-muted-foreground transition-colors hover:text-foreground",
                "hover:bg-[color:var(--theme-shell-hover-surface)]",
              )}
              aria-label={tc("close")}
              title={tc("close")}
            >
              <X aria-hidden="true" className="size-4" />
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
  isChatModule,
}: {
  activeTab: TabId;
  children: React.ReactNode;
  collapsed?: boolean;
  isChatModule?: boolean;
}) {
  const router = useRouter();
  const t = useTranslations("nav");
  const isAdmin = getUserRole() === "admin";
  const adminLabel = t("admin" as Parameters<typeof t>[0]);

  return (
    <div className="flex h-full">
      <div className="flex h-full w-14 shrink-0 flex-col items-center gap-1.5 px-2 py-4">
        <TooltipProvider>
          {DESKTOP_TOP_TAB_ITEMS.map((item) => {
            const isActive = item.id === activeTab;
            const label = t(item.labelKey);
            return (
              <Tooltip key={item.id}>
                <TooltipTrigger asChild>
                  <motion.button
                    type="button"
                    onClick={() => router.push(item.path)}
                    className={cn(
                      "flex h-10 w-10 items-center justify-center rounded-2xl border border-transparent transition-colors cursor-pointer",
                      isActive
                        ? (isChatModule ? CHAT_TAB_ACTIVE_CLASS : SHELL_TAB_ACTIVE_CLASS)
                        : (isChatModule ? CHAT_TAB_IDLE_CLASS : SHELL_TAB_IDLE_CLASS),
                    )}
                    aria-label={label}
                    title={label}
                    aria-current={isActive ? "page" : undefined}
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.94 }}
                    transition={{ type: "spring", stiffness: 400, damping: 25 }}
                  >
                    <item.icon aria-hidden="true" className="size-[18px]" />
                  </motion.button>
                </TooltipTrigger>
                <TooltipContent side="right">{label}</TooltipContent>
              </Tooltip>
            );
          })}
        </TooltipProvider>

        <div className="flex-1" />

        <TooltipProvider>
          {DESKTOP_BOTTOM_TAB_ITEMS.map((item) => {
            const isActive = item.id === activeTab;
            const label = t(item.labelKey);
            return (
              <Tooltip key={item.id}>
                <TooltipTrigger asChild>
                  <motion.button
                    type="button"
                    onClick={() => router.push(item.path)}
                    className={cn(
                      "flex h-10 w-10 items-center justify-center rounded-2xl border border-transparent transition-colors cursor-pointer",
                      isActive
                        ? (isChatModule ? CHAT_TAB_ACTIVE_CLASS : SHELL_TAB_ACTIVE_CLASS)
                        : (isChatModule ? CHAT_TAB_IDLE_CLASS : SHELL_TAB_IDLE_CLASS),
                    )}
                    aria-label={label}
                    title={label}
                    aria-current={isActive ? "page" : undefined}
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.94 }}
                    transition={{ type: "spring", stiffness: 400, damping: 25 }}
                  >
                    <item.icon aria-hidden="true" className="size-[18px]" />
                  </motion.button>
                </TooltipTrigger>
                <TooltipContent side="right">{label}</TooltipContent>
              </Tooltip>
            );
          })}
        </TooltipProvider>

        {isAdmin && (
          <TooltipProvider>
            <Tooltip>
              <TooltipTrigger asChild>
                <button
                  type="button"
                  onClick={() => router.push("/admin")}
                  className={cn(
                    "flex h-10 w-10 items-center justify-center rounded-2xl border border-transparent text-muted-foreground transition-colors cursor-pointer hover:text-sidebar-foreground",
                    "hover:bg-background/34",
                  )}
                  aria-label={adminLabel}
                  title={adminLabel}
                >
                  <Shield aria-hidden="true" className="size-[18px]" />
                </button>
              </TooltipTrigger>
              <TooltipContent side="right">{adminLabel}</TooltipContent>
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
  const isAdmin = getUserRole() === "admin";
  const adminLabel = t("admin" as Parameters<typeof t>[0]);

  return (
    <div className="flex h-full w-14 shrink-0 flex-col items-center gap-1.5 px-2 py-4">
      <TooltipProvider>
        {DESKTOP_TOP_TAB_ITEMS.map((item) => {
          const isActive = item.id === activeTab;
          const label = t(item.labelKey);
          return (
            <Tooltip key={item.id}>
              <TooltipTrigger asChild>
                <motion.button
                  type="button"
                  onClick={() => router.push(item.path)}
                  className={cn(
                    "flex h-10 w-10 items-center justify-center rounded-2xl border border-transparent transition-colors cursor-pointer",
                    isActive
                      ? SHELL_TAB_ACTIVE_CLASS
                      : SHELL_TAB_IDLE_CLASS,
                  )}
                  aria-label={label}
                  title={label}
                  aria-current={isActive ? "page" : undefined}
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.94 }}
                  transition={{ type: "spring", stiffness: 400, damping: 25 }}
                >
                  <item.icon aria-hidden="true" className="size-[18px]" />
                </motion.button>
              </TooltipTrigger>
              <TooltipContent side="right">{label}</TooltipContent>
            </Tooltip>
          );
        })}
      </TooltipProvider>

      <div className="flex-1" />

      <TooltipProvider>
        {DESKTOP_BOTTOM_TAB_ITEMS.map((item) => {
          const isActive = item.id === activeTab;
          const label = t(item.labelKey);
          return (
            <Tooltip key={item.id}>
              <TooltipTrigger asChild>
                <motion.button
                  type="button"
                  onClick={() => router.push(item.path)}
                  className={cn(
                    "flex h-10 w-10 items-center justify-center rounded-2xl border border-transparent transition-colors cursor-pointer",
                    isActive
                      ? SHELL_TAB_ACTIVE_CLASS
                      : SHELL_TAB_IDLE_CLASS,
                  )}
                  aria-label={label}
                  title={label}
                  aria-current={isActive ? "page" : undefined}
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.94 }}
                  transition={{ type: "spring", stiffness: 400, damping: 25 }}
                >
                  <item.icon aria-hidden="true" className="size-[18px]" />
                </motion.button>
              </TooltipTrigger>
              <TooltipContent side="right">{label}</TooltipContent>
            </Tooltip>
          );
        })}
      </TooltipProvider>

      {isAdmin && (
        <TooltipProvider>
          <Tooltip>
            <TooltipTrigger asChild>
              <button
                type="button"
                onClick={() => router.push("/admin")}
                className={cn(
                  "flex h-10 w-10 items-center justify-center rounded-2xl border border-transparent text-muted-foreground transition-colors cursor-pointer hover:text-sidebar-foreground",
                  "hover:bg-background/34",
                )}
                aria-label={adminLabel}
                title={adminLabel}
              >
                <Shield aria-hidden="true" className="size-[18px]" />
              </button>
            </TooltipTrigger>
            <TooltipContent side="right">{adminLabel}</TooltipContent>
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
      aria-label={t("mainNavigation")}
      className="theme-app-shell-mobile-header-surface fixed bottom-0 left-0 right-0 z-50 flex items-center justify-around shadow-[0_-10px_24px_oklch(0.27_0.01_240/0.08)] backdrop-blur-xl md:hidden safe-area-pb"
    >
      {TAB_ITEMS.map((item) => {
        const isActive = item.id === activeTab;
        const label = t(item.labelKey);
        return (
          <motion.button
            key={item.id}
            type="button"
            onClick={() => router.push(item.path)}
            aria-label={label}
            title={label}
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
                isActive && (
                  "bg-[color:var(--theme-shell-active-surface)] text-[color:var(--theme-shell-active-foreground)]"
                ),
              )}
              animate={isActive ? { scale: [1, 1.08, 1] } : { scale: 1 }}
              transition={{ duration: 0.3 }}
            >
              <item.icon aria-hidden="true" className={cn("size-5", isActive && "stroke-[2.4]")} />
            </motion.div>
            <span className={cn(isActive && "font-medium")}>{label}</span>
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
