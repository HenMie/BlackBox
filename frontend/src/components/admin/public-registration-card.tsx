"use client";

import { useTranslations } from "next-intl";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import type { AdminSystemSettings } from "@/hooks/use-admin";

interface PublicRegistrationCardProps {
  error: string;
  loading: boolean;
  saving: boolean;
  settings: AdminSystemSettings | null;
  onToggle: (checked: boolean) => void;
}

export function PublicRegistrationCard({
  error,
  loading,
  saving,
  settings,
  onToggle,
}: PublicRegistrationCardProps) {
  const t = useTranslations("admin.registrationControl");
  const enabled = settings?.allow_public_registration ?? false;

  return (
    <Card className="rounded-[1.75rem] border-paper-border/25 bg-paper/80 shadow-none">
      <CardContent className="flex flex-col gap-4 p-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-sm font-semibold sm:text-base">{t("title")}</h2>
            {loading ? (
              <Skeleton className="h-5 w-24" />
            ) : (
              <Badge variant={enabled ? "default" : "secondary"}>
                {enabled ? t("enabled") : t("disabled")}
              </Badge>
            )}
          </div>
          <p className="text-sm text-muted-foreground">{t("description")}</p>
          <p className="text-xs text-muted-foreground">{t("impact")}</p>
          {error ? <p role="alert" className="text-xs text-destructive">{error}</p> : null}
        </div>

        <div className="flex items-center gap-3 self-start rounded-xl border border-paper-border/25 bg-paper-muted/45 px-3 py-2">
          <span className="text-xs text-muted-foreground">{t("switchLabel")}</span>
          {loading ? (
            <Skeleton className="h-6 w-11 rounded-full" />
          ) : (
            <Switch
              aria-label={t("title")}
              checked={enabled}
              disabled={saving || !settings}
              onCheckedChange={onToggle}
            />
          )}
        </div>
      </CardContent>
    </Card>
  );
}
