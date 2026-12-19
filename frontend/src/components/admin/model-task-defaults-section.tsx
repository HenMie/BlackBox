"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { Loader2, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  clearAdminModelTaskDefault,
  saveAdminModelTaskDefault,
  useAdminModelTaskDefaults,
  type AdminModelTaskDefault,
} from "@/hooks/use-admin-model-task-defaults";
import {
  filterPresetsByType,
  isModelPresetAssignable,
  PROVIDERS,
  type CanonicalPresetType,
  type NormalizedModelPreset,
} from "@/lib/admin-models";

const UNSELECTED_VALUE = "__unselected__";

const TASK_TYPES: Array<{
  key: string;
  translationKey: string;
  presetType: CanonicalPresetType;
}> = [
  { key: "main_chat", translationKey: "main_chat", presetType: "text" },
  { key: "diary", translationKey: "diary", presetType: "text" },
  { key: "moment", translationKey: "moment", presetType: "text" },
  {
    key: "image_generation",
    translationKey: "image_generation",
    presetType: "image_generation",
  },
  { key: "vision", translationKey: "vision", presetType: "text" },
];

function resolveAdminTaskDefaultSaveError(error: unknown, fallback: string) {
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

function AdminTaskDefaultInlineAlert({
  title,
  detail,
  className = "",
}: {
  title: string;
  detail: string;
  className?: string;
}) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-live="assertive"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className={`rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive ${className}`}
    >
      <p id={titleId} className="font-medium">{title}</p>
      <p id={detailId}>{detail}</p>
    </div>
  );
}

interface ModelTaskDefaultsSectionProps {
  presets: NormalizedModelPreset[];
  presetsVersion: number;
  presetsLoading?: boolean;
  presetsError?: string | null;
}

