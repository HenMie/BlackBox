"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import {
  AnimatePresence,
  motion,
} from "framer-motion";
import {
  AlertCircle,
  Brain,
  ChevronDown,
  ChevronUp,
  Database,
  Eye,
  Image,
  Loader2,
  MessageSquare,
  RefreshCw,
  Search,
  Sparkles,
  Table,
  Target,
  Zap,
  type LucideIcon,
} from "lucide-react";
import { SettingsPanelCard } from "@/components/settings/settings-panel-layout";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, api } from "@/lib/api";
import { cn } from "@/lib/utils";
import {
  filterPresetsByType,
  useModelPresets,
  type CanonicalPresetType,
  type ModelPreset,
} from "@/hooks/use-model-presets";
import { PROVIDERS, useModelProfiles, type ModelProfile } from "@/hooks/use-providers";

const FOLLOW_ADMIN_VALUE = "__follow_admin__";
const LEGACY_CUSTOM_VALUE = "__legacy_custom__";

const TASK_TYPES: Array<{
  key: string;
  translationKey: string;
  presetType: CanonicalPresetType;
  icon: LucideIcon;
  group: "core" | "memory" | "multimodal";
}> = [
  { key: "main_chat", translationKey: "main_chat", presetType: "text", icon: MessageSquare, group: "core" },
  { key: "table_fill", translationKey: "table_fill", presetType: "text", icon: Table, group: "core" },
  { key: "embedding", translationKey: "embedding", presetType: "embedding", icon: Database, group: "memory" },
  { key: "memory_query", translationKey: "memory_query", presetType: "text", icon: Search, group: "memory" },
  { key: "memory_rerank", translationKey: "memory_rerank", presetType: "rerank", icon: Target, group: "memory" },
  { key: "image_generation", translationKey: "image_generation", presetType: "image_generation", icon: Image, group: "multimodal" },
  { key: "vision", translationKey: "vision", presetType: "text", icon: Eye, group: "multimodal" },
];

const GROUPS = [
  { key: "core", icon: Zap, translationKey: "coreChat" },
  { key: "memory", icon: Brain, translationKey: "memorySystem" },
  { key: "multimodal", icon: Sparkles, translationKey: "multimodal" },
] as const;

