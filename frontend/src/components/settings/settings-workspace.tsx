"use client";

import { useCallback, useEffect, useMemo, useState, useTransition } from "react";
import dynamic from "next/dynamic";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { AnimatePresence, motion } from "framer-motion";
import {
  BarChart3,
  Bot,
  DatabaseBackup,
  Palette,
  Settings2,
  UserRound,
} from "lucide-react";
import { AppLayout } from "@/components/app-layout";
import { MOTION_DURATION, MOTION_EASE } from "@/components/motion";
import {
  SETTINGS_PANEL_QUERY_PARAM,
  normalizeSettingsPanel,
  type SettingsPanelKey,
} from "@/components/settings/settings-panels";
import {
  SettingsMobileNavigation,
  SettingsSubnav,
  type SettingsNavGroup,
} from "@/components/settings/settings-subnav";
import { SettingsWorkspaceLoadingState } from "@/components/settings/settings-workspace-primitives";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { clearTokens } from "@/lib/auth";
import { cn } from "@/lib/utils";

const UserProfilesPanel = dynamic(
  () => import("./user-profiles-panel").then((mod) => mod.UserProfilesPanel),
  { loading: () => <SettingsWorkspaceLoadingState /> },
);
const PreferencesPanel = dynamic(
  () => import("./preferences-panel").then((mod) => mod.PreferencesPanel),
  { loading: () => <SettingsWorkspaceLoadingState /> },
);
const AppearancePanel = dynamic(
  () => import("./appearance-panel").then((mod) => mod.AppearancePanel),
  { loading: () => <SettingsWorkspaceLoadingState /> },
);
const ModelsWorkspacePanel = dynamic(
  () => import("./models-workspace-panel").then((mod) => mod.ModelsWorkspacePanel),
  { loading: () => <SettingsWorkspaceLoadingState /> },
);
const TokenUsagePanel = dynamic(
  () => import("./token-usage-panel").then((mod) => mod.TokenUsagePanel),
  { loading: () => <SettingsWorkspaceLoadingState /> },
);
const BackupManagementPanel = dynamic(
  () => import("./backup-management-panel").then((mod) => mod.BackupManagementPanel),
  { loading: () => <SettingsWorkspaceLoadingState /> },
);

interface SettingsWorkspaceProps {
  readonly appVersion: string;
}

export function SettingsWorkspace({ appVersion }: SettingsWorkspaceProps) {
  const t = useTranslations("settings");
  const authed = useAuthGuard();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [, startTransition] = useTransition();
  const queryPanel = normalizeSettingsPanel(searchParams.get(SETTINGS_PANEL_QUERY_PARAM));
  const [activePanel, setActivePanel] = useState<SettingsPanelKey>(queryPanel);

  useEffect(() => {
    setActivePanel(queryPanel);
  }, [queryPanel]);

  const navGroups = useMemo<readonly SettingsNavGroup[]>(
    () => [
      {
        label: t("groupIdentity"),
        items: [
          { panel: "profile", label: t("userProfiles"), icon: UserRound },
          { panel: "preferences", label: t("preferencesPanel"), icon: Settings2 },
          { panel: "appearance", label: t("appearancePanel"), icon: Palette },
        ],
      },
      {
        label: t("groupAIWork"),
        items: [
          { panel: "models", label: t("modelAssignment"), icon: Bot },
          { panel: "tokens", label: t("tokenUsage"), icon: BarChart3 },
        ],
      },
      {
        label: t("groupTrust"),
        items: [
          { panel: "backup", label: t("dataBackups"), icon: DatabaseBackup },
        ],
      },
    ],
    [t],
  );

  const activeLabel = navGroups
    .flatMap((group) => group.items)
    .find((item) => item.panel === activePanel)?.label ?? t("userProfiles");

  const updatePanelRoute = useCallback(
    (panel: SettingsPanelKey) => {
      startTransition(() => {
        const params = new URLSearchParams(searchParams.toString());
        if (panel === "profile") {
          params.delete(SETTINGS_PANEL_QUERY_PARAM);
        } else {
          params.set(SETTINGS_PANEL_QUERY_PARAM, panel);
        }
        const query = params.toString();
        router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
      });
    },
    [pathname, router, searchParams],
  );

  const handleSelectPanel = useCallback(
    (panel: SettingsPanelKey) => {
      if (panel === activePanel) return;
      setActivePanel(panel);
      updatePanelRoute(panel);
    },
    [activePanel, updatePanelRoute],
  );

  const handleLogout = useCallback(() => {
    clearTokens();
    router.replace("/auth/login");
  }, [router]);

  if (!authed) return null;

  const navigationProps = {
    activePanel,
    groups: navGroups,
    navigationLabel: t("title"),
    logoutLabel: t("logout"),
    versionLabel: t("version"),
    appVersion,
    onSelectPanel: handleSelectPanel,
    onLogout: handleLogout,
  } as const;

  return (
    <AppLayout
      leftPanel={<SettingsSubnav {...navigationProps} />}
      leftPanelVariant="settings"
      mobileShowChat
      mobileHideTitleBar
    >
      <div
        className="settings-page flex h-full min-h-0 flex-col [--radius:0.5rem] [&_.ui-paper-button]:!shadow-none [&_.ui-paper-button-outline]:!shadow-none [&_.ui-paper-input]:!shadow-none [&_[data-slot=card]]:!rounded-lg [&_[data-slot=card]]:!shadow-none"
        data-module="settings"
      >
        <header className="settings-mobile-header flex min-h-16 shrink-0 items-center gap-2 border-b px-2.5 lg:hidden">
          <SettingsMobileNavigation
            {...navigationProps}
            description={t("navigationDescription")}
          />
          <div className="min-w-0">
            <p className="text-xs text-muted-foreground">{t("title")}</p>
            <h1 className="truncate text-sm font-semibold text-foreground">{activeLabel}</h1>
          </div>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto">
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={activePanel}
              initial={{ opacity: 0, x: 8 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -6 }}
              transition={{ duration: MOTION_DURATION.normal, ease: MOTION_EASE.out }}
              className={cn(
                "settings-panel-frame mx-auto min-h-full w-full px-4 pb-10 md:px-6 lg:px-8",
                activePanel === "preferences" && "max-w-[900px]",
                (activePanel === "profile" || activePanel === "appearance") && "max-w-[1040px]",
                (activePanel === "models" || activePanel === "tokens" || activePanel === "backup") && "max-w-[1120px]",
              )}
            >
              <PanelRenderer activePanel={activePanel} />
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </AppLayout>
  );
}

function PanelRenderer({ activePanel }: { readonly activePanel: SettingsPanelKey }) {
  switch (activePanel) {
    case "profile":
      return <UserProfilesPanel />;
    case "preferences":
      return <PreferencesPanel />;
    case "appearance":
      return <AppearancePanel />;
    case "models":
      return <ModelsWorkspacePanel />;
    case "tokens":
      return <TokenUsagePanel />;
    case "backup":
      return <BackupManagementPanel />;
  }
}
