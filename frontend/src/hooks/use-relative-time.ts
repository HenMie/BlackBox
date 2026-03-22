"use client";

import { useMemo } from "react";
import { useLocale, useTranslations } from "next-intl";

/**
 * Returns a locale-aware relative time string for a given date.
 * Uses i18n keys from the "moments" namespace for short-form labels.
 */
export function useRelativeTime(dateStr: string | null | undefined): string {
  const t = useTranslations("moments");
  const locale = useLocale();

  return useMemo(() => {
    if (!dateStr) return "";
    const date = new Date(dateStr);
    if (Number.isNaN(date.getTime())) return "";
    const now = new Date();
    const diff = now.getTime() - date.getTime();
    const minutes = Math.floor(diff / 60000);
    const hours = Math.floor(diff / 3600000);
    const days = Math.floor(diff / 86400000);

    if (minutes < 1) return t("timeJustNow");
    if (minutes < 60) return t("timeMinutes", { count: minutes });
    if (hours < 24) return t("timeHours", { count: hours });
    if (days < 7) return t("timeDays", { count: days });
    return date.toLocaleDateString(locale, { month: "short", day: "numeric" });
  }, [dateStr, t, locale]);
}
