"use client";

import type { ComponentType } from "react";
import { ArrowRight, type LucideProps } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import type { SettingsPanelKey } from "@/components/settings/settings-panels";

type WorkspaceIcon = ComponentType<LucideProps>;

export type SettingsWorkspaceNavItem = {
  label: string;
  description: string;
  panel: SettingsPanelKey;
  icon: WorkspaceIcon;
  featured?: boolean;
  featuredLabel?: string;
};

export type SettingsWorkspaceNavGroup = {
  label: string;
  description?: string;
  items: SettingsWorkspaceNavItem[];
};

interface SettingsSidebarNavButtonProps {
  active: boolean;
  icon: WorkspaceIcon;
  label: string;
  description: string;
  onClick: () => void;
}

interface SettingsOverviewCardProps {
  item: SettingsWorkspaceNavItem;
  onSelectPanel: (panel: SettingsPanelKey) => void;
}

interface SettingsOverviewFeatureCardProps {
  item: SettingsWorkspaceNavItem;
  onSelectPanel: (panel: SettingsPanelKey) => void;
}

interface SettingsPanelChipProps {
  active: boolean;
  icon: WorkspaceIcon;
  label: string;
  onClick: () => void;
}

export function SettingsSidebarNavButton({
  active,
  icon: Icon,
  label,
  description,
  onClick,
}: SettingsSidebarNavButtonProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-current={active ? "page" : undefined}
      className={cn(
        "flex w-full items-start gap-3 rounded-xl border px-3 py-3 text-left transition",
        active
          ? "border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)] text-foreground shadow-[inset_0_1px_0_rgba(255,255,255,0.16)]"
          : "border-transparent bg-transparent text-muted-foreground hover:border-border/45 hover:bg-[color:var(--theme-shell-hover-surface)] hover:text-foreground",
      )}
    >
      <span
        className={cn(
          "mt-0.5 flex size-9 items-center justify-center rounded-2xl border",
          active
            ? "border-[color:var(--theme-shell-accent-border)] bg-background/92 text-[color:var(--theme-shell-accent)]"
            : "border-transparent bg-muted/70 text-muted-foreground",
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

export function SettingsOverviewActionCard({
  item,
  onSelectPanel,
}: SettingsOverviewFeatureCardProps) {
  const Icon = item.icon;

  return (
    <button
      type="button"
      onClick={() => onSelectPanel(item.panel)}
      className="group rounded-[26px] border border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)]/88 p-4 text-left transition hover:-translate-y-0.5 hover:bg-[color:var(--theme-shell-accent-soft)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/30"
    >
      <div className="flex items-start justify-between gap-3">
        <span className="flex size-11 items-center justify-center rounded-2xl border border-[color:var(--theme-shell-accent-border)] bg-background/78 text-[color:var(--theme-shell-accent)] shadow-[inset_0_1px_0_rgba(255,255,255,0.18)]">
          <Icon className="size-4" />
        </span>
        <ArrowRight className="mt-1 size-4 text-muted-foreground transition group-hover:translate-x-0.5 group-hover:text-foreground" />
      </div>
      {item.featuredLabel ? (
        <p className="mt-4 text-[11px] font-medium uppercase tracking-[0.22em] text-[color:var(--theme-shell-accent)]">
          {item.featuredLabel}
        </p>
      ) : null}
      <p className="mt-2 text-base font-semibold text-foreground">{item.label}</p>
      <p className="mt-1 text-sm leading-6 text-muted-foreground">{item.description}</p>
    </button>
  );
}

export function SettingsOverviewPanelCard({
  item,
  onSelectPanel,
}: SettingsOverviewCardProps) {
  const Icon = item.icon;

  return (
    <button
      type="button"
      onClick={() => onSelectPanel(item.panel)}
      className="group rounded-[24px] border border-border/55 bg-background/94 p-4 text-left transition hover:border-[color:var(--theme-shell-accent-border)] hover:bg-[color:var(--theme-shell-hover-surface)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/25"
    >
      <div className="flex items-start gap-3">
        <span className="flex size-10 items-center justify-center rounded-2xl border border-border/55 bg-background/92 text-[color:var(--theme-shell-accent)]">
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

export function SettingsPanelChip({
  active,
  icon: Icon,
  label,
  onClick,
}: SettingsPanelChipProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-current={active ? "page" : undefined}
      className={cn(
        "inline-flex items-center gap-2 rounded-md border px-3 py-2 text-sm transition",
        active
          ? "border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)] text-foreground"
          : "border-border/35 bg-background text-muted-foreground hover:border-[color:var(--theme-shell-accent-border)] hover:bg-[color:var(--theme-shell-hover-surface)] hover:text-foreground",
      )}
    >
      <Icon className="size-4" />
      <span>{label}</span>
    </button>
  );
}

export function SettingsWorkspaceLoadingState() {
  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-border/60 p-5">
        <Skeleton className="mb-3 h-8 w-56" />
        <Skeleton className="h-4 w-[28rem] max-w-full" />
      </div>
      <div className="grid gap-4">
        <Skeleton className="h-40 rounded-xl" />
        <Skeleton className="h-56 rounded-xl" />
      </div>
    </div>
  );
}
