"use client";

import {
  AlertTriangle,
  RefreshCw,
} from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useId } from "react";
import {
  SettingsPanelCard,
  SettingsPanelIntro,
} from "@/components/settings/settings-panel-layout";
import {
  getDefaultDisplaySettings,
  THEME_PRESET_OPTIONS,
  useDisplayPreferences,
  type ChatTimestampFormat,
  type DisplaySettings,
  type FontScale,
  type ThemePreset,
} from "./display-preferences-provider";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { cn } from "@/lib/utils";
import { formatChatTimestamp } from "@/lib/chat-timestamp-format";

const FONT_SCALE_STEPS: FontScale[] = ["sm", "md", "lg", "xl"];
const PREVIEW_NOW = new Date("2026-03-15T14:30:00+08:00");
const PREVIEW_MESSAGE_TIME = "2026-03-15T14:18:00+08:00";

const PREVIEW_SCALE_CLASS: Record<FontScale, string> = {
  sm: "[--preview-body:12px] [--preview-caption:11px] [--preview-micro:10px] [--preview-timestamp:10px] [--preview-avatar:30px] [--preview-bubble-px:12px] [--preview-bubble-py:9px] [--preview-gap:10px]",
  md: "[--preview-body:14px] [--preview-caption:12px] [--preview-micro:11px] [--preview-timestamp:10px] [--preview-avatar:32px] [--preview-bubble-px:14px] [--preview-bubble-py:10px] [--preview-gap:12px]",
  lg: "[--preview-body:16px] [--preview-caption:13px] [--preview-micro:12px] [--preview-timestamp:11px] [--preview-avatar:35px] [--preview-bubble-px:16px] [--preview-bubble-py:12px] [--preview-gap:13px]",
  xl: "[--preview-body:18px] [--preview-caption:14px] [--preview-micro:13px] [--preview-timestamp:12px] [--preview-avatar:38px] [--preview-bubble-px:18px] [--preview-bubble-py:13px] [--preview-gap:15px]",
};

function scaleToSliderValue(scale: FontScale) {
  return FONT_SCALE_STEPS.indexOf(scale);
}

function sliderValueToScale(value: number): FontScale {
  return FONT_SCALE_STEPS[value] ?? getDefaultDisplaySettings().font_scale;
}

function withScale(settings: DisplaySettings, fontScale: FontScale): DisplaySettings {
  return { ...settings, font_scale: fontScale };
}

function withTimestampFormat(
  settings: DisplaySettings,
  format: ChatTimestampFormat,
): DisplaySettings {
  return { ...settings, chat_timestamp_format: format };
}

function withThemePreset(
  settings: DisplaySettings,
  themePreset: ThemePreset,
): DisplaySettings {
  return { ...settings, theme_preset: themePreset };
}

