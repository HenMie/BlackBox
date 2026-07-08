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
      <div className="grid gap-4 xl:grid-cols-2">
        <SettingsPanelCard title={t("language")} description={t("languageDesc")}>
          <LocaleSwitcher />
        </SettingsPanelCard>

        <SettingsPanelCard title={t("theme")} description={t("themeDesc")}>
          <div className="space-y-4">
            <p className="rounded-2xl border border-border/60 bg-muted/25 px-4 py-3 text-sm leading-6 text-muted-foreground">
              {t("themeModeToneHint")}
            </p>
            <div className="grid grid-cols-3 gap-2">
            {[
              { value: "light", label: t("themeLight") },
              { value: "dark", label: t("themeDark") },
              { value: "system", label: t("themeSystem") },
            ].map((option) => (
              <Button
                key={option.value}
                variant={theme === option.value ? "default" : "outline"}
                onClick={() => setTheme(option.value)}
              >
                {option.label}
              </Button>
            ))}
            </div>
          </div>
        </SettingsPanelCard>

        <SettingsPanelCard
          className="xl:col-span-2"
          title={t("timezone")}
          description={t("timezoneDesc")}
        >
          <div className="space-y-3">
            <div className="space-y-2">
              <Label htmlFor="timezone-input">{t("timezone")}</Label>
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
        </SettingsPanelCard>
      </div>
    </div>
  );
}
