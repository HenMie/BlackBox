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
  role: "user",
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
  AppLayout: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

vi.mock("@/hooks/use-auth-guard", () => ({
  useAuthGuard: () => true,
}));

vi.mock("@/lib/auth", () => ({
  clearTokens: mocks.clearTokens,
  getUserRole: () => mocks.role,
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
    mocks.role = "user";
  });

  it("renders the requested panel on first paint", async () => {
    mocks.searchParams = new URLSearchParams("panel=tokens");

    render(<SettingsWorkspace appVersion="1.0.0" />);

    expect((await screen.findAllByText("tokens-panel")).length).toBeGreaterThan(0);
    expect(screen.queryByText("profile-panel")).not.toBeInTheDocument();
    expect(mocks.profileMounted).not.toHaveBeenCalled();
  });

  it("renders the overview by default without mounting a settings panel", async () => {
    render(<SettingsWorkspace appVersion="1.0.0" />);

    expect(screen.getAllByText("settings.overviewHeroTitle").length).toBeGreaterThan(0);
    expect(screen.getAllByText("settings.overviewRhythmTitle").length).toBeGreaterThan(0);
    expect(screen.getAllByText("settings.overviewRhythmBody").length).toBeGreaterThan(0);
    expect(screen.getAllByText("settings.overviewRhythmFootnote").length).toBeGreaterThan(0);
    expect(
      screen.getByRole("button", { name: /settings\.overviewTitle/i }),
    ).toHaveAttribute("aria-current", "page");
    expect(screen.queryByText("profile-panel")).not.toBeInTheDocument();
    expect(mocks.profileMounted).not.toHaveBeenCalled();
  });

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

  it("lets mobile users jump from overview to a panel without a second route", async () => {
    const user = userEvent.setup();

    render(<SettingsWorkspace appVersion="1.0.0" />);

    await user.click(screen.getAllByRole("button", { name: /settings\.modelAssignment/i })[0]);

    expect((await screen.findAllByText("models-panel")).length).toBeGreaterThan(0);
    expect(mocks.replace).toHaveBeenCalledWith("/settings?panel=models", { scroll: false });
  });

  it("keeps every settings panel available in the mobile panel switcher", async () => {
    mocks.searchParams = new URLSearchParams("panel=models");

    render(<SettingsWorkspace appVersion="1.0.0" />);

    const switcher = screen.getByLabelText("settings.panelSwitcher");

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

    const modelNavigationButtons = screen.getAllByRole("button", {
      name: /settings\.modelAssignment/i,
    });
    expect(modelNavigationButtons).toHaveLength(2);
    for (const button of modelNavigationButtons) {
      expect(button).toHaveAttribute("aria-current", "page");
    }
  });

  it("keeps logout actions in the overview controls", async () => {
    const user = userEvent.setup();

    render(<SettingsWorkspace appVersion="1.0.0" />);

    const logoutButtons = await screen.findAllByRole("button", {
      name: "settings.logout",
    });

    expect(logoutButtons.length).toBeGreaterThanOrEqual(2);
    await user.click(logoutButtons[logoutButtons.length - 1]);
    expect(mocks.clearTokens).toHaveBeenCalledTimes(1);
    expect(mocks.replace).toHaveBeenCalledWith("/auth/login");
  });

  it("renders the localized admin description for admin users", () => {
    mocks.role = "admin";

    render(<SettingsWorkspace appVersion="1.0.0" />);

    expect(screen.getAllByText("settings.overviewAdminDesc").length).toBeGreaterThan(0);
  });

  it("does not show prompt or sticker panels in settings nav", () => {
    render(<SettingsWorkspace appVersion="1.0.0" />);

    expect(screen.queryByText("settings.promptTemplates")).not.toBeInTheDocument();
    expect(screen.queryByText("settings.managementTitle")).not.toBeInTheDocument();
  });

  it("keeps settings overview translation keys available in supported locales", () => {
    const requiredKeys = [
      "groupIdentity",
      "groupIdentityDesc",
      "overviewFeaturedIdentity",
      "overviewFeaturedAppearance",
      "groupAIWork",
      "groupAIWorkDesc",
      "overviewFeaturedAI",
      "groupTrust",
      "groupTrustDesc",
      "panelSwitcher",
      "overviewRhythmTitle",
      "overviewRhythmBody",
      "overviewRhythmFootnote",
      "overviewSafetyTitle",
      "overviewSafetyBody",
      "overviewAdminDesc",
    ] as const;

    for (const messages of [enMessages, zhMessages]) {
      for (const key of requiredKeys) {
        expect(messages.settings[key], key).toEqual(expect.any(String));
        expect(messages.settings[key].trim().length, key).toBeGreaterThan(0);
      }
    }
  });
});
