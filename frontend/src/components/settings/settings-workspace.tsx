"use client";

import type { ComponentType } from "react";
import { useCallback, useEffect, useMemo, useState, useTransition } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { BarChart3, Bot, ChevronLeft, ChevronRight, DatabaseBackup, LogOut, Settings2, Palette, Shield, UserRound } from "lucide-react";
import { AppLayout } from "@/components/app-layout";
import { SETTINGS_PANEL_QUERY_PARAM, normalizeSettingsPanel, type SettingsPanelKey } from "@/components/settings/settings-panels";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ScrollArea } from "@/components/ui/scroll-area";
import { clearTokens, getUserRole } from "@/lib/auth";
import { cn } from "@/lib/utils";
import { useAuthGuard } from "@/hooks/use-auth-guard";
const UserProfilesPanel = dynamic(() => import("./user-profiles-panel").then((mod) => mod.UserProfilesPanel), { loading: () => <PanelLoadingState /> });
const PreferencesPanel = dynamic(() => import("./preferences-panel").then((mod) => mod.PreferencesPanel), { loading: () => <PanelLoadingState /> });
const AppearancePanel = dynamic(() => import("./appearance-panel").then((mod) => mod.AppearancePanel), { loading: () => <PanelLoadingState /> });
const ModelsWorkspacePanel = dynamic(() => import("./models-workspace-panel").then((mod) => mod.ModelsWorkspacePanel), { loading: () => <PanelLoadingState /> });
const TokenUsagePanel = dynamic(() => import("./token-usage-panel").then((mod) => mod.TokenUsagePanel), { loading: () => <PanelLoadingState /> });
const BackupManagementPanel = dynamic(() => import("./backup-management-panel").then((mod) => mod.BackupManagementPanel), { loading: () => <PanelLoadingState /> });
type NavItem = {
  label: string;
  panel: SettingsPanelKey;
  icon: ComponentType<{ className?: string }>;
};

