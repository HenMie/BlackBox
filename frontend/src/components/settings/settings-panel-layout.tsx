"use client";

import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

interface SettingsPanelIntroProps {
  title: string;
  description: string;
  action?: ReactNode;
}

interface SettingsPanelCardProps {
  title?: string;
  description?: string;
  action?: ReactNode;
  className?: string;
  contentClassName?: string;
  children: ReactNode;
}

export function SettingsPanelIntro({
  title,
  description,
  action,
}: SettingsPanelIntroProps) {
  return (
    <header className="settings-panel-intro sticky top-0 z-20 -mx-4 flex min-h-[74px] items-center border-b px-4 py-4 md:-mx-6 md:px-6 lg:-mx-8 lg:px-8">
      <div className="flex w-full flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1.5">
          <h2 className="text-xl font-semibold text-foreground md:text-2xl">{title}</h2>
          <p className="max-w-2xl text-sm leading-6 text-muted-foreground">
            {description}
          </p>
        </div>
        {action ? <div className="shrink-0">{action}</div> : null}
      </div>
    </header>
  );
}

export function SettingsPanelCard({
  title,
  description,
  action,
  className,
  contentClassName,
  children,
}: SettingsPanelCardProps) {
  return (
    <section
      data-settings-panel-section=""
      className={cn(
        "settings-panel-section overflow-hidden rounded-lg border bg-[color:var(--settings-section)] shadow-none",
        className,
      )}
      style={{ boxShadow: "none" }}
    >
      {title || description || action ? (
        <div className="flex flex-col gap-2 border-b px-5 py-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="space-y-1">
            {title ? <h3 className="text-sm font-semibold text-foreground">{title}</h3> : null}
            {description ? (
              <p className="text-sm leading-6 text-muted-foreground">
                {description}
              </p>
            ) : null}
          </div>
          {action ? <div className="shrink-0">{action}</div> : null}
        </div>
      ) : null}
      <div className={cn("p-5", contentClassName)}>{children}</div>
    </section>
  );
}
