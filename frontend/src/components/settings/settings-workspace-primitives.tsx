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
};

export type SettingsWorkspaceNavGroup = {
  label: string;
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
      className={cn(
        "flex w-full items-start gap-3 rounded-xl border px-3 py-3 text-left transition",
        active
          ? "border-primary/40 bg-primary/10 text-foreground"
          : "border-transparent text-muted-foreground hover:bg-accent/55 hover:text-foreground",
      )}
    >
      <span
        className={cn(
          "mt-0.5 flex size-9 items-center justify-center rounded-lg",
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

export function SettingsOverviewActionCard({
  item,
  onSelectPanel,
}: SettingsOverviewCardProps) {
  const Icon = item.icon;

  return (
    <button
      type="button"
      onClick={() => onSelectPanel(item.panel)}
      className="rounded-xl border border-border/60 bg-background/96 p-4 text-left transition hover:border-primary/20 hover:bg-accent/20"
    >
      <span className="mb-3 flex size-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
        <Icon className="size-4" />
      </span>
      <p className="text-sm font-semibold text-foreground">{item.label}</p>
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
      className="group rounded-xl border border-border/60 bg-background/96 p-4 text-left transition hover:border-primary/20 hover:bg-accent/20"
    >
      <div className="flex items-start gap-3">
        <span className="flex size-10 items-center justify-center rounded-lg border border-border/50 bg-background/90 text-primary">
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
      className={cn(
        "inline-flex items-center gap-2 rounded-md border px-3 py-2 text-sm transition",
        active
          ? "border-primary/22 bg-primary/10 text-foreground"
          : "border-border/35 bg-background text-muted-foreground hover:text-foreground",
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
