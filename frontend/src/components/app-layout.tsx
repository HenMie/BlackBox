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

const SHELL_TAB_ACTIVE_CLASS =
  "border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)] text-[color:var(--theme-shell-accent)] shadow-none";
const SHELL_TAB_IDLE_CLASS =
  "text-muted-foreground hover:bg-[color:var(--theme-shell-hover-surface)] hover:text-sidebar-foreground";
const CHAT_TAB_ACTIVE_CLASS =
  "border-[color:var(--ink-blue)]/40 bg-[color:var(--ink-blue)]/8 text-[color:var(--ink-blue)] shadow-none";
const CHAT_TAB_IDLE_CLASS =
  "text-muted-foreground hover:bg-paper-muted/16 hover:text-sidebar-foreground";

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

        <div className="pointer-events-none absolute inset-0 z-0">
          <div
            className={cn(
              "absolute shadow-none",
              isChatModule ? "inset-0 rounded-none bg-[oklch(1_0_0/0.82)]" : "inset-[20px] rounded-[1rem] md:inset-[18px]",
            )}
            style={isChatModule ? undefined : { background: "var(--theme-app-shell-frame-surface)" }}
          />
          {!isChatModule && (
            <>
              <div
                className="absolute inset-x-8 top-6 h-20 rounded-full opacity-10 blur-3xl"
                style={{ background: "radial-gradient(circle, var(--theme-shell-accent-glow), transparent 68%)" }}
              />
              <div
                className="absolute right-16 top-20 h-16 w-28 rounded-full opacity-10 blur-2xl"
                style={{ background: "radial-gradient(circle, var(--theme-shell-secondary-glow), transparent 72%)" }}
              />
            </>
          )}
        </div>

        <aside
          className={cn(
            isChatModule
              ? "relative z-10 hidden overflow-hidden bg-[oklch(1_0_0/0.52)] text-sidebar-foreground shadow-none backdrop-blur-sm md:flex md:flex-col"
              : "theme-app-shell-rail-surface relative z-10 hidden overflow-hidden text-sidebar-foreground shadow-none backdrop-blur-sm md:flex md:flex-col",
            leftPanel && !leftPanelCollapsed ? "w-[360px]" : "w-16",
          )}
        >
          {leftPanel ? (
            <DesktopLeftPanelWithContent activeTab={activeTab} collapsed={leftPanelCollapsed} isChatModule={isChatModule}>
              {leftPanel}
            </DesktopLeftPanelWithContent>
          ) : (
            <DesktopTabSidebar activeTab={activeTab} isChatModule={isChatModule} />
          )}
        </aside>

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
                isChatModule ? "bg-surface-header/80" : "theme-app-shell-mobile-header-surface",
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
                isChatModule ? "bg-surface-header/82" : "theme-app-shell-mobile-header-surface",
              )}
            >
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
              <div className={cn("flex min-h-0 flex-1 flex-col", isChatModule ? "md:p-0" : "md:p-4")}>
                <div
                  className={cn(
                    "paper-shell flex min-h-0 flex-1 flex-col overflow-hidden rounded-none",
                    isChatModule
                      ? "border-0 bg-[oklch(1_0_0/0.96)] md:rounded-none md:border-0"
                      : "theme-app-shell-chat-surface paper-panel border-x-0 border-b-0 border-t-0 md:rounded-xl md:border",
                  )}
                >
                  {children}
                </div>
              </div>
            </motion.div>
          </AnimatePresence>
        </main>

        {canInstall && !hideBottomNav && (
          <div className="fixed bottom-[var(--bottom-nav-height)] left-0 right-0 z-50 flex items-center gap-2 bg-paper/92 px-3 py-2 shadow-[0_-8px_20px_oklch(0.31_0.03_55/0.08)] backdrop-blur-xl md:hidden safe-area-pb">
            <Download className="size-4 shrink-0 text-primary" />
            <span className="flex-1 truncate text-sm text-foreground">{t("installApp")}</span>
            <button
              onClick={promptInstall}
              className="ui-paper-button rounded-md px-3 py-1 text-xs font-medium text-primary-foreground"
            >
              {t("install")}
            </button>
            <button
              onClick={dismiss}
              className={cn(
                "rounded-md p-1 text-muted-foreground transition-colors hover:text-foreground",
                isChatModule ? "hover:bg-paper-muted/72" : "hover:bg-[color:var(--theme-shell-hover-surface)]",
              )}
              aria-label={tc("close")}
              title={tc("close")}
            >
              <X className="size-4" />
            </button>
          </div>
        )}

        {!hideBottomNav && <MobileBottomNav activeTab={activeTab} isChatModule={isChatModule} />}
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

  return (
    <div className="flex h-full">
      <div className="flex h-full w-14 shrink-0 flex-col items-center gap-1.5 px-2 py-4">
        <TooltipProvider>
          {DESKTOP_TOP_TAB_ITEMS.map((item) => {
            const isActive = item.id === activeTab;
            return (
              <Tooltip key={item.id}>
                <TooltipTrigger asChild>
                  <motion.button
                    onClick={() => router.push(item.path)}
                    className={cn(
                      "flex h-10 w-10 items-center justify-center rounded-md border-l border-transparent transition-colors cursor-pointer",
                      isActive
                        ? (isChatModule ? CHAT_TAB_ACTIVE_CLASS : SHELL_TAB_ACTIVE_CLASS)
                        : (isChatModule ? CHAT_TAB_IDLE_CLASS : SHELL_TAB_IDLE_CLASS),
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
                      "flex h-10 w-10 items-center justify-center rounded-md border-l border-transparent transition-colors cursor-pointer",
                      isActive
                        ? (isChatModule ? CHAT_TAB_ACTIVE_CLASS : SHELL_TAB_ACTIVE_CLASS)
                        : (isChatModule ? CHAT_TAB_IDLE_CLASS : SHELL_TAB_IDLE_CLASS),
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
                  className={cn(
                    "flex h-10 w-10 items-center justify-center rounded-md border-l border-transparent text-muted-foreground transition-colors cursor-pointer hover:text-sidebar-foreground",
                    isChatModule ? "hover:bg-paper-muted/16" : "hover:bg-[color:var(--theme-shell-hover-surface)]",
                  )}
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
  isChatModule,
}: {
  activeTab: TabId;
  isChatModule?: boolean;
}) {
  const router = useRouter();
  const t = useTranslations("nav");

  return (
    <div className="flex h-full flex-col items-center gap-1.5 px-2 py-4">
      <TooltipProvider>
        {DESKTOP_TOP_TAB_ITEMS.map((item) => {
          const isActive = item.id === activeTab;
          return (
            <Tooltip key={item.id}>
              <TooltipTrigger asChild>
                <motion.button
                  onClick={() => router.push(item.path)}
                  className={cn(
                    "flex h-10 w-10 items-center justify-center rounded-md border-l border-transparent transition-colors cursor-pointer",
                    isActive
                      ? SHELL_TAB_ACTIVE_CLASS
                      : SHELL_TAB_IDLE_CLASS,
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
                    "flex h-10 w-10 items-center justify-center rounded-md border-l border-transparent transition-colors cursor-pointer",
                    isActive
                      ? SHELL_TAB_ACTIVE_CLASS
                      : SHELL_TAB_IDLE_CLASS,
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
                className={cn(
                  "flex h-10 w-10 items-center justify-center rounded-md border-l border-transparent text-muted-foreground transition-colors cursor-pointer hover:text-sidebar-foreground",
                  isChatModule ? "hover:bg-paper-muted/16" : "hover:bg-[color:var(--theme-shell-hover-surface)]",
                )}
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
  isChatModule,
}: {
  activeTab: TabId;
  isChatModule?: boolean;
}) {
  const router = useRouter();
  const t = useTranslations("nav");

  return (
    <nav
      aria-label="Main navigation"
      className="fixed bottom-0 left-0 right-0 z-50 flex items-center justify-around bg-paper/94 shadow-[0_-10px_24px_oklch(0.31_0.03_55/0.08)] backdrop-blur-xl md:hidden safe-area-pb"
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
                isActive && (
                  isChatModule
                    ? "bg-paper-muted/80 text-primary"
                    : "bg-[color:var(--theme-shell-accent-soft)] text-[color:var(--theme-shell-accent)]"
                ),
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