interface SettingsWorkspaceProps {
  appVersion: string;
}
export function SettingsWorkspace({ appVersion }: SettingsWorkspaceProps) {
  const t = useTranslations("settings");
  const ta = useTranslations("admin");
  const authed = useAuthGuard();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [, startTransition] = useTransition();
  const queryPanel = normalizeSettingsPanel(searchParams.get(SETTINGS_PANEL_QUERY_PARAM));
  const [activePanel, setActivePanel] = useState<SettingsPanelKey>(queryPanel);
  const [showMobileList, setShowMobileList] = useState(true);
  const role = getUserRole();
  useEffect(() => {
    setActivePanel(queryPanel);
  }, [queryPanel]);

  const navGroups = useMemo<Array<{ label: string; items: NavItem[] }>>(
    () => [
      {
        label: t("groupAccount"),
        items: [
          { label: t("userProfiles"), panel: "profile", icon: UserRound },
          { label: t("preferencesPanel"), panel: "preferences", icon: Settings2 },
          { label: t("appearancePanel"), panel: "appearance", icon: Palette },
        ],
      },
      {
        label: t("groupAI"),
        items: [
          { label: t("modelAssignment"), panel: "models", icon: Bot },
          { label: t("tokenUsage"), panel: "tokens", icon: BarChart3 },
        ],
      },
      {
        label: t("groupSystem"),
        items: [{ label: t("dataBackups"), panel: "backup", icon: DatabaseBackup }],
      },
    ],
    [t],
  );

  const handleSelectPanel = useCallback(
    (panel: SettingsPanelKey) => {
      if (panel === activePanel) return;
      setActivePanel(panel);
      setShowMobileList(false);
      startTransition(() => {
        const params = new URLSearchParams(searchParams.toString());
        params.set(SETTINGS_PANEL_QUERY_PARAM, panel);
        router.replace(`${pathname}?${params.toString()}`, { scroll: false });
      });
    },
    [activePanel, pathname, router, searchParams],
  );

  const handleLogout = useCallback(() => {
    clearTokens();
    router.replace("/auth/login");
  }, [router]);
  if (!authed) return null;

  return (
    <AppLayout>
      <div className="flex h-full min-h-0 flex-col" data-module="settings">
        <header className="border-b bg-background/95 px-4 py-3 backdrop-blur shrink-0">
          <div className="mx-auto flex w-full max-w-[1600px] items-center">
            <h1 className="text-lg font-medium tracking-tight">{t("title")}</h1>
          </div>
        </header>

        <div className="flex-1 overflow-hidden">
          <div className="mx-auto grid h-full max-w-[1600px] min-h-0 lg:grid-cols-[272px_minmax(0,1fr)]">
            <aside className="hidden border-r bg-gradient-to-b from-muted/35 via-background to-background lg:flex lg:min-h-0 lg:flex-col">
              <ScrollArea className="min-h-0 flex-1">
                <div className="space-y-8 p-5">
                  {navGroups.map((group) => (
                    <section key={group.label} className="space-y-3">
                      <p className="px-2 text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">
                        {group.label}
                      </p>
                      <div className="space-y-1.5">
                        {group.items.map((item) => (
                          <SidebarPanelButton
                            key={item.panel}
                            active={item.panel === activePanel}
                            icon={item.icon}
                            label={item.label}
                            onClick={() => handleSelectPanel(item.panel)}
                          />
                        ))}
                      </div>
                    </section>
                  ))}

                  {role === "admin" ? (
                    <section className="space-y-3">
                      <p className="px-2 text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">
                        {t("groupSystem")}
                      </p>
                      <Link
                        href="/admin"
                        className="flex items-center gap-3 rounded-2xl border border-border/60 bg-background/80 px-3 py-3 text-sm font-medium text-foreground transition hover:bg-accent"
                      >
                        <span className="flex size-9 items-center justify-center rounded-xl bg-primary/10 text-primary">
                          <Shield className="size-4" />
                        </span>
                        <span className="flex-1">{ta("title")}</span>
                        <ChevronRight className="size-4 text-muted-foreground" />
                      </Link>
                    </section>
                  ) : null}
                </div>
              </ScrollArea>

              <div className="space-y-3 border-t p-5">
                <Button
                  variant="outline"
                  className="w-full justify-start text-destructive hover:bg-destructive/10 hover:text-destructive"
                  onClick={handleLogout}
                >
                  <LogOut className="mr-2 size-4" />
                  {t("logout")}
                </Button>
                <p className="px-1 text-xs text-muted-foreground">
                  {t("version")} v{appVersion}
                </p>
              </div>
            </aside>

            <section className="flex min-h-0 flex-col">
              <div className="lg:hidden">
                {showMobileList ? (
                  <ScrollArea className="h-full">
                    <div className="space-y-6 p-4">
                      {navGroups.map((group) => (
                        <section key={group.label} className="space-y-2">
                          <p className="px-3 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                            {group.label}
                          </p>
                          <div className="space-y-1">
                            {group.items.map((item) => (
                              <button
                                key={item.panel}
                                type="button"
                                onClick={() => handleSelectPanel(item.panel)}
                                className="flex w-full items-center gap-3 rounded-xl border border-border/60 bg-background px-4 py-3 text-left transition hover:bg-accent"
                              >
                                <span className="flex size-9 items-center justify-center rounded-lg bg-muted text-muted-foreground">
                                  <item.icon className="size-4" />
                                </span>
                                <span className="flex-1 text-sm font-medium">{item.label}</span>
                                <ChevronRight className="size-4 text-muted-foreground" />
                              </button>
                            ))}
                          </div>
                        </section>
                      ))}

                      {role === "admin" ? (
                        <section className="space-y-2">
                          <p className="px-3 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                            {t("groupSystem")}
                          </p>
                          <Link
                            href="/admin"
                            className="flex w-full items-center gap-3 rounded-xl border border-border/60 bg-background px-4 py-3 text-left transition hover:bg-accent"
                          >
                            <span className="flex size-9 items-center justify-center rounded-lg bg-muted text-muted-foreground">
                              <Shield className="size-4" />
                            </span>
                            <span className="flex-1 text-sm font-medium">{ta("title")}</span>
                            <ChevronRight className="size-4 text-muted-foreground" />
                          </Link>
                        </section>
                      ) : null}

                      <div className="pt-2">
                        <Button
                          variant="outline"
                          className="w-full justify-start text-destructive hover:bg-destructive/10 hover:text-destructive"
                          onClick={handleLogout}
                        >
                          <LogOut className="mr-2 size-4" />
                          {t("logout")}
                        </Button>
                        <p className="mt-3 px-1 text-xs text-muted-foreground">
                          {t("version")} v{appVersion}
                        </p>
                      </div>
                    </div>
                  </ScrollArea>
                ) : (
                  <>
                    <div className="border-b px-4 py-3">
                      <button
                        type="button"
                        onClick={() => setShowMobileList(true)}
                        className="flex items-center gap-2 text-sm font-medium text-muted-foreground hover:text-foreground"
                      >
                        <ChevronLeft className="size-4" />
                        {t("title")}
                      </button>
                    </div>
                    <div key={activePanel} className="flex-1 overflow-y-auto">
                      <div className="mx-auto w-full max-w-6xl p-4 md:p-6">
                        <PanelRenderer activePanel={activePanel} />
                      </div>
                    </div>
                  </>
                )}
              </div>

              <div className="hidden lg:block lg:flex-1 lg:overflow-y-auto">
                <div key={activePanel} className="mx-auto w-full max-w-6xl p-4 md:p-6 lg:p-8">
                  <PanelRenderer activePanel={activePanel} />
                </div>
              </div>
            </section>
          </div>
        </div>
      </div>
    </AppLayout>
  );
}

function SidebarPanelButton({
  active,
  icon: Icon,
  label,
  onClick,
}: {
  active: boolean;
  icon: ComponentType<{ className?: string }>;
  label: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        "flex w-full items-center gap-3 rounded-2xl border px-3 py-3 text-left transition",
        active
          ? "border-primary/40 bg-primary/10 text-foreground shadow-sm"
          : "border-transparent text-muted-foreground hover:bg-accent/80 hover:text-foreground",
      )}
    >
      <span
        className={cn(
          "flex size-9 items-center justify-center rounded-xl",
          active ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground",
        )}
      >
        <Icon className="size-4" />
      </span>
      <span className="flex-1 text-sm font-medium">{label}</span>
    </button>
  );
}

function PanelRenderer({ activePanel }: { activePanel: SettingsPanelKey }) {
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
    default:
      return <UserProfilesPanel />;
  }
}

function PanelLoadingState() {
  return (
    <div className="space-y-6">
      <div className="rounded-[28px] border border-border/60 p-5">
        <Skeleton className="mb-3 h-8 w-56" />
        <Skeleton className="h-4 w-[28rem] max-w-full" />
      </div>
      <div className="grid gap-4">
        <Skeleton className="h-40 rounded-[28px]" />
        <Skeleton className="h-56 rounded-[28px]" />
      </div>
    </div>
  );
}
