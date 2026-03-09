"use client";

import type { ReactNode } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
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
    <section className="rounded-[28px] border border-border/60 bg-gradient-to-br from-background via-background to-muted/35 p-5 shadow-sm">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1.5">
          <h2 className="text-2xl font-semibold tracking-tight">{title}</h2>
          <p className="max-w-2xl text-sm leading-6 text-muted-foreground">
            {description}
          </p>
        </div>
        {action ? <div className="shrink-0">{action}</div> : null}
      </div>
    </section>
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
    <Card className={cn("rounded-[28px] border-border/60 shadow-sm", className)}>
      {title || description || action ? (
        <CardHeader className="gap-2 px-5 pt-5 pb-0 sm:flex-row sm:items-start sm:justify-between">
          <div className="space-y-1">
            {title ? <CardTitle className="text-base">{title}</CardTitle> : null}
            {description ? (
              <CardDescription className="text-sm leading-6">
                {description}
              </CardDescription>
            ) : null}
          </div>
          {action ? <div className="shrink-0">{action}</div> : null}
        </CardHeader>
      ) : null}
      <CardContent className={cn("p-5", contentClassName)}>{children}</CardContent>
    </Card>
  );
}
