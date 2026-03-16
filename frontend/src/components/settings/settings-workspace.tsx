"use client";

import type { ComponentType } from "react";
import { useCallback, useEffect, useMemo, useState, useTransition } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import {
  ArrowRight,
  BarChart3,
  Bot,
  ChevronLeft,
  DatabaseBackup,
  LogOut,
  Palette,
  Settings2,
  Shield,
  Sparkles,
  UserRound,
} from "lucide-react";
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
  description: string;
  panel: SettingsPanelKey;
  icon: ComponentType<{ className?: string }>;
  featured?: boolean;
};

type NavGroup = {
  label: string;
  items: NavItem[];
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
  const role = getUserRole();

  useEffect(() => {
    setActivePanel(queryPanel);
  }, [queryPanel]);

  const navGroups = useMemo<NavGroup[]>(
    () => [
      {
        label: t("groupIdentity"),
        items: [
          { label: t("userProfiles"), description: t("userProfilesDesc"), panel: "profile", icon: UserRound, featured: true },
          { label: t("preferencesPanel"), description: t("preferencesPanelDesc"), panel: "preferences", icon: Settings2 },
          { label: t("appearancePanel"), description: t("appearancePanelDesc"), panel: "appearance", icon: Palette },
        ],
      },
      {
        label: t("groupAIWork"),
        items: [
          { label: t("modelAssignment"), description: t("modelAssignmentDesc"), panel: "models", icon: Bot, featured: true },
          { label: t("tokenUsage"), description: t("tokenUsageDesc"), panel: "tokens", icon: BarChart3 },
        ],
      },
      {
        label: t("groupTrust"),
        items: [
          { label: t("dataBackups"), description: t("dataBackupsDesc"), panel: "backup", icon: DatabaseBackup },
        ],
      },
    ],
    [t],
  );

  const navItems = useMemo(() => navGroups.flatMap((group) => group.items), [navGroups]);
  const activeNavItem = navItems.find((item) => item.panel === activePanel) ?? navItems[0];
  const featuredItems = navItems.filter((item) => item.featured);
  const showPanelSwitcher = activePanel !== "overview";

  const updatePanelRoute = useCallback(
    (panel: SettingsPanelKey) => {
      startTransition(() => {
        const params = new URLSearchParams(searchParams.toString());
        if (panel === "overview") {
          params.delete(SETTINGS_PANEL_QUERY_PARAM);
          const query = params.toString();
          router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
          return;
        }
        params.set(SETTINGS_PANEL_QUERY_PARAM, panel);
        router.replace(`${pathname}?${params.toString()}`, { scroll: false });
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

  return (
    <AppLayout hideBottomNav={showPanelSwitcher}>
      <div className="flex h-full min-h-0 flex-col" data-module="settings">
        <header className="border-b bg-background/95 px-4 py-4 backdrop-blur shrink-0">
          <div className="mx-auto flex w-full max-w-[1600px] items-center justify-between gap-4">
            <div className="space-y-1">
              <p className="text-xs font-medium uppercase tracking-[0.24em] text-muted-foreground">
                {t("eyebrow")}
              </p>
              <h1 className="text-lg font-semibold tracking-tight">{t("title")}</h1>
              <p className="hidden text-sm text-muted-foreground md:block">{t("subtitle")}</p>
            </div>
            <div className="hidden items-center gap-2 md:flex">
              <Button variant="outline" asChild>
                <Link href={role === "admin" ? "/admin" : "/settings?panel=profile"}>
                  {role === "admin" ? ta("title") : t("manageProfiles")}
                </Link>
              </Button>
            </div>
          </div>
        </header>

        <div className="flex-1 overflow-hidden">
          <div className="mx-auto grid h-full max-w-[1600px] min-h-0 lg:grid-cols-[300px_minmax(0,1fr)]">
            <aside className="hidden border-r bg-gradient-to-b from-background via-background to-muted/20 lg:flex lg:min-h-0 lg:flex-col">
              <ScrollArea className="min-h-0 flex-1">
                <div className="space-y-8 p-5">
                  <button
                    type="button"
                    onClick={() => handleSelectPanel("overview")}
                    className={cn(
                      "w-full rounded-[28px] border px-4 py-4 text-left transition",
                      activePanel === "overview"
                        ? "border-primary/35 bg-primary/10 shadow-sm"
                        : "border-border/60 bg-background hover:border-primary/20 hover:bg-accent/40",
                    )}
                  >
                    <div className="flex items-start gap-3">
                      <span className="mt-0.5 flex size-10 items-center justify-center rounded-2xl bg-primary/12 text-primary">
                        <Sparkles className="size-4" />
                      </span>
                      <div className="space-y-1.5">
                        <p className="text-sm font-semibold text-foreground">{t("overviewTitle")}</p>
                        <p className="text-sm leading-6 text-muted-foreground">{t("overviewDesc")}</p>
                      </div>
                    </div>
                  </button>

                  {navGroups.map((group) => (
                    <section key={group.label} className="space-y-3">
                      <p className="px-2 text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">
                        {group.label}
                      </p>
                      <div className="space-y-2">
                        {group.items.map((item) => (
                          <SidebarPanelButton
                            key={item.panel}
                            active={item.panel === activePanel}
                            icon={item.icon}
                            label={item.label}
                            description={item.description}
                            onClick={() => handleSelectPanel(item.panel)}
                          />
                        ))}
                      </div>
                    </section>
                  ))}

                  {role === "admin" ? (
                    <section className="space-y-3">
                      <p className="px-2 text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">
                        {t("groupTrust")}
                      </p>
                      <Link
                        href="/admin"
                        className="flex items-center gap-3 rounded-2xl border border-border/60 bg-background/80 px-3 py-3 text-sm font-medium text-foreground transition hover:bg-accent"
                      >
                        <span className="flex size-9 items-center justify-center rounded-xl bg-primary/10 text-primary">
                          <Shield className="size-4" />
                        </span>
                        <span className="flex-1">{ta("title")}</span>
                        <ArrowRight className="size-4 text-muted-foreground" />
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

            <section className="flex min-h-0 flex-col bg-background/70">
              <div className="lg:hidden flex min-h-0 flex-1 flex-col">
                <div className="border-b bg-background/95 px-4 py-3 backdrop-blur">
                  {showPanelSwitcher ? (
                    <>
                      <button
                        type="button"
                        onClick={() => handleSelectPanel("overview")}
                        className="mb-3 flex items-center gap-2 text-sm font-medium text-muted-foreground hover:text-foreground"
                      >
                        <ChevronLeft className="size-4" />
                        {t("overviewTitle")}
                      </button>
                      <div className="space-y-2">
                        <p className="text-sm font-semibold text-foreground">{activeNavItem.label}</p>
                        <p className="text-sm leading-6 text-muted-foreground">{activeNavItem.description}</p>
                      </div>
                      <ScrollArea className="mt-4 w-full whitespace-nowrap">
                        <div className="flex gap-2 pb-1">
                          {featuredItems.map((item) => (
                            <PanelChip
                              key={item.panel}
                              active={item.panel === activePanel}
                              icon={item.icon}
                              label={item.label}
                              onClick={() => handleSelectPanel(item.panel)}
                            />
                          ))}
                          <PanelChip
                            active={activePanel === "backup"}
                            icon={DatabaseBackup}
                            label={t("dataBackups")}
                            onClick={() => handleSelectPanel("backup")}
                          />
                        </div>
                      </ScrollArea>
                    </>
                  ) : (
                    <div className="space-y-2">
                      <p className="text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">{t("eyebrow")}</p>
                      <h2 className="text-base font-semibold text-foreground">{t("mobileTitle")}</h2>
                      <p className="text-sm leading-6 text-muted-foreground">{t("mobileDesc")}</p>
                    </div>
                  )}
                </div>

                <div className="min-h-0 flex-1 overflow-y-auto">
                  <div className="mx-auto w-full max-w-6xl p-4 md:p-6">
                    {showPanelSwitcher ? (
                      <PanelRenderer activePanel={activePanel} navItems={navItems} onSelectPanel={handleSelectPanel} />
                    ) : (
                      <SettingsOverview
                        navGroups={navGroups}
                        onSelectPanel={handleSelectPanel}
                        appVersion={appVersion}
                        onLogout={handleLogout}
                        showAdminLink={role === "admin"}
                        adminLabel={ta("title")}
                      />
                    )}
                  </div>
                </div>
              </div>

              <div className="hidden lg:block lg:flex-1 lg:overflow-y-auto">
                <div key={activePanel} className="mx-auto w-full max-w-6xl p-4 md:p-6 lg:p-8">
                  <PanelRenderer activePanel={activePanel} navItems={navItems} onSelectPanel={handleSelectPanel} />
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
  description,
  onClick,
}: {
  active: boolean;
  icon: ComponentType<{ className?: string }>;
  label: string;
  description: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        "flex w-full items-start gap-3 rounded-2xl border px-3 py-3 text-left transition",
        active
          ? "border-primary/40 bg-primary/10 text-foreground shadow-sm"
          : "border-transparent text-muted-foreground hover:bg-accent/80 hover:text-foreground",
      )}
    >
      <span
        className={cn(
          "mt-0.5 flex size-9 items-center justify-center rounded-xl",
          active ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground",
        )}
      >
        <Icon className="size-4" />
      </span>
      <span className="flex-1 space-y-1">
        <span className="block text-sm font-medium text-foreground">{label}</span>
        <span className="block text-xs leading-5 text-muted-foreground">{description}</span>
      </span>
    </button>
  );
}

function SettingsOverview({
  navGroups,
  onSelectPanel,
  appVersion,
  onLogout,
  showAdminLink,
  adminLabel,
}: {
  navGroups: NavGroup[];
  onSelectPanel: (panel: SettingsPanelKey) => void;
  appVersion: string;
  onLogout: () => void;
  showAdminLink: boolean;
  adminLabel: string;
}) {
  return (
    <div className="space-y-6">
      <section className="rounded-[32px] border border-border/60 bg-gradient-to-br from-background via-background to-muted/30 p-5 shadow-sm md:p-6">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl space-y-3">
            <p className="text-xs font-medium uppercase tracking-[0.26em] text-muted-foreground">{t("eyebrow")}</p>
            <div className="space-y-2">
              <h2 className="text-2xl font-semibold tracking-tight text-foreground md:text-3xl">{t("overviewHeroTitle")}</h2>
              <p className="text-sm leading-7 text-muted-foreground md:text-base">{t("overviewHeroDesc")}</p>
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {navGroups.flatMap((group) => group.items.filter((item) => item.featured)).map((item) => (
              <OverviewActionCard key={item.panel} item={item} onSelectPanel={onSelectPanel} />
            ))}
          </div>
        </div>
      </section>

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1.7fr)_minmax(300px,0.9fr)]">
        <div className="space-y-4">
          {navGroups.map((group) => (
            <section key={group.label} className="rounded-[28px] border border-border/60 bg-background/90 p-4 shadow-sm md:p-5">
              <div className="mb-4 space-y-1">
                <p className="text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">{group.label}</p>
              </div>
              <div className="grid gap-3 md:grid-cols-2">
                {group.items.map((item) => (
                  <OverviewPanelCard key={item.panel} item={item} onSelectPanel={onSelectPanel} />
                ))}
              </div>
            </section>
          ))}
        </div>

        <aside className="space-y-4">
          <section className="rounded-[28px] border border-border/60 bg-background/90 p-5 shadow-sm">
            <p className="text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">{t("overviewRhythmTitle")}</p>
            <div className="mt-3 space-y-3 text-sm leading-6 text-muted-foreground">
              <p>{t("overviewRhythmBody")}</p>
              <p>{t("overviewRhythmFootnote")}</p>
            </div>
          </section>
          <section className="rounded-[28px] border border-border/60 bg-background/90 p-5 shadow-sm">
            <p className="text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">{t("overviewSafetyTitle")}</p>
            <div className="mt-3 space-y-3 text-sm leading-6 text-muted-foreground">
              <p>{t("overviewSafetyBody")}</p>
              <p>{t("version")} v{appVersion}</p>
            </div>
            <div className="mt-4 flex flex-col gap-2">
              {showAdminLink ? (
                <Button variant="outline" asChild>
                  <Link href="/admin">{adminLabel}</Link>
                </Button>
              ) : null}
              <Button
                variant="outline"
                className="justify-start text-destructive hover:bg-destructive/10 hover:text-destructive"
                onClick={onLogout}
              >
                <LogOut className="mr-2 size-4" />
                {t("logout")}
              </Button>
            </div>
          </section>
        </aside>
      </div>
    </div>
  );
}

function OverviewActionCard({ item, onSelectPanel }: { item: NavItem; onSelectPanel: (panel: SettingsPanelKey) => void }) {
  const Icon = item.icon;
  return (
    <button
      type="button"
      onClick={() => onSelectPanel(item.panel)}
      className="rounded-[24px] border border-border/60 bg-background/85 p-4 text-left shadow-sm transition hover:border-primary/25 hover:bg-accent/40"
    >
      <span className="mb-3 flex size-10 items-center justify-center rounded-2xl bg-primary/10 text-primary">
        <Icon className="size-4" />
      </span>
      <p className="text-sm font-semibold text-foreground">{item.label}</p>
      <p className="mt-1 text-sm leading-6 text-muted-foreground">{item.description}</p>
    </button>
  );
}

function OverviewPanelCard({ item, onSelectPanel }: { item: NavItem; onSelectPanel: (panel: SettingsPanelKey) => void }) {
  const Icon = item.icon;
  return (
    <button
      type="button"
      onClick={() => onSelectPanel(item.panel)}
      className="group rounded-[24px] border border-border/60 bg-muted/20 p-4 text-left transition hover:border-primary/25 hover:bg-accent/40"
    >
      <div className="flex items-start gap-3">
        <span className="flex size-10 items-center justify-center rounded-2xl bg-background text-primary shadow-sm">
          <Icon className="size-4" />
        </span>
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex items-center justify-between gap-3">
            <p className="text-sm font-semibold text-foreground">{item.label}</p>
            <ArrowRight className="size-4 text-muted-foreground transition group-hover:text-foreground" />
          </div>
          <p className="text-sm leading-6 text-muted-foreground">{item.description}</p>
        </div>
      </div>
    </button>
  );
}

function PanelChip({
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
        "inline-flex items-center gap-2 rounded-full border px-3 py-2 text-sm transition",
        active
          ? "border-primary/30 bg-primary/10 text-foreground"
          : "border-border/60 bg-background text-muted-foreground hover:text-foreground",
      )}
    >
      <Icon className="size-4" />
      <span>{label}</span>
    </button>
  );
}

function PanelRenderer({
  activePanel,
  navItems,
  onSelectPanel,
}: {
  activePanel: SettingsPanelKey;
  navItems: NavItem[];
  onSelectPanel: (panel: SettingsPanelKey) => void;
}) {
  if (activePanel === "overview") {
    return (
      <SettingsOverview
        navGroups={[
          { label: "", items: navItems.filter((item) => ["profile", "preferences", "appearance"].includes(item.panel)) },
          { label: "", items: navItems.filter((item) => ["models", "tokens"].includes(item.panel)) },
          { label: "", items: navItems.filter((item) => item.panel === "backup") },
        ]}
        onSelectPanel={onSelectPanel}
        appVersion=""
        onLogout={() => undefined}
        showAdminLink={false}
        adminLabel=""
      />
    );
  }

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
