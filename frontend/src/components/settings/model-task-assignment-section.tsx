"use client";

import { useEffect, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { Loader2 } from "lucide-react";
import { ApiError, api } from "@/lib/api";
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
import type { ModelProfile } from "@/hooks/use-providers";

const FOLLOW_ADMIN_VALUE = "__follow_admin__";
const LEGACY_CUSTOM_VALUE = "__legacy_custom__";

const TASK_TYPES: Array<{
  key: string;
  translationKey: string;
  presetType: CanonicalPresetType;
}> = [
  { key: "main_chat", translationKey: "main_chat", presetType: "text" },
  { key: "embedding", translationKey: "embedding", presetType: "embedding" },
  { key: "memory_query", translationKey: "memory_query", presetType: "text" },
  { key: "memory_rerank", translationKey: "memory_rerank", presetType: "rerank" },
  {
    key: "image_generation",
    translationKey: "image_generation",
    presetType: "image_generation",
  },
  { key: "table_fill", translationKey: "table_fill", presetType: "text" },
  { key: "vision", translationKey: "vision", presetType: "text" },
];

function getCurrentSelectionValue(
  current: ModelProfile | null,
  presets: ModelPreset[],
) {
  if (!current || current.assignment_mode === "follow_admin") {
    return FOLLOW_ADMIN_VALUE;
  }
  if (
    current.effective_preset_id &&
    presets.some((preset) => preset.id === current.effective_preset_id)
  ) {
    return current.effective_preset_id;
  }
  return LEGACY_CUSTOM_VALUE;
}

function resolveModelAssignmentSaveError(error: unknown, fallback: string) {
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
  const tasksMissingAdminDefault = useMemo(
    () =>
      TASK_TYPES.filter((task) => {
        const profile = profileMap.get(task.key);
        return profile?.assignment_mode === "follow_admin" && !profile.is_admin_default_configured;
      }).map((task) => t(`taskTypes.${task.translationKey}`)),
    [profileMap, t],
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
          <div className="rounded-2xl border border-warning/30 bg-warning/10 px-4 py-3 text-sm">
            <p className="font-medium text-foreground">{t("modelAssignmentBlockedTitle")}</p>
            <p className="mt-1 text-muted-foreground">{t("addPresetFirst")}</p>
          </div>
        ) : null}
        {tasksMissingAdminDefault.length > 0 ? (
          <div className="rounded-2xl border border-warning/30 bg-warning/10 px-4 py-3 text-sm">
            <p className="font-medium text-foreground">{t("modelAssignmentBlockedTitle")}</p>
            <p className="mt-1 text-muted-foreground">
              {t("modelAssignmentAdminBlocked", {
                tasks: tasksMissingAdminDefault.join("、"),
              })}
            </p>
          </div>
        ) : null}
        {presets.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("addPresetFirst")}</p>
        ) : null}
        {presetsError ? (
          <p role="alert" className="text-xs text-destructive">{presetsError}</p>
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
  current: ModelProfile | null;
  presets: ModelPreset[];
  onSaved: () => void;
}) {
  const currentSelectionValue = getCurrentSelectionValue(current, presets);
  const [selectedPresetId, setSelectedPresetId] = useState(currentSelectionValue);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const t = useTranslations("settings");
  const tc = useTranslations("common");

  useEffect(() => {
    setSelectedPresetId(currentSelectionValue);
  }, [currentSelectionValue]);

  const dirty = selectedPresetId !== currentSelectionValue;
  const selectedPreset = presets.find((preset) => preset.id === selectedPresetId);
  const isFollowingAdmin = selectedPresetId === FOLLOW_ADMIN_VALUE;
  const isAdminDefaultConfigured = current?.is_admin_default_configured ?? false;
  const isLegacyCustom =
    current?.assignment_mode === "custom" &&
    currentSelectionValue === LEGACY_CUSTOM_VALUE;
  const rowDisabledReason = !presets.length
    ? t("addPresetFirst")
    : isFollowingAdmin && !isAdminDefaultConfigured
      ? t("adminDefaultNotConfigured")
      : "";

  async function handleSave() {
    setError("");
    setSaving(true);
    try {
      const body = isFollowingAdmin
        ? { assignment_mode: "follow_admin" }
        : {
          assignment_mode: "custom",
          model_preset_id: selectedPreset?.id,
        };
      await api(`/v1/settings/models/${taskType}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      });
      onSaved();
    } catch (err) {
      setError(resolveModelAssignmentSaveError(err, tc("saveFailed")));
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
            {t("current")}: {" "}
            {current.assignment_mode === "follow_admin"
              ? t("followAdmin")
              : `${current.provider ?? "-"} / ${current.model ?? "-"}`}
          </CardDescription>
        ) : null}
      </CardHeader>
      <CardContent className="px-4 pb-4">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
          <div className="flex-1 space-y-1">
            <Label className="text-xs">{t("selectPreset")}</Label>
            <Select value={selectedPresetId} onValueChange={setSelectedPresetId}>
              <SelectTrigger aria-label={`${label} - ${t("selectPreset")}`}>
                <SelectValue placeholder={tc("select")} />
              </SelectTrigger>
              <SelectContent>
                <SelectItem
                  value={FOLLOW_ADMIN_VALUE}
                  disabled={!isAdminDefaultConfigured}
                >
                  {t("followAdmin")}
                </SelectItem>
                {isLegacyCustom ? (
                  <SelectItem value={LEGACY_CUSTOM_VALUE} disabled>
                    {t("legacyCustomConfig")}
                  </SelectItem>
                ) : null}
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
            disabled={
              saving ||
              !dirty ||
              selectedPresetId === LEGACY_CUSTOM_VALUE ||
              (isFollowingAdmin && !isAdminDefaultConfigured)
            }
            aria-busy={saving ? "true" : undefined}
            aria-live={saving ? "polite" : undefined}
            aria-atomic={saving ? "true" : undefined}
            className="gap-1.5"
          >
            {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
            {saving ? tc("saving") : tc("save")}
          </Button>
        </div>
        {isFollowingAdmin && !isAdminDefaultConfigured ? (
          <p className="mt-2 text-xs text-destructive">{t("adminDefaultNotConfigured")}</p>
        ) : null}
        {isFollowingAdmin && isAdminDefaultConfigured ? (
          <p className="mt-2 text-xs text-muted-foreground">
            {t("followingAdmin")}
            {current?.admin_preset_name ? `：${current.admin_preset_name}` : ""}
          </p>
        ) : null}
        {current?.warning ? (
          <p className="mt-2 text-xs text-muted-foreground">{current.warning}</p>
        ) : null}
        {rowDisabledReason ? (
          <p className="mt-2 text-xs text-muted-foreground">{rowDisabledReason}</p>
        ) : null}
        {error ? <p role="alert" className="mt-2 text-xs text-destructive">{error}</p> : null}
      </CardContent>
    </Card>
  );
}
