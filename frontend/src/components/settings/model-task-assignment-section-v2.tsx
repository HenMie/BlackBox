"use client";

import { useEffect, useId, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { AlertCircle, Check, Loader2, MessageSquare, NotebookPen, Radio } from "lucide-react";
import { SettingsPanelCard } from "@/components/settings/settings-panel-layout";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, api } from "@/lib/api";
import { useModelPresets, type ModelPreset } from "@/hooks/use-model-presets";
import { useModelProfiles, type GenerationConfig, type ModelProfile } from "@/hooks/use-providers";
import {
  defaultGenerationConfig,
  normalizeGenerationConfigForPreset,
} from "@/lib/generation-config";

const FOLLOW_ADMIN_VALUE = "__follow_admin__";
const TASKS = [
  { key: "main_chat", icon: MessageSquare },
  { key: "diary", icon: NotebookPen },
  { key: "moment", icon: Radio },
] as const;

function configForProfile(profile: ModelProfile | null, preset: ModelPreset | undefined) {
  const config = profile?.generation_config ?? defaultGenerationConfig(preset);
  return preset ? normalizeGenerationConfigForPreset(config, preset) : config;
}

function errorMessage(error: unknown, fallback: string) {
  if (error instanceof ApiError && error.message.trim()) return error.message;
  if (error instanceof Error && error.message.trim()) return error.message;
  return fallback;
}

function GenerationConfigFields({
  config,
  preset,
  onChange,
}: {
  config: GenerationConfig;
  preset?: ModelPreset;
  onChange: (config: GenerationConfig) => void;
}) {
  const t = useTranslations("settings");
  const supportsTemperature = preset?.capabilities?.temperature === true;
  const supportsTopP = preset?.capabilities?.top_p === true;
  const supportsReasoning = preset?.capabilities?.reasoning === true;
  const supportsThinking = preset?.capabilities?.thinking === true;
  const maxOutput = Math.min(preset?.max_output_tokens ?? 65_535, 65_535);
  const fieldId = useId();
  const temperatureId = `${fieldId}-temperature`;
  const topPId = `${fieldId}-top-p`;
  const maxTokensId = `${fieldId}-max-tokens`;
  const reasoningId = `${fieldId}-reasoning`;
  const thinkingId = `${fieldId}-thinking`;

  return (
    <div className="grid gap-3 border-t border-border/40 pt-3 sm:grid-cols-2 lg:grid-cols-5">
      <div className="space-y-1.5">
        <Label htmlFor={temperatureId} className="text-xs">{t("modelTemperature")}</Label>
        <Input
          id={temperatureId}
          type="number"
          min={0}
          max={2}
          step={0.1}
          disabled={!supportsTemperature}
          value={config.temperature ?? ""}
          placeholder={supportsTemperature ? t("modelAuto") : t("modelUnsupported")}
          onChange={(event) => onChange({ ...config, temperature: event.target.value === "" ? null : Number(event.target.value) })}
        />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor={topPId} className="text-xs">{t("modelTopP")}</Label>
        <Input
          id={topPId}
          type="number"
          min={0}
          max={1}
          step={0.05}
          disabled={!supportsTopP}
          value={config.top_p ?? ""}
          placeholder={supportsTopP ? t("modelAuto") : t("modelUnsupported")}
          onChange={(event) => onChange({ ...config, top_p: event.target.value === "" ? null : Number(event.target.value) })}
        />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor={maxTokensId} className="text-xs">{t("modelMaxTokens")}</Label>
        <Input
          id={maxTokensId}
          type="number"
          min={1}
          max={maxOutput}
          step={1}
          value={config.max_tokens}
          onChange={(event) => onChange({ ...config, max_tokens: Number(event.target.value) })}
        />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor={reasoningId} className="text-xs">{t("modelReasoning")}</Label>
        <Select
          value={supportsReasoning ? config.reasoning_effort ?? "__auto__" : "__unsupported__"}
          disabled={!supportsReasoning}
          onValueChange={(value) => onChange({ ...config, reasoning_effort: value === "__auto__" ? null : value })}
        >
          <SelectTrigger id={reasoningId}><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value="__unsupported__" disabled>{t("modelUnsupported")}</SelectItem>
            <SelectItem value="__auto__">{t("modelAuto")}</SelectItem>
            {(preset?.reasoning_efforts ?? preset?.capabilities?.reasoning_efforts ?? []).map((option) => <SelectItem key={option} value={option}>{option}</SelectItem>)}
          </SelectContent>
        </Select>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor={thinkingId} className="text-xs">{t("modelThinking")}</Label>
        <Select
          value={supportsThinking ? config.thinking_mode : "__unsupported__"}
          disabled={!supportsThinking}
          onValueChange={(value) => onChange({ ...config, thinking_mode: value as GenerationConfig["thinking_mode"] })}
        >
          <SelectTrigger id={thinkingId}><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value="__unsupported__" disabled>{t("modelUnsupported")}</SelectItem>
            <SelectItem value="auto">{t("modelAuto")}</SelectItem>
            <SelectItem value="enabled">{t("modelThinkingEnabled")}</SelectItem>
            <SelectItem value="disabled">{t("modelThinkingDisabled")}</SelectItem>
          </SelectContent>
        </Select>
      </div>
    </div>
  );
}