export function AppearancePanel() {
  const locale = useLocale();
  const t = useTranslations("settings");
  const saveErrorTitleId = useId();
  const saveErrorDetailId = useId();
  const {
    displaySettings,
    status,
    lastError,
    isReady,
    updateDisplaySettings,
    retrySave,
  } = useDisplayPreferences();

  const timestampOptions: Array<{
    value: ChatTimestampFormat;
    label: string;
    description: string;
  }> = [
    {
      value: "time_only",
      label: t("timestampOption_time_only"),
      description: t("timestampOptionDesc_time_only"),
    },
    {
      value: "time_with_date",
      label: t("timestampOption_time_with_date"),
      description: t("timestampOptionDesc_time_with_date"),
    },
    {
      value: "relative",
      label: t("timestampOption_relative"),
      description: t("timestampOptionDesc_relative"),
    },
  ];
  const themePresetOptions: Array<{
    value: ThemePreset;
    label: string;
    description: string;
  }> = THEME_PRESET_OPTIONS.map((value) => ({
    value,
    label: t(`themePreset_${value}`),
    description: t(`themePresetDesc_${value}`),
  }));
  const previewTimestamp = formatChatTimestamp({
    createdAt: PREVIEW_MESSAGE_TIME,
    locale,
    format: displaySettings.chat_timestamp_format,
    now: PREVIEW_NOW,
  });

  return (
    <div className="space-y-6">
      <SettingsPanelIntro
        title={t("appearancePanel")}
        description={t("appearancePanelDesc")}
      />

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.2fr)_minmax(320px,0.8fr)] xl:items-start">
        <div className="space-y-5">
          <SettingsPanelCard
            title={t("themePresetTitle")}
            description={t("themePresetDesc")}
          >
            <div role="radiogroup" className="grid gap-3">
              {themePresetOptions.map((option) => {
                const selected = displaySettings.theme_preset === option.value;

                return (
                  <button
                    key={option.value}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() =>
                      updateDisplaySettings(
                        withThemePreset(displaySettings, option.value),
                      )
                    }
                    className={cn(
                      "theme-appearance-preset-preview-surface flex items-start gap-3 rounded-[24px] border px-4 py-3 text-left transition-all active:scale-[0.99]",
                      selected
                        ? "border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)]"
                        : "border-border/60 bg-background hover:border-[color:var(--theme-shell-accent-border)] hover:bg-[color:var(--theme-shell-accent-soft)]/45",
                    )}
                  >
                    <span
                      className={cn(
                        "mt-1 flex size-5 shrink-0 items-center justify-center rounded-full border",
                        selected
                          ? "border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent)] text-primary-foreground"
                          : "border-border/80",
                      )}
                    >
                      <span
                        className={cn(
                          "size-2 rounded-full",
                          selected ? "bg-current" : "bg-transparent",
                        )}
                      />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-medium text-foreground">
                        {option.label}
                      </span>
                      <span className="block text-xs leading-5 text-muted-foreground">
                        {option.description}
                      </span>
                    </span>
                  </button>
                );
              })}
            </div>
          </SettingsPanelCard>

          <SettingsPanelCard
            title={t("fontScaleTitle")}
            description={t("fontScaleDesc")}
          >
            <div className="space-y-6">
              <input
                type="range"
                min={0}
                max={FONT_SCALE_STEPS.length - 1}
                step={1}
                value={scaleToSliderValue(displaySettings.font_scale)}
                disabled={!isReady || status === "bootstrapping"}
                onChange={(event) =>
                  updateDisplaySettings(
                    withScale(
                      displaySettings,
                      sliderValueToScale(Number(event.target.value)),
                    ),
                  )
                }
                className="h-2 w-full cursor-pointer appearance-none rounded-full bg-muted accent-primary"
                aria-label={t("fontScaleTitle")}
              />
              <div className="grid grid-cols-4 gap-2 text-center text-xs font-medium uppercase tracking-[0.18em] text-muted-foreground">
                {FONT_SCALE_STEPS.map((scale) => (
                  <button
                    key={scale}
                    type="button"
                    onClick={() =>
                      updateDisplaySettings(withScale(displaySettings, scale))
                    }
                    className={cn(
                      "rounded-2xl border px-3 py-2.5 transition-all active:scale-[0.98]",
                      displaySettings.font_scale === scale
                        ? "border-primary/40 bg-primary/8 text-foreground"
                        : "border-border/60 bg-background text-muted-foreground hover:bg-accent hover:text-foreground",
                    )}
                  >
                    {t(`fontScaleOption_${scale}`)}
                  </button>
                ))}
              </div>
            </div>
          </SettingsPanelCard>

          <SettingsPanelCard
            title={t("chatTimestampFormatTitle")}
            description={t("chatTimestampFormatDesc")}
          >
            <div role="radiogroup" className="grid gap-3">
              {timestampOptions.map((option) => {
                const selected =
                  displaySettings.chat_timestamp_format === option.value;
                const example = formatChatTimestamp({
                  createdAt: PREVIEW_MESSAGE_TIME,
                  locale,
                  format: option.value,
                  now: PREVIEW_NOW,
                });

                return (
                  <button
                    key={option.value}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() =>
                      updateDisplaySettings(
                        withTimestampFormat(displaySettings, option.value),
                      )
                    }
                    className={cn(
                      "flex items-center gap-3 rounded-[24px] border px-4 py-3 text-left transition-all active:scale-[0.99]",
                      selected
                        ? "border-primary/30 bg-primary/8"
                        : "border-border/60 bg-background hover:bg-accent/30",
                    )}
                  >
                    <span
                      className={cn(
                        "flex size-5 items-center justify-center rounded-full border",
                        selected
                          ? "border-primary bg-primary text-primary-foreground"
                          : "border-border/80",
                      )}
                    >
                      <span
                        className={cn(
                          "size-2 rounded-full",
                          selected ? "bg-current" : "bg-transparent",
                        )}
                      />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-medium text-foreground">
                        {option.label}
                      </span>
                      <span className="block text-xs text-muted-foreground">
                        {option.description}
                      </span>
                    </span>
                    <span className="rounded-xl border border-dashed border-border/70 bg-muted/40 px-3 py-1.5 text-[10px] font-normal tracking-[0.01em] text-muted-foreground/60 tabular-nums">
                      {example}
                    </span>
                  </button>
                );
              })}
            </div>
          </SettingsPanelCard>

          {lastError ? (
            <SettingsPanelCard
              title={t("appearanceSaveErrorTitle")}
              description={t("appearanceSaveErrorDesc")}
            >
              <div className="flex flex-wrap items-center gap-3 text-sm">
                <div
                  role="alert"
                  aria-live="assertive"
                  aria-labelledby={saveErrorTitleId}
                  aria-describedby={saveErrorDetailId}
                  className="inline-flex items-center gap-2 rounded-full border border-border/60 bg-background px-3 py-1.5 text-foreground"
                >
                  <AlertTriangle className="size-4" aria-hidden="true" />
                  <span id={saveErrorTitleId} className="sr-only">
                    {t("appearanceSaveErrorTitle")}
                  </span>
                  <span id={saveErrorDetailId}>{lastError}</span>
                </div>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={retrySave}
                  disabled={status !== "save_error_unsynced"}
                >
                  <RefreshCw className="mr-2 size-4" />
                  {t("retryAppearanceSave")}
                </Button>
              </div>
            </SettingsPanelCard>
          ) : null}
        </div>

        <SettingsPanelCard
          title={t("appearancePreviewTitle")}
          description={t("appearancePreviewDesc")}
            className="xl:sticky xl:top-6"
          contentClassName="space-y-4"
        >
          <div
            className={cn(
              "theme-appearance-preset-preview-surface overflow-hidden rounded-[28px] border border-[color:var(--theme-shell-accent-border)] bg-background",
              PREVIEW_SCALE_CLASS[displaySettings.font_scale],
            )}
          >
            <div className="flex items-center justify-between gap-3 border-b border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)]/55 px-4 py-3">
              <div>
                <p className="text-xs font-medium uppercase tracking-[0.24em] text-[color:var(--theme-shell-accent)]">
                  {t("appearancePreviewConversation")}
                </p>
                <p className="mt-1 [font-size:var(--preview-caption)] text-muted-foreground">
                  {t("appearancePreviewMeta")}
                </p>
              </div>
              <span className="inline-flex items-center rounded-full border border-[color:var(--theme-shell-accent-border)] bg-background/80 px-2.5 py-1 text-[10px] font-medium uppercase tracking-[0.2em] text-[color:var(--theme-shell-accent)]">
                {t(`themePreset_${displaySettings.theme_preset}`)}
              </span>
            </div>
            <div className="space-y-[var(--preview-gap)] bg-[linear-gradient(180deg,color-mix(in_oklab,var(--theme-shell-accent-soft)_36%,transparent),transparent_34%)] px-4 py-4">
              <div className="flex items-center justify-between gap-3 rounded-2xl border border-[color:var(--theme-shell-accent-border)] bg-background/82 px-3 py-2">
                <div className="inline-flex items-center gap-2 rounded-full border border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)] px-2.5 py-1 text-[10px] font-medium uppercase tracking-[0.18em] text-[color:var(--theme-shell-accent)]">
                  <span className="size-1.5 rounded-full bg-[color:var(--theme-shell-accent)]" />
                  {t("appearanceCurrentThemePreset")}
                </div>
                <span className="text-[10px] font-medium uppercase tracking-[0.18em] text-muted-foreground">
                  {t("appearancePreviewMeta")}
                </span>
              </div>
              <div className="flex justify-end gap-[var(--preview-gap)]">
                <div className="flex max-w-[80%] flex-col items-end space-y-1.5">
                  <div className="rounded-2xl rounded-tr-md bg-primary px-[var(--preview-bubble-px)] py-[var(--preview-bubble-py)] text-primary-foreground transition-all">
                    <p className="[font-size:var(--preview-body)] leading-relaxed">
                      {t("appearancePreviewUserMessage")}
                    </p>
                  </div>
                  <p className="mt-1 px-1 text-right [font-size:var(--preview-timestamp)] font-normal tracking-[0.01em] tabular-nums text-muted-foreground/60">
                    {previewTimestamp}
                  </p>
                </div>
                <div className="mt-1 flex h-[var(--preview-avatar)] w-[var(--preview-avatar)] items-center justify-center rounded-full bg-primary [font-size:var(--preview-caption)] font-semibold text-primary-foreground transition-all">
                  U
                </div>
              </div>

              <div className="flex gap-[var(--preview-gap)]">
                <div className="mt-1 flex h-[var(--preview-avatar)] w-[var(--preview-avatar)] items-center justify-center rounded-full bg-muted [font-size:var(--preview-caption)] font-semibold text-muted-foreground transition-all">
                  AI
                </div>
                <div className="flex max-w-[80%] flex-col space-y-1.5">
                  <div className="rounded-2xl rounded-tl-md border border-border/50 bg-background/90 px-[var(--preview-bubble-px)] py-[var(--preview-bubble-py)] transition-all">
                    <p className="[font-size:var(--preview-body)] leading-relaxed text-foreground">
                      {t("appearancePreviewAssistantMessage")}
                    </p>
                  </div>
                  <p className="mt-1 px-1 [font-size:var(--preview-timestamp)] font-normal tracking-[0.01em] tabular-nums text-muted-foreground/60">
                    {previewTimestamp}
                  </p>
                </div>
              </div>

              <div className="grid gap-2 rounded-[20px] border border-border/60 bg-background/78 p-3">
                <div className="flex items-center justify-between gap-3">
                  <span className="text-[11px] font-medium uppercase tracking-[0.18em] text-muted-foreground">
                    {t("appearanceCurrentThemePreset")}
                  </span>
                  <span className="inline-flex items-center rounded-full border border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)] px-2.5 py-1 text-[10px] font-medium uppercase tracking-[0.18em] text-[color:var(--theme-shell-accent)]">
                    {t(`themePreset_${displaySettings.theme_preset}`)}
                  </span>
                </div>
                <div className="h-2 rounded-full bg-muted/70">
                  <div className="h-2 w-[58%] rounded-full bg-primary" />
                </div>
              </div>
            </div>
          </div>

          <Separator />

          <div className="grid gap-3 rounded-[24px] border border-border/60 bg-muted/20 p-4 text-sm text-muted-foreground">
            <div className="flex items-center justify-between">
              <span>{t("appearanceCurrentScale")}</span>
              <span className="font-medium text-foreground">
                {t(`fontScaleOption_${displaySettings.font_scale}`)}
              </span>
            </div>
            <div className="flex items-center justify-between gap-3">
              <span>{t("appearanceCurrentTimestampMode")}</span>
              <span className="font-medium text-foreground">
                {
                  timestampOptions.find(
                    (option) => option.value === displaySettings.chat_timestamp_format,
                  )?.label
                }
              </span>
            </div>
            <div className="flex items-center justify-between gap-3">
              <span>{t("appearanceCurrentThemePreset")}</span>
              <span className="font-medium text-foreground">
                {t(`themePreset_${displaySettings.theme_preset}`)}
              </span>
            </div>
          </div>
        </SettingsPanelCard>
      </div>
    </div>
  );
}
