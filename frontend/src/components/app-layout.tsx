"use client";

import { useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import { useTranslations } from "next-intl";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import { pageVariants, MOTION_DURATION, MOTION_EASE } from "@/components/motion";
import {
  Compass,
  MessageSquare,
  UsersRound,
  Settings,
  ChevronLeft,
  Download,
  PanelLeftClose,
  PanelLeftOpen,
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
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import {
  COMPACT_DESKTOP_VIEWPORT_QUERY,
  MEDIUM_VIEWPORT_QUERY,
  useMediaQuery,
} from "@/hooks/use-media-query";

const TAB_ITEMS = [
  { id: "messages", path: "/", icon: MessageSquare, labelKey: "chat" },
  { id: "friends", path: "/friends", icon: UsersRound, labelKey: "friends" },
  { id: "discovery", path: "/social", icon: Compass, labelKey: "discovery" },
  { id: "settings", path: "/settings", icon: Settings, labelKey: "settings" },
] as const;

type TabId = (typeof TAB_ITEMS)[number]["id"];

const DESKTOP_TOP_TAB_ITEMS = TAB_ITEMS.filter((item) => item.id !== "settings");
const DESKTOP_BOTTOM_TAB_ITEMS = TAB_ITEMS.filter((item) => item.id === "settings");
const DESKTOP_RAIL_STORAGE_KEY = "blackbox:desktop-rail-expanded";
const COLLAPSED_RAIL_WIDTH = 90;
const EXPANDED_RAIL_WIDTH = 280;
const DESKTOP_MIDDLE_PANEL_WIDTH = 320;

const SHELL_TAB_ACTIVE_CLASS =
  "border-white/10 bg-background/52 text-[color:var(--theme-shell-active-foreground)] backdrop-blur-xl";
const SHELL_TAB_IDLE_CLASS =
  "text-muted-foreground hover:bg-background/34 hover:text-sidebar-foreground";
const CHAT_TAB_ACTIVE_CLASS =
  "chat-nav-item-active text-[color:var(--chat-accent-strong)]";
const CHAT_TAB_IDLE_CLASS =
  "chat-nav-item-idle text-muted-foreground";

type LeftPanelVariant = "conversation" | "friends" | "discovery" | "settings";

interface AppLayoutProps {
  children: React.ReactNode;
  leftPanel?: React.ReactNode;
  leftPanelVariant?: LeftPanelVariant;
  mobileShowBack?: boolean;
  onMobileBack?: () => void;
  mobileTitle?: string;
  mobileAvatar?: { src?: string; fallback: string };
  mobileShowChat?: boolean;
  hideBottomNav?: boolean;
  mobileHideTitleBar?: boolean;
  mobileHeaderExtra?: React.ReactNode;
}

export function AppLayout({
  children,
  leftPanel,
  leftPanelVariant = "conversation",
  mobileShowBack,
  onMobileBack,
  mobileTitle,
  mobileAvatar,
  mobileShowChat,
  hideBottomNav,
  mobileHideTitleBar,
  mobileHeaderExtra,
}: AppLayoutProps) {
  const pathname = usePathname();
  const authed = useAuthGuard();
  const t = useTranslations("nav");
  const tc = useTranslations("common");
  const { canInstall, promptInstall, dismiss } = usePwaInstall();
  const isCompactViewport = useMediaQuery(MEDIUM_VIEWPORT_QUERY);
  const isCompactDesktopViewport = useMediaQuery(COMPACT_DESKTOP_VIEWPORT_QUERY);
  const [savedRailExpanded, setSavedRailExpanded] = useState<boolean | null>(() => {
    if (typeof window === "undefined") return null;
    const storedValue = window.localStorage.getItem(DESKTOP_RAIL_STORAGE_KEY);
    return storedValue === "true" || storedValue === "false"
      ? storedValue === "true"
      : null;
  });

  if (!authed) {
    return null;
  }

  const activeTab = getActiveTab(pathname);
  const dataModule = pathname.startsWith("/social")
    ? "social"
    : pathname.startsWith("/friends")
      ? "friends"
    : pathname.startsWith("/settings")
      ? "settings"
      : "chat";
  const isChatModule = dataModule === "chat";
  const usesWarmRelationshipShell = isChatModule || dataModule === "friends";
  const preferredRailExpanded = savedRailExpanded ?? false;
  const railExpanded = !isCompactDesktopViewport && preferredRailExpanded;
  const railWidth = railExpanded ? EXPANDED_RAIL_WIDTH : COLLAPSED_RAIL_WIDTH;
  const leftPanelWidth = DESKTOP_MIDDLE_PANEL_WIDTH;

  const handleRailExpandedChange = (expanded: boolean) => {
    setSavedRailExpanded(expanded);
    window.localStorage.setItem(DESKTOP_RAIL_STORAGE_KEY, String(expanded));
  };

  return (
    <MotionConfig reducedMotion="user">
      <div
        data-module={dataModule}
        data-pwa-install={canInstall ? "visible" : undefined}
        className={cn(
          "relative flex h-dvh overflow-hidden bg-transparent",
          usesWarmRelationshipShell && "chat-app-frame",
        )}
      >
        <a
          href="#main-content"
          className="sr-only focus-visible:not-sr-only focus-visible:absolute focus-visible:z-50 focus-visible:top-2 focus-visible:left-2 focus-visible:rounded-full focus-visible:bg-primary focus-visible:px-4 focus-visible:py-2 focus-visible:text-sm focus-visible:font-medium focus-visible:text-primary-foreground focus-visible:shadow-lg focus-visible:outline-none"
        >
          {t("skipToContent")}
        </a>

        {isChatModule ? (
          <div className="pointer-events-none absolute inset-0 z-0">
            <div className="chat-app-frame absolute inset-0" />
          </div>
        ) : null}

        {!isCompactViewport ? (
          <motion.aside
            data-desktop-rail-expanded={railExpanded ? "true" : "false"}
            animate={{ width: railWidth + (leftPanel ? leftPanelWidth : 0) }}
            initial={false}
            transition={{ duration: MOTION_DURATION.normal, ease: MOTION_EASE.out }}
            style={{ boxShadow: "none" }}
            className={cn(
              "theme-app-shell-rail-surface relative z-10 hidden shrink-0 overflow-hidden text-sidebar-foreground shadow-none lg:flex lg:flex-col",
              usesWarmRelationshipShell && "chat-sidebar-surface",
            )}
          >
            {leftPanel ? (
              <DesktopLeftPanelWithContent
                activeTab={activeTab}
                railExpanded={railExpanded}
                railWidth={railWidth}
                panelWidth={leftPanelWidth}
                panelVariant={leftPanelVariant}
                usesWarmRelationshipShell={usesWarmRelationshipShell}
                showExpansionToggle={!isCompactDesktopViewport}
                onRailExpandedChange={handleRailExpandedChange}
              >
                {leftPanel}
              </DesktopLeftPanelWithContent>
            ) : (
              <DesktopNavigationRail
                activeTab={activeTab}
                expanded={railExpanded}
                width={railWidth}
                usesWarmRelationshipShell={usesWarmRelationshipShell}
                showExpansionToggle={!isCompactDesktopViewport}
                onExpandedChange={handleRailExpandedChange}
              />
            )}
          </motion.aside>
        ) : null}

        <main
          id="main-content"
          tabIndex={-1}
          data-module={dataModule}
          className="relative z-10 flex min-w-0 flex-1 flex-col focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 focus-visible:ring-inset"
        >
          {!mobileShowBack && !mobileHideTitleBar && (
            <div
              className={cn(
                "px-4 py-3 lg:hidden",
                "theme-app-shell-mobile-header-surface chat-mobile-header-surface",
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
                "flex min-h-16 items-center gap-2 px-2.5 py-2 lg:hidden",
                "theme-app-shell-mobile-header-surface chat-mobile-header-surface",
              )}
            >
              <Button
                type="button"
                variant="ghost"
                size="icon"
                onClick={onMobileBack}
                className="h-11 w-11 shrink-0 rounded-xl text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground"
                aria-label={t("backToList")}
                title={t("backToList")}
              >
                <ChevronLeft aria-hidden="true" className="size-5" />
              </Button>
              {mobileAvatar && (
                <Avatar className="h-10 w-10 border border-[color:var(--chat-divider)]">
                  <AvatarImage src={mobileAvatar.src} />
                  <AvatarFallback className="bg-primary/12 text-primary text-xs font-semibold">
                    {mobileAvatar.fallback}
                  </AvatarFallback>
                </Avatar>
              )}
              <div className="min-w-0 flex-1">
                {mobileTitle && <span className="block truncate text-sm font-semibold">{mobileTitle}</span>}
              </div>
              {mobileHeaderExtra}
            </div>
          )}

          {isCompactViewport && leftPanel && !mobileShowChat && (
            <div className="flex min-h-0 flex-1 flex-col lg:hidden">{leftPanel}</div>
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
                !hideBottomNav && "pb-[calc(var(--bottom-nav-height)+env(safe-area-inset-bottom))] lg:pb-0",
                leftPanel && !mobileShowChat && "hidden lg:flex",
              )}
            >
              <div className="flex min-h-0 flex-1 flex-col lg:p-0">
                <div
                  className={cn(
                    "paper-shell flex min-h-0 flex-1 flex-col overflow-hidden rounded-none",
                    isChatModule
                      ? "theme-app-shell-chat-surface chat-main-surface border-0 shadow-none"
                      : "theme-app-shell-chat-surface border-0 bg-background/96 lg:rounded-none lg:border-0",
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
          <div className="theme-app-shell-mobile-header-surface chat-mobile-header-surface fixed bottom-[var(--bottom-nav-height)] left-0 right-0 z-50 flex items-center gap-2 border-t px-3 py-2 lg:hidden safe-area-pb">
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
                "flex h-11 w-11 items-center justify-center rounded-xl text-muted-foreground transition-colors hover:text-foreground",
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
  railExpanded,
  railWidth,
  panelWidth,
  panelVariant,
  usesWarmRelationshipShell,
  showExpansionToggle,
  onRailExpandedChange,
}: {
  activeTab: TabId;
  children: React.ReactNode;
  railExpanded: boolean;
  railWidth: number;
  panelWidth: number;
  panelVariant: LeftPanelVariant;
  usesWarmRelationshipShell: boolean;
  showExpansionToggle: boolean;
  onRailExpandedChange: (expanded: boolean) => void;
}) {
  return (
    <div className="flex h-full">
      <DesktopNavigationRail
        activeTab={activeTab}
        expanded={railExpanded}
        width={railWidth}
        usesWarmRelationshipShell={usesWarmRelationshipShell}
        showExpansionToggle={showExpansionToggle}
        onExpandedChange={onRailExpandedChange}
      />

      <div
        id="desktop-left-panel"
        data-left-panel-variant={panelVariant}
        className="app-middle-panel-shell min-h-0 shrink-0 overflow-hidden shadow-none"
        style={{ width: panelWidth, boxShadow: "none" }}
      >
        {children}
      </div>
    </div>
  );
}

function DesktopNavigationRail({
  activeTab,
  expanded,
  width,
  usesWarmRelationshipShell,
  showExpansionToggle,
  onExpandedChange,
}: {
  activeTab: TabId;
  expanded: boolean;
  width: number;
  usesWarmRelationshipShell: boolean;
  showExpansionToggle: boolean;
  onExpandedChange: (expanded: boolean) => void;
}) {
  const router = useRouter();
  const t = useTranslations("nav");
  const isAdmin = getUserRole() === "admin";

  return (
    <motion.div
      className={cn(
        "app-navigation-rail flex h-full shrink-0 flex-col overflow-hidden px-[22px] py-4",
        usesWarmRelationshipShell && "chat-nav-rail",
      )}
      animate={{ width }}
      initial={false}
      transition={{ duration: MOTION_DURATION.normal, ease: MOTION_EASE.out }}
      style={{ boxShadow: "none" }}
    >
      <div className="flex h-12 items-center gap-3 overflow-hidden">
        <DesktopBrandMark isAdmin={isAdmin} />
        <AnimatePresence initial={false}>
          {expanded ? (
            <motion.div
              key="brand-copy"
              initial={{ opacity: 0, x: -6 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -4 }}
              transition={{ duration: MOTION_DURATION.fast, ease: MOTION_EASE.out }}
              className="min-w-0 flex-1 whitespace-nowrap"
            >
              <p className="text-base font-semibold text-foreground">BlackBox</p>
              <p className="text-xs text-muted-foreground">{t("brandTagline")}</p>
            </motion.div>
          ) : null}
        </AnimatePresence>
      </div>

      <TooltipProvider>
        <nav aria-label={t("mainNavigation")} className="mt-8 flex flex-col gap-3">
          {DESKTOP_TOP_TAB_ITEMS.map((item) => (
            <DesktopNavigationItem
              key={item.id}
              item={item}
              activeTab={activeTab}
              expanded={expanded}
              usesWarmRelationshipShell={usesWarmRelationshipShell}
              onSelect={() => router.push(item.path)}
            />
          ))}
        </nav>

        <div className="flex-1" />

        <div className="flex flex-col gap-2">
          {DESKTOP_BOTTOM_TAB_ITEMS.map((item) => (
            <DesktopNavigationItem
              key={item.id}
              item={item}
              activeTab={activeTab}
              expanded={expanded}
              usesWarmRelationshipShell={usesWarmRelationshipShell}
              onSelect={() => router.push(item.path)}
            />
          ))}
          {showExpansionToggle ? (
            <Tooltip>
              <TooltipTrigger asChild>
                <motion.button
                  type="button"
                  onClick={() => onExpandedChange(!expanded)}
                  className={cn(
                    "flex h-11 items-center rounded-lg text-muted-foreground transition-colors hover:bg-[color:var(--chat-hover,var(--theme-shell-hover-surface))] hover:text-foreground",
                    expanded ? "w-full gap-3 px-3" : "w-11 justify-center",
                  )}
                  aria-label={expanded ? t("collapseNavigation") : t("expandNavigation")}
                  title={expanded ? t("collapseNavigation") : t("expandNavigation")}
                  aria-expanded={expanded}
                  whileTap={{ scale: 0.96 }}
                  transition={{ duration: MOTION_DURATION.fast, ease: MOTION_EASE.out }}
                >
                  {expanded ? (
                    <PanelLeftClose aria-hidden="true" className="size-[18px] shrink-0" />
                  ) : (
                    <PanelLeftOpen aria-hidden="true" className="size-[18px] shrink-0" />
                  )}
                  {expanded ? <span className="whitespace-nowrap text-sm">{t("collapseNavigation")}</span> : null}
                </motion.button>
              </TooltipTrigger>
              {!expanded ? <TooltipContent side="right">{t("expandNavigation")}</TooltipContent> : null}
            </Tooltip>
          ) : null}
        </div>
      </TooltipProvider>
    </motion.div>
  );
}

function DesktopNavigationItem({
  item,
  activeTab,
  expanded,
  usesWarmRelationshipShell,
  onSelect,
}: {
  item: (typeof TAB_ITEMS)[number];
  activeTab: TabId;
  expanded: boolean;
  usesWarmRelationshipShell: boolean;
  onSelect: () => void;
}) {
  const t = useTranslations("nav");
  const isActive = item.id === activeTab;
  const label = t(item.labelKey);
  const button = (
    <motion.button
      type="button"
      onClick={onSelect}
      className={cn(
        "flex h-11 items-center border border-transparent transition-colors cursor-pointer",
        expanded ? "w-full gap-3 rounded-lg px-3" : "w-11 justify-center rounded-full",
        isActive
          ? (usesWarmRelationshipShell ? CHAT_TAB_ACTIVE_CLASS : SHELL_TAB_ACTIVE_CLASS)
          : (usesWarmRelationshipShell ? CHAT_TAB_IDLE_CLASS : SHELL_TAB_IDLE_CLASS),
      )}
      aria-label={label}
      title={label}
      aria-current={isActive ? "page" : undefined}
      whileTap={{ scale: 0.96 }}
      transition={{ duration: MOTION_DURATION.fast, ease: MOTION_EASE.out }}
    >
      <item.icon aria-hidden="true" className="size-[18px] shrink-0" />
      {expanded ? <span className="whitespace-nowrap text-sm font-medium">{label}</span> : null}
    </motion.button>
  );

  if (expanded) return button;
  return (
    <Tooltip>
      <TooltipTrigger asChild>{button}</TooltipTrigger>
      <TooltipContent side="right">{label}</TooltipContent>
    </Tooltip>
  );
}

function DesktopBrandMark({ isAdmin }: { isAdmin: boolean }) {
  const router = useRouter();
  const t = useTranslations("nav");
  const mark = (
    <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-[color:var(--chat-brand,#f4a286)] text-base font-semibold text-[color:var(--chat-brand-foreground,#6f3f2d)]">
      B
    </span>
  );

  if (!isAdmin) {
    return <div aria-label="BlackBox">{mark}</div>;
  }

  return (
    <Popover>
      <PopoverTrigger asChild>
        <button type="button" aria-label={t("accountMenu")} title={t("accountMenu")}>
          {mark}
        </button>
      </PopoverTrigger>
      <PopoverContent side="right" align="start" className="w-48 p-1.5">
        <Button
          type="button"
          variant="ghost"
          className="w-full justify-start gap-2"
          onClick={() => router.push("/admin")}
        >
          <Shield aria-hidden="true" className="size-4" />
          {t("admin")}
        </Button>
      </PopoverContent>
    </Popover>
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
      className="theme-app-shell-mobile-header-surface chat-mobile-header-surface fixed bottom-0 left-0 right-0 z-50 flex items-center justify-around border-t lg:hidden safe-area-pb"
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
            whileTap={{ scale: 0.96 }}
            transition={{ duration: MOTION_DURATION.fast, ease: MOTION_EASE.out }}
          >
            <div
              className={cn(
                "flex h-8 w-8 items-center justify-center rounded-full",
                isActive && (
                  "bg-[color:var(--theme-shell-active-surface)] text-[color:var(--theme-shell-active-foreground)]"
                ),
              )}
            >
              <item.icon aria-hidden="true" className={cn("size-5", isActive && "stroke-[2.4]")} />
            </div>
            <span className={cn(isActive && "font-medium")}>{label}</span>
          </motion.button>
        );
      })}
    </nav>
  );
}

function getActiveTab(pathname: string): TabId {
  if (pathname.startsWith("/friends")) {
    return "friends";
  }
  if (pathname.startsWith("/social") || pathname.startsWith("/diary") || pathname.startsWith("/moments")) {
    return "discovery";
  }
  if (pathname.startsWith("/settings")) {
    return "settings";
  }
  return "messages";
}