function TaskRow({
  task,
  profile,
  presets,
  onSaved,
}: {
  task: typeof TASKS[number];
  profile: ModelProfile | null;
  presets: ModelPreset[];
  onSaved: () => Promise<void> | void;
}) {
  const t = useTranslations("settings");
  const [selection, setSelection] = useState(profile?.assignment_mode === "custom" ? profile.effective_preset_id ?? FOLLOW_ADMIN_VALUE : FOLLOW_ADMIN_VALUE);
  const selectedPreset = presets.find((preset) => preset.id === selection) ?? presets.find((preset) => preset.id === profile?.effective_preset_id);
  const [config, setConfig] = useState(() => configForProfile(profile, selectedPreset));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const nextSelection = profile?.assignment_mode === "custom" ? profile.effective_preset_id ?? FOLLOW_ADMIN_VALUE : FOLLOW_ADMIN_VALUE;
    setSelection(nextSelection);
    setConfig(configForProfile(profile, presets.find((preset) => preset.id === profile?.effective_preset_id)));
  }, [profile, presets]);

  const preset = presets.find((item) => item.id === selection) ?? (selection === FOLLOW_ADMIN_VALUE ? presets.find((item) => item.id === profile?.admin_preset_id) : undefined);
  const isDirty = selection !== (profile?.assignment_mode === "custom" ? profile.effective_preset_id : FOLLOW_ADMIN_VALUE)
    || JSON.stringify(config) !== JSON.stringify(profile?.generation_config ?? defaultGenerationConfig(preset));

  async function apply() {
    setSaving(true);
    setError(null);
    try {
      await api(`/v1/settings/models/${task.key}`, {
        method: "PATCH",
        body: JSON.stringify({
          assignment_mode: selection === FOLLOW_ADMIN_VALUE ? "follow_admin" : "custom",
          model_preset_id: selection === FOLLOW_ADMIN_VALUE ? null : selection,
          generation_config: preset
            ? normalizeGenerationConfigForPreset(config, preset)
            : config,
        }),
      });
      await onSaved();
    } catch (cause) {
      setError(errorMessage(cause, t("modelAssignmentSaveFailed")));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-3 border-b border-border/40 px-4 py-4 last:border-b-0">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <task.icon className="size-4 text-primary" aria-hidden="true" />
          <div>
            <p className="text-sm font-medium">{t(`taskTypes.${task.key}`)}</p>
            <p className="text-xs text-muted-foreground">{t(`taskTypeDescriptions.${task.key}`)}</p>
          </div>
        </div>
        <div className="flex min-w-[18rem] flex-1 items-center justify-end gap-2 sm:flex-none">
          <Select
            value={selection}
            onValueChange={(value) => {
              setSelection(value);
              const nextPreset = presets.find((item) => item.id === value) ?? presets.find((item) => item.id === profile?.admin_preset_id);
              setConfig(defaultGenerationConfig(nextPreset));
            }}
          >
            <SelectTrigger className="min-w-0 flex-1 sm:w-72" aria-label={t(`taskTypes.${task.key}`)}><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value={FOLLOW_ADMIN_VALUE}>{t("followAdmin")}</SelectItem>
              {presets.map((item) => <SelectItem key={item.id} value={item.id}>{item.name} ({item.provider} / {item.model_name})</SelectItem>)}
            </SelectContent>
          </Select>
          <Button size="sm" onClick={() => void apply()} disabled={!isDirty || saving || !preset} aria-busy={saving}>
            {saving ? <Loader2 className="size-3.5 animate-spin" aria-hidden="true" /> : <Check className="size-3.5" aria-hidden="true" />}
            {t("applyModelSettings")}
          </Button>
        </div>
      </div>
      {preset ? <GenerationConfigFields config={config} preset={preset} onChange={setConfig} /> : <p className="text-xs text-destructive">{t("modelAssignmentUnavailable")}</p>}
      {error ? <div className="flex items-center gap-2 text-xs text-destructive" role="alert"><AlertCircle className="size-3.5" aria-hidden="true" />{error}</div> : null}
    </div>
  );
}

export function ModelTaskAssignmentSectionV2(_props: { presetsVersion?: number } = {}) {
  void _props;
  const t = useTranslations("settings");
  const tc = useTranslations("common");
  const { profiles, loading: profilesLoading, error: profilesError, refresh } = useModelProfiles();
  const { presets, loading: presetsLoading, error: presetsError, refresh: refreshPresets } = useModelPresets();
  const profileMap = useMemo(() => new Map(profiles.map((profile) => [profile.task_type, profile])), [profiles]);

  if (profilesLoading || presetsLoading) {
    return (
      <SettingsPanelCard title={t("modelAssignment")}>
        <div role="status" aria-busy="true" aria-label={tc("loading")} className="space-y-4">
          {[0, 1, 2].map((item) => (
            <div key={item} className="space-y-3 border-b pb-4 last:border-b-0 last:pb-0">
              <Skeleton className="h-5 w-32 rounded-md" />
              <Skeleton className="h-10 w-full rounded-md" />
              <Skeleton className="h-16 w-full rounded-md" />
            </div>
          ))}
        </div>
      </SettingsPanelCard>
    );
  }

  return (
    <SettingsPanelCard title={t("modelAssignment")} description={t("modelAssignmentWorkspaceDesc")} contentClassName="p-0">
      {profilesError || presetsError ? (
        <div className="flex items-center justify-between gap-3 border-b border-destructive/20 bg-destructive/5 px-4 py-3 text-sm text-destructive" role="alert">
          <span>{profilesError ?? presetsError}</span>
          <Button variant="outline" size="sm" onClick={() => { void refresh(); void refreshPresets(); }}>{t("retryLoad")}</Button>
        </div>
      ) : null}
      {presets.length === 0 ? <p className="px-4 py-5 text-sm text-muted-foreground">{t("modelAssignmentBlockedTitle")}</p> : null}
      {TASKS.map((task) => <TaskRow key={task.key} task={task} profile={profileMap.get(task.key) ?? null} presets={presets} onSaved={refresh} />)}
    </SettingsPanelCard>
  );
}
