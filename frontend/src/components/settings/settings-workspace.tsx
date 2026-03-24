"use client";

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
import {
  SETTINGS_PANEL_QUERY_PARAM,
  normalizeSettingsPanel,
  type SettingsPanelKey,
} from "@/components/settings/settings-panels";
import {
  SettingsOverviewActionCard,
  SettingsOverviewPanelCard,
  SettingsPanelChip,
  SettingsSidebarNavButton,
  type SettingsWorkspaceNavGroup,
  SettingsWorkspaceLoadingState,
} from "@/components/settings/settings-workspace-primitives";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { clearTokens, getUserRole } from "@/lib/auth";
import { cn } from "@/lib/utils";
import { useAuthGuard } from "@/hooks/use-auth-guard";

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
  const queryPanel = normalizeSettingsPanel(
    searchParams.get(SETTINGS_PANEL_QUERY_PARAM),
  );
  const [activePanel, setActivePanel] = useState<SettingsPanelKey>(queryPanel);
  const role = getUserRole();

  useEffect(() => {
    setActivePanel(queryPanel);
  }, [queryPanel]);

  const navGroups = useMemo<SettingsWorkspaceNavGroup[]>(
    () => [
      {
        label: t("groupIdentity"),
        description: t("groupIdentityDesc"),
        items: [
          {
            label: t("userProfiles"),
            description: t("userProfilesNavDesc"),
            panel: "profile",
            icon: UserRound,
            featured: true,
            featuredLabel: t("overviewFeaturedIdentity"),
          },
          {
            label: t("preferencesPanel"),
            description: t("preferencesPanelNavDesc"),
            panel: "preferences",
            icon: Settings2,
          },
          {
            label: t("appearancePanel"),
            description: t("appearancePanelNavDesc"),
            panel: "appearance",
            icon: Palette,
            featured: true,
            featuredLabel: t("overviewFeaturedAppearance"),
          },
        ],
      },
      {
        label: t("groupAIWork"),
        description: t("groupAIWorkDesc"),
        items: [
          {
            label: t("modelAssignment"),
            description: t("modelAssignmentNavDesc"),
            panel: "models",
            icon: Bot,
            featured: true,
            featuredLabel: t("overviewFeaturedAI"),
          },
          {
            label: t("tokenUsage"),
            description: t("tokenUsageNavDesc"),
            panel: "tokens",
            icon: BarChart3,
          },
        ],
      },
      {
        label: t("groupTrust"),
        description: t("groupTrustDesc"),
        items: [
          {
            label: t("dataBackups"),
            description: t("dataBackupsNavDesc"),
            panel: "backup",
            icon: DatabaseBackup,
          },
        ],
      },
    ],
    [t],
  );

  const navItems = useMemo(
    () => navGroups.flatMap((group) => group.items),
    [navGroups],
  );
  const activeNavItem =
    navItems.find((item) => item.panel === activePanel) ?? navItems[0];
  const featuredItems = navItems.filter((item) => item.featured);
  const showPanelSwitcher = activePanel !== "overview";

  const updatePanelRoute = useCallback(
    (panel: SettingsPanelKey) => {
      startTransition(() => {
        const params = new URLSearchParams(searchParams.toString());
        if (panel === "overview") {
          params.delete(SETTINGS_PANEL_QUERY_PARAM);
          const query = params.toString();
          router.replace(query ? `${pathname}?${query}` : pathname, {
            scroll: false,
          });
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
        <header className="shrink-0 border-b border-[color:var(--theme-app-shell-mobile-header-border)] bg-[color:var(--theme-app-shell-mobile-header-surface)] px-4 py-4 backdrop-blur-xl">
          <div className="mx-auto flex w-full max-w-[1600px] items-start justify-between gap-4">
            <div className="max-w-2xl space-y-2">
              <p className="text-xs font-medium uppercase tracking-[0.24em] text-[color:var(--theme-shell-accent)]">
                {t("eyebrow")}
              </p>
              <div className="space-y-1">
                <h1 className="text-xl font-semibold tracking-tight text-foreground md:text-[1.7rem]">
                  {t("title")}
                </h1>
                <p className="text-sm leading-6 text-muted-foreground md:text-[15px]">
                  {t("subtitle")}
                </p>
              </div>
            </div>
            <div className="hidden items-center gap-2 md:flex">
              <Button variant="outline" asChild>
                <Link
                  href={role === "admin" ? "/admin" : "/settings?panel=profile"}
                >
                  {role === "admin" ? ta("title") : t("manageProfiles")}
                </Link>
              </Button>
            </div>
          </div>
        </header>

        <div className="flex-1 overflow-hidden">
          <div className="mx-auto grid h-full max-w-[1600px] min-h-0 lg:grid-cols-[320px_minmax(0,1fr)]">
            <aside className="hidden bg-background lg:flex lg:min-h-0 lg:flex-col">
              <ScrollArea className="min-h-0 flex-1">
                <div className="space-y-6 p-5">
                  <button
                    type="button"
                    onClick={() => handleSelectPanel("overview")}
                    className={cn(
                      "w-full rounded-[26px] border px-4 py-4 text-left transition",
                      activePanel === "overview"
                        ? "border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)]"
                        : "border-border/60 bg-background/92 hover:border-[color:var(--theme-shell-accent-border)] hover:bg-[color:var(--theme-shell-hover-surface)]",
                    )}
                  >
                    <div className="flex items-start gap-3">
                      <span className="mt-0.5 flex size-10 items-center justify-center rounded-2xl border border-[color:var(--theme-shell-accent-border)] bg-background/85 text-[color:var(--theme-shell-accent)]">
                        <Sparkles className="size-4" />
                      </span>
                      <div className="space-y-1.5">
                        <p className="text-sm font-semibold text-foreground">
                          {t("overviewTitle")}
                        </p>
                        <p className="text-sm leading-6 text-muted-foreground">
                          {t("overviewDesc")}
                        </p>
                      </div>
                    </div>
                  </button>

                  {navGroups.map((group) => (
                    <section key={group.label} className="space-y-3">
                      <div className="space-y-1 px-2">
                        <p className="text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">
                          {group.label}
                        </p>
                        {group.description ? (
                          <p className="text-xs leading-5 text-muted-foreground">
                            {group.description}
                          </p>
                        ) : null}
                      </div>
                      <div className="space-y-2">
                        {group.items.map((item) => (
                          <SettingsSidebarNavButton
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
                      <div className="space-y-1 px-2">
                        <p className="text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">
                          {t("groupTrust")}
                        </p>
                        <p className="text-xs leading-5 text-muted-foreground">
                          {t("overviewAdminDesc")}
                        </p>
                      </div>
                      <Link
                        href="/admin"
                        className="flex items-center gap-3 rounded-[24px] border border-border/60 bg-background/90 px-3 py-3 text-sm font-medium text-foreground transition hover:border-[color:var(--theme-shell-accent-border)] hover:bg-[color:var(--theme-shell-hover-surface)]"
                      >
                        <span className="flex size-9 items-center justify-center rounded-2xl border border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)] text-[color:var(--theme-shell-accent)]">
                          <Shield className="size-4" />
                        </span>
                        <span className="flex-1">{ta("title")}</span>
                        <ArrowRight className="size-4 text-muted-foreground" />
                      </Link>
                    </section>
                  ) : null}
                </div>
              </ScrollArea>

              <div className="space-y-3 border-t border-border/50 p-5">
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

            <section className="flex min-h-0 flex-col bg-background">
              <div className="flex min-h-0 flex-1 flex-col lg:hidden">
                <div className="bg-background px-4 py-3 backdrop-blur">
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
                        <p className="text-sm font-semibold text-foreground">
                          {activeNavItem.label}
                        </p>
                        <p className="text-sm leading-6 text-muted-foreground">
                          {activeNavItem.description}
                        </p>
                      </div>
                      <ScrollArea className="mt-4 w-full whitespace-nowrap">
                        <div className="flex gap-2 pb-1">
                          {featuredItems.map((item) => (
                            <SettingsPanelChip
                              key={item.panel}
                              active={item.panel === activePanel}
                              icon={item.icon}
                              label={item.label}
                              onClick={() => handleSelectPanel(item.panel)}
                            />
                          ))}
                          <SettingsPanelChip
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
                      <p className="text-xs font-medium uppercase tracking-[0.22em] text-[color:var(--theme-shell-accent)]">
                        {t("eyebrow")}
                      </p>
                      <h2 className="text-base font-semibold text-foreground">
                        {t("mobileTitle")}
                      </h2>
                      <p className="text-sm leading-6 text-muted-foreground">
                        {t("mobileDesc")}
                      </p>
                    </div>
                  )}
                </div>

                <div className="min-h-0 flex-1 overflow-y-auto">
                  <div className="mx-auto w-full max-w-6xl p-4 md:p-6">
                    {showPanelSwitcher ? (
                      <PanelRenderer activePanel={activePanel} />
                    ) : (
                      <SettingsOverview
                        navGroups={navGroups}
                        featuredItems={featuredItems}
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
                  {activePanel === "overview" ? (
                    <SettingsOverview
                      navGroups={navGroups}
                      featuredItems={featuredItems}
                      onSelectPanel={handleSelectPanel}
                      appVersion={appVersion}
                      onLogout={handleLogout}
                      showAdminLink={role === "admin"}
                      adminLabel={ta("title")}
                    />
                  ) : (
                    <PanelRenderer activePanel={activePanel} />
                  )}
                </div>
              </div>
            </section>
          </div>
        </div>
      </div>
    </AppLayout>
  );
}

function SettingsOverview({
  navGroups,
  featuredItems,
  onSelectPanel,
  appVersion,
  onLogout,
  showAdminLink,
  adminLabel,
}: {
  navGroups: SettingsWorkspaceNavGroup[];
  featuredItems: SettingsWorkspaceNavGroup["items"];
  onSelectPanel: (panel: SettingsPanelKey) => void;
  appVersion: string;
  onLogout: () => void;
  showAdminLink: boolean;
  adminLabel: string;
}) {
  const t = useTranslations("settings");
  const guideSteps = [
    {
      title: t("overviewGuideStepIdentityTitle"),
      body: t("overviewGuideStepIdentityBody"),
    },
    {
      title: t("overviewGuideStepAppearanceTitle"),
      body: t("overviewGuideStepAppearanceBody"),
    },
    {
      title: t("overviewGuideStepAIAndSafetyTitle"),
      body: t("overviewGuideStepAIAndSafetyBody"),
    },
  ];

  return (
    <div className="space-y-6">
      <section className="rounded-[32px] border border-border/60 bg-background/96 p-5 md:p-6 lg:p-7">
        <div className="grid gap-6 xl:grid-cols-[minmax(0,1.2fr)_minmax(320px,0.95fr)] xl:items-start">
          <div className="space-y-4">
            <div className="inline-flex items-center gap-2 rounded-full border border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)] px-3 py-1 text-[11px] font-medium uppercase tracking-[0.24em] text-[color:var(--theme-shell-accent)]">
              <Sparkles className="size-3.5" />
              <span>{t("overviewTitle")}</span>
            </div>
            <div className="space-y-3">
              <h2 className="max-w-3xl text-2xl font-semibold tracking-tight text-foreground md:text-3xl">
                {t("overviewHeroTitle")}
              </h2>
              <p className="max-w-2xl text-sm leading-7 text-muted-foreground md:text-base">
                {t("overviewHeroDesc")}
              </p>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-1">
            {featuredItems.map((item) => (
              <SettingsOverviewActionCard
                key={item.panel}
                item={item}
                onSelectPanel={onSelectPanel}
              />
            ))}
          </div>
        </div>
      </section>

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1.55fr)_minmax(320px,0.92fr)]">
        <div className="space-y-4">
          {navGroups.map((group) => (
            <section
              key={group.label}
              className="rounded-[28px] border border-border/55 bg-background/92 p-4 md:p-5"
            >
              <div className="mb-4 space-y-1">
                <p className="text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">
                  {group.label}
                </p>
                {group.description ? (
                  <p className="max-w-2xl text-sm leading-6 text-muted-foreground">
                    {group.description}
                  </p>
                ) : null}
              </div>
              <div className="grid gap-3 md:grid-cols-2">
                {group.items.map((item) => (
                  <SettingsOverviewPanelCard
                    key={item.panel}
                    item={item}
                    onSelectPanel={onSelectPanel}
                  />
                ))}
              </div>
            </section>
          ))}
        </div>

        <aside className="space-y-4">
          <section className="rounded-[28px] border border-border/55 bg-background/92 p-5">
            <p className="text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">
              {t("overviewGuideTitle")}
            </p>
            <ol className="mt-4 space-y-4">
              {guideSteps.map((step, index) => (
                <li key={step.title} className="flex items-start gap-3">
                  <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full border border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)] text-xs font-semibold text-[color:var(--theme-shell-accent)]">
                    {index + 1}
                  </span>
                  <div className="space-y-1">
                    <p className="text-sm font-medium text-foreground">{step.title}</p>
                    <p className="text-sm leading-6 text-muted-foreground">{step.body}</p>
                  </div>
                </li>
              ))}
            </ol>
          </section>

          <section className="rounded-[28px] border border-border/55 bg-background/92 p-5">
            <p className="text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">
              {t("overviewSafetyTitle")}
            </p>
            <div className="mt-3 space-y-3 text-sm leading-6 text-muted-foreground">
              <p>{t("overviewSafetyBody")}</p>
              {showAdminLink ? <p>{t("overviewAdminDesc")}</p> : null}
              <p>
                {t("version")} v{appVersion}
              </p>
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
    case "overview":
    default:
      return null;
  }
}
