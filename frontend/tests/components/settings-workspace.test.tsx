import React from "react";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import enMessages from "../../messages/en.json";
import zhMessages from "../../messages/zh-CN.json";

const mocks = vi.hoisted(() => ({
  clearTokens: vi.fn(),
  profileMounted: vi.fn(),
  replace: vi.fn(),
  searchParams: new URLSearchParams(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: vi.fn(),
    replace: mocks.replace,
    back: vi.fn(),
    refresh: vi.fn(),
    prefetch: vi.fn(),
  }),
  usePathname: () => "/settings",
  useSearchParams: () => mocks.searchParams,
  redirect: vi.fn(),
}));

vi.mock("next-intl", () => ({
  useTranslations: (namespace: string) => (key: string) => `${namespace}.${key}`,
}));

vi.mock("next/dynamic", () => ({
  default: (loader: () => Promise<unknown>, options?: { loading?: () => React.ReactNode }) => {
    const LazyComponent = React.lazy(async () => {
      const loaded = await loader();
      return { default: ((loaded as { default?: React.ComponentType }).default ?? loaded) as React.ComponentType };
    });

    return function DynamicComponent(props: object) {
      return (
        <React.Suspense fallback={options?.loading?.() ?? null}>
          <LazyComponent {...props} />
        </React.Suspense>
      );
    };
  },
}));

vi.mock("@/components/app-layout", () => ({
  AppLayout: ({
    children,
    leftPanel,
    leftPanelVariant,
    mobileShowChat,
    mobileHideTitleBar,
  }: {
    children: React.ReactNode;
    leftPanel?: React.ReactNode;
    leftPanelVariant?: string;
    mobileShowChat?: boolean;
    mobileHideTitleBar?: boolean;
  }) => (
    <div
      data-testid="app-layout"
      data-left-panel-variant={leftPanelVariant}
      data-mobile-show-chat={String(mobileShowChat)}
      data-mobile-hide-title-bar={String(mobileHideTitleBar)}
    >
      {leftPanel}
      {children}
    </div>
  ),
}));

vi.mock("@/hooks/use-auth-guard", () => ({
  useAuthGuard: () => true,
}));

vi.mock("@/lib/auth", () => ({
  clearTokens: mocks.clearTokens,
}));

vi.mock("@/components/settings/user-profiles-panel", () => ({
  UserProfilesPanel: () => {
    mocks.profileMounted();
    return <div>profile-panel</div>;
  },
}));

vi.mock("@/components/settings/preferences-panel", () => ({
  PreferencesPanel: () => <div>preferences-panel</div>,
}));

vi.mock("@/components/settings/appearance-panel", () => ({
  AppearancePanel: () => <div>appearance-panel</div>,
}));

vi.mock("@/components/settings/models-workspace-panel", () => ({
  ModelsWorkspacePanel: () => <div>models-panel</div>,
}));

vi.mock("@/components/settings/token-usage-panel", () => ({
  TokenUsagePanel: () => <div>tokens-panel</div>,
}));

vi.mock("@/components/settings/backup-management-panel", () => ({
  BackupManagementPanel: () => <div>backup-panel</div>,
}));

import { SettingsWorkspace } from "@/components/settings/settings-workspace";

