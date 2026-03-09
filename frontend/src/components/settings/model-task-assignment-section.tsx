"use client";

import { useEffect, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { api } from "@/lib/api";
import { SettingsPanelCard } from "@/components/settings/settings-panel-layout";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { PROVIDERS, useModelProfiles } from "@/hooks/use-providers";
import {
  filterPresetsByType,
  useModelPresets,
  type CanonicalPresetType,
  type ModelPreset,
} from "@/hooks/use-model-presets";

const TASK_TYPES: Array<{
  key: string;
  translationKey: string;
  presetType: CanonicalPresetType;
}> = [
  { key: "embedding", translationKey: "embedding", presetType: "embedding" },
  {
    key: "image_generation",
    translationKey: "image_generation",
    presetType: "image_generation",
  },
  { key: "table_fill", translationKey: "table_fill", presetType: "text" },
  { key: "vision", translationKey: "vision", presetType: "text" },
  { key: "memory_query", translationKey: "memory_query", presetType: "text" },
  { key: "memory_rerank", translationKey: "memory_rerank", presetType: "rerank" },
];

interface ModelTaskAssignmentSectionProps {
  presetsVersion: number;
}

export function ModelTaskAssignmentSection({
  presetsVersion,
}: ModelTaskAssignmentSectionProps) {
  const { profiles, loading: profilesLoading, refresh } = useModelProfiles();
  const {
    presets,
    loading: presetsLoading,
    error: presetsError,
    refresh: refreshPresets,
  } = useModelPresets();
  const t = useTranslations("settings");

  useEffect(() => {
    if (presetsVersion > 0) {
      refreshPresets();
    }
  }, [presetsVersion, refreshPresets]);

  const profileMap = useMemo(
    () => new Map(profiles.map((profile) => [profile.task_type, profile])),
    [profiles],
  );

  if (profilesLoading || presetsLoading) {
    return <ModelTaskAssignmentSkeleton />;
  }

  return (
    <SettingsPanelCard
      title={t("modelAssignment")}
      description={t("modelAssignmentDesc")}
    >
      <div className="space-y-4">
        {presets.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("addPresetFirst")}</p>
        ) : null}
        {presetsError ? (
          <p className="text-xs text-destructive">{presetsError}</p>
        ) : null}
        <div className="space-y-3">
          {TASK_TYPES.map((task) => (
            <ModelTaskAssignmentRow
              key={task.key}
              taskType={task.key}
              label={t(`taskTypes.${task.translationKey}`)}
              current={profileMap.get(task.key) ?? null}
              presets={filterPresetsByType(presets, task.presetType)}
              onSaved={refresh}
            />
          ))}
        </div>
      </div>
    </SettingsPanelCard>
  );
}

function ModelTaskAssignmentSkeleton() {
  return (
    <SettingsPanelCard>
      <div className="space-y-4">
        <div className="space-y-2">
          <Skeleton className="h-5 w-36" />
          <Skeleton className="h-4 w-72" />
        </div>
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, index) => (
            <div key={index} className="rounded-2xl border p-4">
              <Skeleton className="mb-3 h-4 w-32" />
              <div className="flex flex-col gap-3 sm:flex-row">
                <Skeleton className="h-10 flex-1" />
                <Skeleton className="h-10 w-20" />
              </div>
            </div>
          ))}
        </div>
      </div>
    </SettingsPanelCard>
  );
}

function ModelTaskAssignmentRow({
  taskType,
  label,
  current,
  presets,
  onSaved,
}: {
  taskType: string;
  label: string;
  current: { provider: string; model: string; config?: Record<string, unknown> | null } | null;
  presets: ModelPreset[];
  onSaved: () => void;
}) {
  const currentPresetId = (current?.config?.model_preset_id as string) ?? "";
  const [selectedPresetId, setSelectedPresetId] = useState(currentPresetId);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const t = useTranslations("settings");
  const tc = useTranslations("common");

  useEffect(() => {
    setSelectedPresetId(currentPresetId);
  }, [currentPresetId]);

  const dirty = selectedPresetId !== currentPresetId;
  const selectedPreset = presets.find((preset) => preset.id === selectedPresetId);

  async function handleSave() {
    if (!selectedPreset) return;
    setError("");
    setSaving(true);
    try {
      await api(`/v1/settings/models/${taskType}`, {
        method: "PATCH",
        body: JSON.stringify({
          provider: selectedPreset.provider,
          model: selectedPreset.model_name,
          config: { model_preset_id: selectedPreset.id },
        }),
      });
      onSaved();
    } catch {
      setError(tc("saveFailed"));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card className="gap-0 rounded-2xl border-border/60 bg-background/80 py-0 shadow-none">
      <CardHeader className="px-4 pt-4 pb-1">
        <CardTitle className="text-sm">{label}</CardTitle>
        {current ? (
          <CardDescription className="text-xs">
            {t("current")}: {current.provider} / {current.model}
          </CardDescription>
        ) : null}
      </CardHeader>
      <CardContent className="px-4 pb-4">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
          <div className="flex-1 space-y-1">
            <Label className="text-xs">{t("selectPreset")}</Label>
            <Select value={selectedPresetId} onValueChange={setSelectedPresetId}>
              <SelectTrigger>
                <SelectValue placeholder={tc("select")} />
              </SelectTrigger>
              <SelectContent>
                {presets.map((preset) => (
                  <SelectItem key={preset.id} value={preset.id}>
                    {preset.name} (
                    {PROVIDERS.find((provider) => provider.key === preset.provider)?.label ??
                      preset.provider}
                    {" / "}
                    {preset.model_name})
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <Button
            size="sm"
            onClick={handleSave}
            disabled={saving || !dirty || !selectedPresetId}
          >
            {saving ? "..." : tc("save")}
          </Button>
        </div>
        {error ? <p className="mt-2 text-xs text-destructive">{error}</p> : null}
      </CardContent>
    </Card>
  );
}