function getCurrentSelectionValue(current: ModelProfile | null, presets: ModelPreset[]) {
  if (!current || current.assignment_mode === "follow_admin") {
    return FOLLOW_ADMIN_VALUE;
  }
  if (current.effective_preset_id && presets.some((preset) => preset.id === current.effective_preset_id)) {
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

type ModelAssignmentSaveError = Readonly<{
  message: string;
  partial: boolean;
}>;

function ModelAssignmentAlert({
  title,
  message,
  description,
  actionLabel,
  onAction,
  className,
}: {
  title: string;
  message: string;
  description?: string;
  actionLabel?: string;
  onAction?: () => void;
  className?: string;
}) {
  const titleId = useId();
  const descriptionId = useId();
  const messageId = useId();
  const describedBy = description
    ? `${descriptionId} ${messageId}`
    : messageId;

  return (
    <div
      role="alert"
      aria-labelledby={titleId}
      aria-describedby={describedBy}
      aria-live="assertive"
      className={cn(
        "rounded-xl border border-destructive/30 bg-destructive/5 px-4 py-3",
        className,
      )}
    >
      <div className="flex gap-3">
        <AlertCircle className="mt-0.5 size-4 shrink-0 text-destructive" aria-hidden="true" />
        <div className="min-w-0 flex-1 space-y-2">
          <div className="space-y-1">
            <p id={titleId} className="text-sm font-medium text-destructive">{title}</p>
            {description ? (
              <p id={descriptionId} className="text-sm leading-5 text-destructive/90">{description}</p>
            ) : null}
            <p id={messageId} className="break-words text-sm leading-5 text-destructive/90">{message}</p>
          </div>
          {actionLabel && onAction ? (
            <Button variant="outline" size="sm" onClick={onAction}>
              <RefreshCw className="size-3.5" aria-hidden="true" />
              {actionLabel}
            </Button>
          ) : null}
        </div>
      </div>
    </div>
  );
}

export function ModelTaskAssignmentSectionV2({ presetsVersion }: ModelTaskAssignmentSectionProps) {
  const {
    profiles,
    loading: profilesLoading,
    error: profilesError,
    refresh,
  } = useModelProfiles();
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

  const emptyLoadError = profilesError && profiles.length === 0
    ? { message: profilesError, onRetry: refresh }
    : presetsError && presets.length === 0
      ? { message: presetsError, onRetry: refreshPresets }
      : null;

  return (
    <SettingsPanelCard
      title={t("modelAssignment")}
      description={t("modelAssignmentWorkspaceDesc")}
      contentClassName="space-y-4"
    >
      {emptyLoadError ? (
        <ModelAssignmentAlert
          title={t("modelAssignmentLoadErrorTitle")}
          message={emptyLoadError.message}
          description={t("modelAssignmentLoadErrorDesc")}
          actionLabel={t("retryLoad")}
          onAction={emptyLoadError.onRetry}
        />
      ) : null}

      {!emptyLoadError ? (
        <>
      <div className="rounded-2xl border border-border/60 bg-muted/20 px-4 py-3">
        <p className="text-sm font-medium text-foreground">{t("modelAssignmentWorkspaceTitle")}</p>
        <p className="mt-1 text-sm text-muted-foreground">{t("modelAssignmentWorkspaceHint")}</p>
      </div>

      {presets.length === 0 ? (
        <div className="rounded-xl border border-amber-400/40 bg-amber-50 px-4 py-3 text-sm dark:bg-amber-500/10">
          <p className="font-medium text-foreground">{t("modelAssignmentBlockedTitle")}</p>
          <p className="mt-1 text-muted-foreground">{t("addPresetFirst")}</p>
        </div>
      ) : null}

      {profilesError ? (
        <ModelAssignmentAlert
          title={`${t("modelAssignmentPartialLoadErrorTitle")}: ${t("modelAssignmentProfilesLoadErrorLabel")}`}
          message={profilesError}
          description={t("modelAssignmentPartialLoadErrorDesc", {
            source: t("modelAssignmentProfilesLoadErrorLabel"),
          })}
          actionLabel={t("retryLoad")}
          onAction={refresh}
        />
      ) : null}
      {presetsError ? (
        <ModelAssignmentAlert
          title={`${t("modelAssignmentPartialLoadErrorTitle")}: ${t("modelAssignmentPresetsLoadErrorLabel")}`}
          message={presetsError}
          description={t("modelAssignmentPartialLoadErrorDesc", {
            source: t("modelAssignmentPresetsLoadErrorLabel"),
          })}
          actionLabel={t("retryLoad")}
          onAction={refreshPresets}
        />
      ) : null}

      <div className="hidden md:block" role="region" aria-label={t("bulkReviewTitle")}>
        <DesktopTableView
          taskTypes={TASK_TYPES}
          profileMap={profileMap}
          presets={presets}
          onSaved={refresh}
        />
      </div>

      <div className="md:hidden">
        <MobileGroupedView
          taskTypes={TASK_TYPES}
          profileMap={profileMap}
          presets={presets}
          onSaved={refresh}
        />
      </div>
        </>
      ) : null}
    </SettingsPanelCard>
  );
}

function DesktopTableView({
  taskTypes,
  profileMap,
  presets,
  onSaved,
}: {
  taskTypes: typeof TASK_TYPES;
  profileMap: Map<string, ModelProfile>;
  presets: ModelPreset[];
  onSaved: () => void;
}) {
  const t = useTranslations("settings");
  const tc = useTranslations("common");
  const [changes, setChanges] = useState<Map<string, string>>(new Map());
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<ModelAssignmentSaveError | null>(null);

  const handleChange = (taskType: string, presetId: string, currentValue: string) => {
    setChanges((prev) => {
      const next = new Map(prev);
      if (presetId === currentValue) {
        next.delete(taskType);
        return next;
      }
      next.set(taskType, presetId);
      return next;
    });
  };

  const handleSaveAll = async () => {
    if (changes.size === 0) return;
    const submittedChanges = new Map(changes);
    const submittedEntries = Array.from(submittedChanges.entries());
    setSaving(true);
    setSaveError(null);
    try {
      const results = await Promise.allSettled(
        submittedEntries.map(async ([taskType, presetId]) => {
          const body = presetId === FOLLOW_ADMIN_VALUE
            ? { assignment_mode: "follow_admin" }
            : { assignment_mode: "custom", model_preset_id: presetId };
          await api(`/v1/settings/models/${taskType}`, {
            method: "PATCH",
            body: JSON.stringify(body),
          });
        }),
      );

      const successfulEntries = submittedEntries.filter(
        (_, index) => results[index]?.status === "fulfilled",
      );
      const failedEntries = submittedEntries.flatMap(([taskType], index) => {
        const result = results[index];
        return result?.status === "rejected" ? [[taskType, result.reason] as const] : [];
      });

      if (successfulEntries.length > 0) {
        setChanges((prev) => {
          const next = new Map(prev);
          successfulEntries.forEach(([taskType, presetId]) => {
            if (next.get(taskType) === presetId) {
              next.delete(taskType);
            }
          });
          return next;
        });
        onSaved();
      }

      if (failedEntries.length > 0) {
        const failures = failedEntries.map(([taskType, reason]) => {
          const task = taskTypes.find((candidate) => candidate.key === taskType);
          return {
            label: task ? t(`taskTypes.${task.translationKey}`) : taskType,
            message: resolveModelAssignmentSaveError(reason, tc("saveFailed")),
          };
        });
        const message = submittedEntries.length === 1
          ? failures[0].message
          : failures.map((failure) => `${failure.label}: ${failure.message}`).join("; ");
        setSaveError({
          message,
          partial: successfulEntries.length > 0,
        });
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="overflow-hidden rounded-2xl border border-border/60 bg-background/80">
      <div className="flex flex-col gap-3 border-b border-border/40 px-4 py-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <p className="text-sm font-medium text-foreground">{t("bulkReviewTitle")}</p>
          <p className="text-xs text-muted-foreground">{t("bulkReviewDesc")}</p>
        </div>
        <Button
          size="sm"
          onClick={handleSaveAll}
          disabled={saving || changes.size === 0}
          aria-busy={saving ? "true" : undefined}
          aria-live={saving ? "polite" : undefined}
          aria-atomic={saving ? "true" : undefined}
          className="gap-1.5"
        >
          {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
          {saving ? tc("saving") : changes.size > 0 ? `${tc("save")} (${changes.size})` : tc("save")}
        </Button>
      </div>

      <div className="divide-y divide-border/30">
        {taskTypes.map((task) => {
          const current = profileMap.get(task.key) ?? null;
          const taskPresets = filterPresetsByType(presets, task.presetType);
          const currentValue = getCurrentSelectionValue(current, taskPresets);
          const selectedValue = changes.get(task.key) ?? currentValue;
          const isDirty = changes.has(task.key);

          return (
            <div
              key={task.key}
              className="grid grid-cols-[minmax(0,1.15fr)_minmax(0,0.9fr)_minmax(240px,1fr)] items-center gap-4 px-4 py-3 transition-colors hover:bg-muted/30"
            >
              <div className="flex min-w-0 items-center gap-2">
                <task.icon className="size-4 shrink-0" />
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium">{t(`taskTypes.${task.translationKey}`)}</p>
                  <p className="text-xs text-muted-foreground">{t(`taskTypeDescriptions.${task.translationKey}`)}</p>
                </div>
              </div>

              <div className="min-w-0 text-xs text-muted-foreground">
                <span className="block text-[11px] font-medium uppercase tracking-[0.18em] text-muted-foreground/80">
                  {t("currentSelectionLabel")}
                </span>
                <span className="block truncate">
                  {current?.assignment_mode === "follow_admin"
                    ? t("followAdmin")
                    : `${current?.provider ?? "-"} / ${current?.model ?? "-"}`}
                </span>
              </div>

              <Select value={selectedValue} onValueChange={(value) => handleChange(task.key, value, currentValue)}>
                <SelectTrigger
                  className={cn("w-full min-w-[240px]", isDirty && "ring-2 ring-primary/40")}
                  aria-label={`${t(`taskTypes.${task.translationKey}`)} - ${t("selectPreset")}`}
                >
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value={FOLLOW_ADMIN_VALUE}>{t("followAdmin")}</SelectItem>
                  {taskPresets.map((preset) => (
                    <SelectItem key={preset.id} value={preset.id}>
                      {preset.name} ({PROVIDERS.find((provider) => provider.key === preset.provider)?.label ?? preset.provider} / {preset.model_name})
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          );
        })}
      </div>

      {saveError ? (
        <ModelAssignmentAlert
          title={t("modelAssignmentSaveErrorTitle")}
          message={saveError.message}
          description={t(
            saveError.partial
              ? "modelAssignmentPartialSaveErrorDesc"
              : "modelAssignmentSaveErrorDesc",
          )}
          className="mx-4 mb-4 mt-3"
        />
      ) : null}
    </div>
  );
}

function MobileGroupedView({
  taskTypes,
  profileMap,
  presets,
  onSaved,
}: {
  taskTypes: typeof TASK_TYPES;
  profileMap: Map<string, ModelProfile>;
  presets: ModelPreset[];
  onSaved: () => void;
}) {
  const t = useTranslations("settings");
  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(new Set(["core"]));

  const groupedTasks = useMemo(
    () => GROUPS.map((group) => ({
      ...group,
      tasks: taskTypes.filter((task) => task.group === group.key),
    })),
    [taskTypes],
  );

  const toggleGroup = (groupKey: string) => {
    setExpandedGroups((prev) => {
      const next = new Set(prev);
      if (next.has(groupKey)) {
        next.delete(groupKey);
      } else {
        next.add(groupKey);
      }
      return next;
    });
  };

  return (
      <div className="space-y-3" role="region" aria-label={t("modelAssignmentGroupsLabel")}>
      {groupedTasks.map((group) => {
        const isExpanded = expandedGroups.has(group.key);
        return (
          <div key={group.key} className="overflow-hidden rounded-2xl border border-border/60 bg-background/80">
            <button
              type="button"
              onClick={() => toggleGroup(group.key)}
              className="flex w-full items-center justify-between px-4 py-3 transition-colors hover:bg-muted/30"
            >
              <div className="flex items-center gap-2 text-left">
                <group.icon className="size-5 shrink-0" />
                <div>
                  <p className="text-sm font-medium">{t(`groups.${group.translationKey}`)}</p>
                  <p className="text-xs text-muted-foreground">
                    {t(`groupDescriptions.${group.translationKey}`, { count: group.tasks.length })}
                  </p>
                </div>
              </div>
              {isExpanded ? <ChevronUp className="size-4" /> : <ChevronDown className="size-4" />}
            </button>

            <AnimatePresence>
              {isExpanded ? (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: "auto", opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  transition={{ duration: 0.2 }}
                  className="overflow-hidden"
                >
                  <div className="divide-y divide-border/20 border-t border-border/30">
                    {group.tasks.map((task) => (
                      <MobileTaskRow
                        key={task.key}
                        task={task}
                        current={profileMap.get(task.key) ?? null}
                        presets={filterPresetsByType(presets, task.presetType)}
                        onSaved={onSaved}
                      />
                    ))}
                  </div>
                </motion.div>
              ) : null}
            </AnimatePresence>
          </div>
        );
      })}
    </div>
  );
}

function MobileTaskRow({
  task,
  current,
  presets,
  onSaved,
}: {
  task: typeof TASK_TYPES[number];
  current: ModelProfile | null;
  presets: ModelPreset[];
  onSaved: () => void;
}) {
  const t = useTranslations("settings");
  const tc = useTranslations("common");
  const currentValue = getCurrentSelectionValue(current, presets);
  const [selectedValue, setSelectedValue] = useState(currentValue);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const currentValueRef = useRef(currentValue);

  useEffect(() => {
    setSelectedValue((previousSelectedValue) => {
      const previousCurrentValue = currentValueRef.current;
      currentValueRef.current = currentValue;
      if (previousSelectedValue !== previousCurrentValue) {
        return previousSelectedValue;
      }
      return currentValue;
    });
  }, [currentValue]);

  const isDirty = selectedValue !== currentValue;

  const handleSave = async () => {
    setSaving(true);
    setError("");
    try {
      const body = selectedValue === FOLLOW_ADMIN_VALUE
        ? { assignment_mode: "follow_admin" }
        : { assignment_mode: "custom", model_preset_id: selectedValue };
      await api(`/v1/settings/models/${task.key}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      });
      onSaved();
    } catch (err) {
      setError(resolveModelAssignmentSaveError(err, tc("saveFailed")));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-3 px-4 py-4">
      <div className="flex items-start gap-2">
        <task.icon className="mt-0.5 size-4 shrink-0" />
        <div className="min-w-0">
          <p className="text-sm font-medium">{t(`taskTypes.${task.translationKey}`)}</p>
          <p className="text-xs text-muted-foreground">{t(`taskTypeDescriptions.${task.translationKey}`)}</p>
        </div>
      </div>

      <div className="text-xs text-muted-foreground">
        <span className="font-medium text-foreground">{t("currentSelectionLabel")}: </span>
        {current?.assignment_mode === "follow_admin"
          ? t("followAdmin")
          : `${current?.provider ?? "-"} / ${current?.model ?? "-"}`}
      </div>

      <div className="flex gap-2">
        <Select value={selectedValue} onValueChange={setSelectedValue}>
          <SelectTrigger
            className={cn("flex-1", isDirty && "ring-2 ring-primary/40")}
            aria-label={`${t(`taskTypes.${task.translationKey}`)} - ${t("selectPreset")}`}
          >
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={FOLLOW_ADMIN_VALUE}>{t("followAdmin")}</SelectItem>
            {presets.map((preset) => (
              <SelectItem key={preset.id} value={preset.id}>
                {preset.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Button
          size="sm"
          onClick={handleSave}
          disabled={saving || !isDirty}
          aria-busy={saving ? "true" : undefined}
          aria-live={saving ? "polite" : undefined}
          aria-atomic={saving ? "true" : undefined}
          className="gap-1.5"
        >
          {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
          {saving ? tc("saving") : tc("save")}
        </Button>
      </div>

      {error ? (
        <ModelAssignmentAlert
          title={t("modelAssignmentMobileSaveErrorTitle", {
            task: t(`taskTypes.${task.translationKey}`),
          })}
          message={error}
          description={t("modelAssignmentSaveErrorDesc")}
        />
      ) : null}
    </div>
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
        <div className="hidden md:block">
          <div className="space-y-3 rounded-2xl border p-4">
            {Array.from({ length: 5 }).map((_, index) => (
              <div key={index} className="flex items-center gap-4">
                <Skeleton className="h-4 w-32" />
                <Skeleton className="h-4 flex-1" />
                <Skeleton className="h-10 w-64" />
              </div>
            ))}
          </div>
        </div>
        <div className="space-y-3 md:hidden">
          {Array.from({ length: 3 }).map((_, index) => (
            <div key={index} className="rounded-2xl border p-4">
              <Skeleton className="mb-3 h-6 w-40" />
            </div>
          ))}
        </div>
      </div>
    </SettingsPanelCard>
  );
}