describe("SettingsWorkspace", () => {
  beforeEach(() => {
    mocks.searchParams = new URLSearchParams();
    mocks.replace.mockReset();
    mocks.clearTokens.mockReset();
    mocks.profileMounted.mockReset();
  });

  it("renders the requested panel on first paint", async () => {
    mocks.searchParams = new URLSearchParams("panel=tokens");

    render(<SettingsWorkspace appVersion="1.0.0" />);

    expect((await screen.findAllByText("tokens-panel")).length).toBeGreaterThan(0);
    expect(screen.queryByText("profile-panel")).not.toBeInTheDocument();
    expect(mocks.profileMounted).not.toHaveBeenCalled();
  });

  it("renders identity profiles by default in the settings master-detail shell", async () => {
    render(<SettingsWorkspace appVersion="1.0.0" />);

    expect(await screen.findByText("profile-panel")).toBeInTheDocument();
    expect(screen.getByTestId("app-layout")).toHaveAttribute(
      "data-left-panel-variant",
      "settings",
    );
    expect(screen.getByTestId("app-layout")).toHaveAttribute("data-mobile-show-chat", "true");
    expect(screen.getByTestId("app-layout")).toHaveAttribute("data-mobile-hide-title-bar", "true");
    const navigation = screen.getByRole("navigation", { name: "settings.title" });
    expect(
      within(navigation).getByRole("button", { name: "settings.userProfiles" }),
    ).toHaveAttribute("aria-current", "page");
  });

  it.each(["overview", "unknown"])(
    "normalizes the legacy or invalid %s panel to identity profiles",
    async (panel) => {
      mocks.searchParams = new URLSearchParams(`panel=${panel}`);

      render(<SettingsWorkspace appVersion="1.0.0" />);

      expect(await screen.findByText("profile-panel")).toBeInTheDocument();
      expect(screen.queryByText("tokens-panel")).not.toBeInTheDocument();
    },
  );

  it("renders the appearance panel when requested by query param", async () => {
    mocks.searchParams = new URLSearchParams("panel=appearance");

    render(<SettingsWorkspace appVersion="1.0.0" />);

    expect((await screen.findAllByText("appearance-panel")).length).toBeGreaterThan(0);
    expect(screen.queryByText("profile-panel")).not.toBeInTheDocument();
  });

  it("renders the backup panel when requested by query param", async () => {
    mocks.searchParams = new URLSearchParams("panel=backup");

    render(<SettingsWorkspace appVersion="1.0.0" />);

    expect((await screen.findAllByText("backup-panel")).length).toBeGreaterThan(0);
    expect(screen.queryByText("profile-panel")).not.toBeInTheDocument();
  });

  it("switches panels with one route update", async () => {
    const user = userEvent.setup();

    render(<SettingsWorkspace appVersion="1.0.0" />);

    const navigation = screen.getByRole("navigation", { name: "settings.title" });
    await user.click(
      within(navigation).getByRole("button", { name: "settings.modelAssignment" }),
    );

    expect(await screen.findByText("models-panel")).toBeInTheDocument();
    expect(mocks.replace).toHaveBeenCalledWith("/settings?panel=models", { scroll: false });
  });

  it("keeps every settings panel available in the mobile navigation sheet", async () => {
    const user = userEvent.setup();
    mocks.searchParams = new URLSearchParams("panel=models");

    render(<SettingsWorkspace appVersion="1.0.0" />);

    await user.click(screen.getByRole("button", { name: "settings.title" }));
    const switcher = await screen.findByRole("dialog");
    expect(switcher).toHaveClass("motion-reduce:animate-none", "motion-reduce:transition-none");

    for (const label of [
      "settings.userProfiles",
      "settings.preferencesPanel",
      "settings.appearancePanel",
      "settings.modelAssignment",
      "settings.tokenUsage",
      "settings.dataBackups",
    ]) {
      expect(within(switcher).getByRole("button", { name: label })).toBeInTheDocument();
    }

    expect(
      within(switcher).getByRole("button", { name: "settings.modelAssignment" }),
    ).toHaveAttribute("aria-current", "page");
    expect(
      within(switcher).getByRole("button", { name: "settings.userProfiles" }),
    ).not.toHaveAttribute("aria-current");

    await user.click(
      within(switcher).getByRole("button", { name: "settings.preferencesPanel" }),
    );
    expect(await screen.findByText("preferences-panel")).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(mocks.replace).toHaveBeenCalledWith("/settings?panel=preferences", { scroll: false });
  });

  it("keeps unrelated query parameters when selecting the canonical profile panel", async () => {
    const user = userEvent.setup();
    mocks.searchParams = new URLSearchParams("panel=tokens&from=shortcut");

    render(<SettingsWorkspace appVersion="1.0.0" />);

    const navigation = screen.getByRole("navigation", { name: "settings.title" });
    await user.click(
      within(navigation).getByRole("button", { name: "settings.userProfiles" }),
    );

    expect(await screen.findByText("profile-panel")).toBeInTheDocument();
    expect(mocks.replace).toHaveBeenCalledWith("/settings?from=shortcut", { scroll: false });
  });

  it("keeps logout in the settings subnavigation", async () => {
    const user = userEvent.setup();

    render(<SettingsWorkspace appVersion="1.0.0" />);

    await user.click(screen.getByRole("button", { name: "settings.logout" }));
    expect(mocks.clearTokens).toHaveBeenCalledTimes(1);
    expect(mocks.replace).toHaveBeenCalledWith("/auth/login");
  });

  it("does not show prompt or sticker panels in settings nav", () => {
    render(<SettingsWorkspace appVersion="1.0.0" />);

    expect(screen.queryByText("settings.promptTemplates")).not.toBeInTheDocument();
    expect(screen.queryByText("settings.managementTitle")).not.toBeInTheDocument();
  });

  it("keeps the redesigned settings navigation translation keys available", () => {
    const requiredKeys = [
      "title",
      "navigationDescription",
      "groupIdentity",
      "groupAIWork",
      "groupTrust",
      "userProfiles",
      "preferencesPanel",
      "appearancePanel",
      "modelAssignment",
      "tokenUsage",
      "dataBackups",
      "logout",
      "version",
    ] as const;

    for (const messages of [enMessages, zhMessages]) {
      for (const key of requiredKeys) {
        expect(messages.settings[key], key).toEqual(expect.any(String));
        expect(messages.settings[key].trim().length, key).toBeGreaterThan(0);
      }
      expect(messages.settings).not.toHaveProperty("overviewTitle");
    }
  });
});
