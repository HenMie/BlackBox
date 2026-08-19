"use client";

import { useState, type ComponentType } from "react";
import { motion } from "framer-motion";
import { LogOut, PanelLeftOpen, type LucideProps } from "lucide-react";
import { MOTION_DURATION, MOTION_EASE } from "@/components/motion";
import type { SettingsPanelKey } from "@/components/settings/settings-panels";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { cn } from "@/lib/utils";

type SettingsNavIcon = ComponentType<LucideProps>;

export interface SettingsNavItem {
  readonly panel: SettingsPanelKey;
  readonly label: string;
  readonly icon: SettingsNavIcon;
}

export interface SettingsNavGroup {
  readonly label: string;
  readonly items: readonly SettingsNavItem[];
}

interface SettingsNavigationProps {
  readonly activePanel: SettingsPanelKey;
  readonly groups: readonly SettingsNavGroup[];
  readonly navigationLabel: string;
  readonly logoutLabel: string;
  readonly versionLabel: string;
  readonly appVersion: string;
  readonly onSelectPanel: (panel: SettingsPanelKey) => void;
  readonly onLogout: () => void;
}

export function SettingsSubnav(props: SettingsNavigationProps) {
  return (
    <div
      className="app-middle-panel settings-subnav flex h-full min-h-0 flex-col shadow-none [--radius:0.5rem] [&_.ui-paper-button]:!shadow-none [&_.ui-paper-button-outline]:!shadow-none"
      style={{ boxShadow: "none" }}
    >
      <SettingsNavigationContent {...props} />
    </div>
  );
}

export function SettingsMobileNavigation({
  description,
  ...props
}: SettingsNavigationProps & { readonly description: string }) {
  const [open, setOpen] = useState(false);

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          className="h-11 w-11 rounded-lg lg:hidden"
          aria-label={props.navigationLabel}
          title={props.navigationLabel}
        >
          <PanelLeftOpen aria-hidden="true" className="size-5" />
        </Button>
      </SheetTrigger>
      <SheetContent
        side="left"
        className="settings-subnav w-[min(88vw,320px)] gap-0 border-r p-0 shadow-none sm:max-w-[320px]"
        style={{ boxShadow: "none" }}
      >
        <SheetHeader className="border-b px-5 py-5 text-left">
          <SheetTitle>{props.navigationLabel}</SheetTitle>
          <SheetDescription>{description}</SheetDescription>
        </SheetHeader>
        <SettingsNavigationContent
          {...props}
          onSelectPanel={(panel) => {
            props.onSelectPanel(panel);
            setOpen(false);
          }}
        />
      </SheetContent>
    </Sheet>
  );
}

function SettingsNavigationContent({
  activePanel,
  groups,
  navigationLabel,
  logoutLabel,
  versionLabel,
  appVersion,
  onSelectPanel,
  onLogout,
}: SettingsNavigationProps) {
  return (
    <>
      <div className="app-middle-panel-header hidden items-center px-6 lg:flex">
        <h1 className="app-middle-panel-title text-xl font-semibold text-foreground">{navigationLabel}</h1>
      </div>
      <ScrollArea className="min-h-0 flex-1">
        <nav aria-label={navigationLabel} className="space-y-6 px-3 py-5">
          {groups.map((group) => (
            <section key={group.label} className="space-y-1.5">
              <h2 className="px-3 text-xs font-medium text-muted-foreground">
                {group.label}
              </h2>
              <div className="space-y-1">
                {group.items.map((item) => {
                  const active = item.panel === activePanel;
                  return (
                    <motion.button
                      key={item.panel}
                      type="button"
                      onClick={() => onSelectPanel(item.panel)}
                      aria-current={active ? "page" : undefined}
                      className={cn(
                        "settings-subnav-item flex h-11 w-full items-center gap-3 rounded-lg px-3 text-left text-sm transition-colors",
                        active
                          ? "settings-subnav-item-active font-medium"
                          : "text-muted-foreground hover:bg-[color:var(--settings-hover)] hover:text-foreground",
                      )}
                      whileTap={{ scale: 0.98 }}
                      transition={{ duration: MOTION_DURATION.fast, ease: MOTION_EASE.out }}
                    >
                      <item.icon aria-hidden="true" className="size-[18px] shrink-0" />
                      <span className="truncate">{item.label}</span>
                    </motion.button>
                  );
                })}
              </div>
            </section>
          ))}
        </nav>
      </ScrollArea>
      <div className="shrink-0 space-y-2 border-t p-3">
        <Button
          type="button"
          variant="ghost"
          className="h-11 w-full justify-start rounded-lg px-3 text-destructive hover:bg-destructive/10 hover:text-destructive"
          onClick={onLogout}
        >
          <LogOut aria-hidden="true" className="size-4" />
          {logoutLabel}
        </Button>
        <p className="px-3 text-xs text-muted-foreground">
          {versionLabel} v{appVersion}
        </p>
      </div>
    </>
  );
}
