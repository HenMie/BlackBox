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

export function SettingsOverviewActionCard({
  item,
  onSelectPanel,
}: SettingsOverviewCardProps) {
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

export function SettingsOverviewPanelCard({
  item,
  onSelectPanel,
}: SettingsOverviewCardProps) {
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

export function SettingsWorkspaceLoadingState() {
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