export function ModelTaskDefaultsSection({
  presets,
  presetsVersion,
  presetsLoading = false,
  presetsError = null,
}: ModelTaskDefaultsSectionProps) {
  const { defaults, loading, error, refresh } = useAdminModelTaskDefaults();
  const t = useTranslations("admin.modelPresets");
  const tSettings = useTranslations("settings");

  useEffect(() => {
    if (presetsVersion > 0) {
      refresh();
    }
  }, [presetsVersion, refresh]);

  const defaultMap = useMemo(
    () => new Map(defaults.map((item) => [item.task_type, item])),
    [defaults],
  );

  const showLoadingSkeleton =
    loading || (presetsLoading && presets.length === 0);
  const distinctPresetsError =
    presetsError && presetsError !== error ? presetsError : null;

  return (
    <Card className="border-border/50 bg-card/50 backdrop-blur-sm">
      <CardHeader>
        <CardTitle>{t("assignmentTitle")}</CardTitle>
        <CardDescription>{t("assignmentDescription")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {showLoadingSkeleton ? (
          <div className="space-y-3" aria-busy="true">
            {Array.from({ length: TASK_TYPES.length }).map((_, index) => (
              <div key={index} className="rounded-2xl border p-4">
                <Skeleton className="mb-3 h-4 w-32" />
                <div className="flex flex-col gap-3 sm:flex-row">
                  <Skeleton className="h-10 flex-1" />
                  <Skeleton className="h-10 w-20" />
                </div>
              </div>
            ))}
          </div>
        ) : (
          TASK_TYPES.map((task) => (
            <AdminTaskDefaultRow
              key={task.key}
              current={defaultMap.get(task.key) ?? null}
              label={tSettings(`taskTypes.${task.translationKey}`)}
              selectPresetLabel={tSettings("selectPreset")}
              taskType={task.key}
              presets={filterPresetsByType(presets, task.presetType).filter(
                isModelPresetAssignable,
              )}
              presetsLoadFailed={Boolean(presetsError)}
              onSaved={refresh}
            />
          ))
        )}
        {error ? (
          <AdminTaskDefaultInlineAlert
            title={t("defaultLoadFailed")}
            detail={error}
          />
        ) : null}
        {distinctPresetsError ? (
          <AdminTaskDefaultInlineAlert
            title={t("defaultLoadFailed")}
            detail={distinctPresetsError}
          />
        ) : null}
      </CardContent>
    </Card>
  );
}

function AdminTaskDefaultRow({
  current,
  label,
  selectPresetLabel,
  taskType,
  presets,
  presetsLoadFailed,
  onSaved,
}: {
  current: AdminModelTaskDefault | null;
  label: string;
  selectPresetLabel: string;
  taskType: string;
  presets: NormalizedModelPreset[];
  presetsLoadFailed: boolean;
  onSaved: () => void;
}) {
  const t = useTranslations("admin.modelPresets");
  const tc = useTranslations("common");
  const currentPresetId = current?.model_preset_id ?? UNSELECTED_VALUE;
  const [selectedPresetId, setSelectedPresetId] = useState<string>(currentPresetId);
  const [saving, setSaving] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [clearConfirmOpen, setClearConfirmOpen] = useState(false);
  const [clearError, setClearError] = useState("");
  const [error, setError] = useState("");
  const currentPresetIdRef = useRef(currentPresetId);
  const saveButtonLabel = saving ? tc("saving") : tc("save");

  useEffect(() => {
    setSelectedPresetId((previousSelectedPresetId) => {
      const previousCurrentPresetId = currentPresetIdRef.current;
      currentPresetIdRef.current = currentPresetId;
      if (previousSelectedPresetId !== previousCurrentPresetId) {
        return previousSelectedPresetId;
      }
      return currentPresetId;
    });
  }, [currentPresetId]);

  const dirty = selectedPresetId !== currentPresetId;

  async function handleSave() {
    if (selectedPresetId === UNSELECTED_VALUE) {
      return;
    }
    setError("");
    setSaving(true);
    try {
      await saveAdminModelTaskDefault(taskType, selectedPresetId);
      onSaved();
    } catch (err) {
      setError(resolveAdminTaskDefaultSaveError(err, tc("saveFailed")));
    } finally {
      setSaving(false);
    }
  }

  async function handleClear() {
    setClearError("");
    setClearing(true);
    try {
      await clearAdminModelTaskDefault(taskType);
      setClearConfirmOpen(false);
      setSelectedPresetId(UNSELECTED_VALUE);
      toast.success(t("clearDefaultSuccess"));
      onSaved();
    } catch (err) {
      setClearError(resolveAdminTaskDefaultSaveError(err, t("clearDefaultFailed")));
    } finally {
      setClearing(false);
    }
  }

  return (
    <div className="rounded-2xl border border-border/60 p-4">
      <div className="mb-3 space-y-1">
        <p className="text-sm font-medium">{label}</p>
        <p className="text-xs text-muted-foreground">
          {t("currentDefault", {
            value:
              current?.is_configured && current.provider && current.model_name
                ? `${current.preset_name ?? t("name")} · ${current.provider} / ${current.model_name}`
                : t("noDefault"),
          })}
        </p>
      </div>
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
        <div className="flex-1 space-y-1">
          <Label className="text-xs">{t("name")}</Label>
          <Select value={selectedPresetId} onValueChange={setSelectedPresetId}>
            <SelectTrigger aria-label={`${label} - ${selectPresetLabel}`}>
              <SelectValue placeholder={tc("select")} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={UNSELECTED_VALUE} disabled>
                {tc("select")}
              </SelectItem>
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
        <div className="flex shrink-0 gap-2">
          <Button
            size="sm"
            onClick={handleSave}
            disabled={saving || clearing || !dirty || selectedPresetId === UNSELECTED_VALUE}
            aria-busy={saving ? "true" : undefined}
            aria-live={saving ? "polite" : undefined}
            aria-atomic={saving ? "true" : undefined}
            aria-label={saveButtonLabel}
            title={saveButtonLabel}
            className="gap-1.5"
          >
            {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
            {saveButtonLabel}
          </Button>
          {current?.is_configured ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => {
                setClearError("");
                setClearConfirmOpen(true);
              }}
              disabled={saving || clearing}
              className="gap-1.5 text-destructive hover:bg-destructive/10 hover:text-destructive"
            >
              {clearing ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              {t("clearDefault")}
            </Button>
          ) : null}
        </div>
      </div>
      {presets.length === 0 && !presetsLoadFailed ? (
        <p className="mt-2 text-xs text-muted-foreground">{t("noMatchingPresets")}</p>
      ) : null}
      {error ? (
        <AdminTaskDefaultInlineAlert
          title={t("defaultSaveFailed")}
          detail={error}
          className="mt-2"
        />
      ) : null}
      <AlertDialog
        open={clearConfirmOpen}
        onOpenChange={(open) => {
          if (!clearing) {
            setClearConfirmOpen(open);
            if (!open) setClearError("");
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("clearDefault")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("clearDefaultConfirm", { task: label })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          {clearError ? (
            <AdminTaskDefaultInlineAlert
              title={t("clearDefaultFailed")}
              detail={clearError}
            />
          ) : null}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={clearing}>{tc("cancel")}</AlertDialogCancel>
            <AlertDialogAction
              onClick={(event) => {
                event.preventDefault();
                void handleClear();
              }}
              disabled={clearing}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {clearing ? tc("deleting") : t("clearDefault")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
