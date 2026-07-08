"use client";

import { useId } from "react";
import { useTranslations } from "next-intl";
import { Loader2 } from "lucide-react";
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

function PublicRegistrationInlineAlert({
  title,
  detail,
}: {
  title: string;
  detail: string;
}) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-live="assertive"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
    >
      <p id={titleId} className="font-medium">{title}</p>
      <p id={detailId}>{detail}</p>
    </div>
  );
}

export function PublicRegistrationCard({
  error,
  loading,
  saving,
  settings,
  onToggle,
}: PublicRegistrationCardProps) {
  const t = useTranslations("admin.registrationControl");
  const tc = useTranslations("common");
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
          {error ? (
            <PublicRegistrationInlineAlert
              title={t("settingsLoadFailed")}
              detail={error}
            />
          ) : null}
        </div>

        <div className="flex items-center gap-3 self-start rounded-xl border border-paper-border/25 bg-paper-muted/45 px-3 py-2">
          <span className="text-xs text-muted-foreground">{t("switchLabel")}</span>
          {loading ? (
            <Skeleton className="h-6 w-11 rounded-full" />
          ) : (
            <Switch
              aria-busy={saving ? "true" : undefined}
              aria-label={t("switchLabel")}
              checked={enabled}
              disabled={saving || !settings}
              onCheckedChange={onToggle}
              title={t("switchLabel")}
            />
          )}
          {saving ? (
            <>
              <Loader2 className="h-3.5 w-3.5 animate-spin text-muted-foreground" aria-hidden="true" />
              <span role="status" aria-live="polite" aria-atomic="true" className="sr-only">
                {tc("saving")}
              </span>
            </>
          ) : null}
        </div>
      </CardContent>
    </Card>
  );
}
