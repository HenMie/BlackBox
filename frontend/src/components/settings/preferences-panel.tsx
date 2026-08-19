"use client";

import { useEffect, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { useTheme } from "next-themes";
import { Loader2 } from "lucide-react";
import { ApiError, api } from "@/lib/api";
import { LocaleSwitcher } from "@/components/locale-switcher";
import { SettingsPanelCard, SettingsPanelIntro } from "@/components/settings/settings-panel-layout";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";

const FALLBACK_TIMEZONES = [
  "UTC",
  "Asia/Shanghai",
  "Asia/Tokyo",
  "America/Los_Angeles",
  "Europe/London",
] as const;

type IntlWithSupportedValuesOf = typeof Intl & {
  supportedValuesOf?: (key: "timeZone") => string[];
};

function getTimezoneOptions() {
  const intlExt = Intl as IntlWithSupportedValuesOf;
  if (typeof intlExt.supportedValuesOf === "function") {
    return [...intlExt.supportedValuesOf("timeZone")].sort();
  }
  return [...FALLBACK_TIMEZONES];
}

function resolvePreferencesErrorMessage(error: unknown, fallback: string) {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message;
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

export function PreferencesPanel() {
  const t = useTranslations("settings");
  const tc = useTranslations("common");
  const { theme, setTheme } = useTheme();
  const timezoneOptions = useMemo(getTimezoneOptions, []);
  const defaultTimezone = "Asia/Shanghai";
  const [timezone, setTimezone] = useState(defaultTimezone);
  const [draftTimezone, setDraftTimezone] = useState(defaultTimezone);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const me = await api<{ timezone?: string }>("/v1/auth/me");
        if (cancelled) return;
        const currentTimezone = me.timezone || defaultTimezone;
        setTimezone(currentTimezone);
        setDraftTimezone(currentTimezone);
      } catch (error) {
        if (!cancelled) {
          setMessage({
            type: "error",
            text: resolvePreferencesErrorMessage(error, t("timezoneLoadFailed")),
          });
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [t]);

  async function handleSaveTimezone() {
    if (!draftTimezone || draftTimezone === timezone) return;
    setSaving(true);
    setMessage(null);
    try {
      await api("/v1/auth/me", {
        method: "PATCH",
        body: JSON.stringify({ timezone: draftTimezone }),
      });
      setTimezone(draftTimezone);
      setMessage({ type: "success", text: t("timezoneSaved") });
    } catch (error) {
      setMessage({
        type: "error",
        text: resolvePreferencesErrorMessage(
          error,
          error instanceof ApiError && error.status === 422
            ? t("timezoneInvalid")
            : t("timezoneSaveFailed"),
        ),
      });
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      <SettingsPanelIntro
        title={t("preferencesPanel")}
        description={t("preferencesPanelDesc")}
      />
      <SettingsPanelCard contentClassName="p-0">
        <section className="grid gap-4 px-5 py-5 md:grid-cols-[minmax(180px,0.45fr)_minmax(0,1fr)] md:items-center">
          <div className="space-y-1">
            <h3 className="text-sm font-semibold text-foreground">{t("language")}</h3>
            <p className="text-sm leading-6 text-muted-foreground">{t("languageDesc")}</p>
          </div>
          <div className="md:justify-self-end">
            <LocaleSwitcher />
          </div>
        </section>

        <Separator />

        <section className="grid gap-4 px-5 py-5 md:grid-cols-[minmax(180px,0.45fr)_minmax(0,1fr)] md:items-center">
          <div className="space-y-1">
            <h3 className="text-sm font-semibold text-foreground">{t("theme")}</h3>
            <p className="text-sm leading-6 text-muted-foreground">{t("themeDesc")}</p>
            <p className="text-xs leading-5 text-muted-foreground">{t("themeModeToneHint")}</p>
          </div>
          <div className="grid grid-cols-3 gap-1 rounded-lg bg-muted/70 p-1 md:justify-self-end">
            {[
              { value: "light", label: t("themeLight") },
              { value: "dark", label: t("themeDark") },
              { value: "system", label: t("themeSystem") },
            ].map((option) => (
              <Button
                key={option.value}
                type="button"
                size="sm"
                variant={theme === option.value ? "secondary" : "ghost"}
                className="rounded-md px-3 shadow-none"
                aria-pressed={theme === option.value}
                onClick={() => setTheme(option.value)}
              >
                {option.label}
              </Button>
            ))}
          </div>
        </section>

        <Separator />

        <section className="grid gap-4 px-5 py-5 md:grid-cols-[minmax(180px,0.45fr)_minmax(0,1fr)]">
          <div className="space-y-1">
            <h3 className="text-sm font-semibold text-foreground">{t("timezone")}</h3>
            <p className="text-sm leading-6 text-muted-foreground">{t("timezoneDesc")}</p>
          </div>
          <div className="space-y-3">
            <div className="space-y-2">
              <Label htmlFor="timezone-input" className="sr-only">{t("timezone")}</Label>
              <Input
                id="timezone-input"
                list="timezone-options"
                value={draftTimezone}
                disabled={loading || saving}
                onChange={(event) => setDraftTimezone(event.target.value)}
                placeholder={t("timezonePlaceholder")}
              />
              <datalist id="timezone-options">
                {timezoneOptions.map((timezoneOption) => (
                  <option key={timezoneOption} value={timezoneOption} />
                ))}
              </datalist>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Button
                size="sm"
                onClick={handleSaveTimezone}
                disabled={loading || saving || draftTimezone === timezone}
                aria-busy={saving ? "true" : undefined}
                aria-live={saving ? "polite" : undefined}
                aria-atomic={saving ? "true" : undefined}
                className="gap-1.5"
              >
                {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
                {saving ? tc("saving") : tc("save")}
              </Button>
              {message ? (
                <p
                  role={message.type === "error" ? "alert" : "status"}
                  className={
                    message.type === "error"
                      ? "text-xs text-destructive"
                      : "text-xs text-muted-foreground"
                  }
                >
                  {message.text}
                </p>
              ) : null}
            </div>
          </div>
        </section>
      </SettingsPanelCard>
    </div>
  );
}
