"use client";

import { useEffect, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import {
  ChevronDown,
  ChevronUp,
  MessageSquare,
  Table,
  Database,
  Search,
  Target,
  Image,
  Eye,
  Zap,
  Brain,
  Sparkles,
  type LucideIcon
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { ApiError, api } from "@/lib/api";
import { SettingsPanelCard } from "@/components/settings/settings-panel-layout";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { cn } from "@/lib/utils";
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
  if (!current || current.assignment_mode === "follow_admin") return FOLLOW_ADMIN_VALUE;
  if (current.effective_preset_id && presets.some((p) => p.id === current.effective_preset_id)) {
    return current.effective_preset_id;
  }
  return LEGACY_CUSTOM_VALUE;
}

interface ModelTaskAssignmentSectionProps {
  presetsVersion: number;
}

export function ModelTaskAssignmentSectionV2({ presetsVersion }: ModelTaskAssignmentSectionProps) {
  const { profiles, loading: profilesLoading, refresh } = useModelProfiles();
  const { presets, loading: presetsLoading, error: presetsError, refresh: refreshPresets } = useModelPresets();
  const t = useTranslations("settings");

  useEffect(() => {
    if (presetsVersion > 0) refreshPresets();
  }, [presetsVersion, refreshPresets]);

  const profileMap = useMemo(
    () => new Map(profiles.map((profile) => [profile.task_type, profile])),
    [profiles]
  );

  if (profilesLoading || presetsLoading) {
    return <ModelTaskAssignmentSkeleton />;
  }

  return (
    <SettingsPanelCard title={t("modelAssignment")} description={t("modelAssignmentDesc")}>
      <div className="space-y-4">
        {presets.length === 0 && (
          <div className="rounded-2xl border border-warning/30 bg-warning/10 px-4 py-3 text-sm">
            <p className="font-medium text-foreground">{t("modelAssignmentBlockedTitle")}</p>
            <p className="mt-1 text-muted-foreground">{t("addPresetFirst")}</p>
          </div>
        )}
        {presetsError && <p className="text-xs text-destructive">{presetsError}</p>}

        {/* Desktop: Compact Table */}
        <div className="hidden md:block">
          <DesktopTableView
            taskTypes={TASK_TYPES}
            profileMap={profileMap}
            presets={presets}
            onSaved={refresh}
          />
        </div>

        {/* Mobile: Grouped Accordion */}
        <div className="md:hidden">
          <MobileGroupedView
            taskTypes={TASK_TYPES}
            profileMap={profileMap}
            presets={presets}
            onSaved={refresh}
          />
        </div>
      </div>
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
  const [error, setError] = useState("");

  const handleChange = (taskType: string, presetId: string) => {
    setChanges((prev) => new Map(prev).set(taskType, presetId));
  };

  const handleSaveAll = async () => {
    if (changes.size === 0) return;
    setSaving(true);
    setError("");
    try {
      await Promise.all(
        Array.from(changes.entries()).map(([taskType, presetId]) => {
          const body = presetId === FOLLOW_ADMIN_VALUE
            ? { assignment_mode: "follow_admin" }
            : { assignment_mode: "custom", model_preset_id: presetId };
          return api(`/v1/settings/models/${taskType}`, {
            method: "PATCH",
            body: JSON.stringify(body),
          });
        })
      );
      setChanges(new Map());
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : tc("saveFailed"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="rounded-2xl border border-border/60 bg-background/80 overflow-hidden">
      <div className="flex items-center justify-between px-4 py-3 border-b border-border/40">
        <span className="text-sm font-medium">{t("modelAssignment")}</span>
        <Button size="sm" onClick={handleSaveAll} disabled={saving || changes.size === 0}>
          {saving ? "..." : changes.size > 0 ? `${tc("save")} (${changes.size})` : tc("save")}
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
            <div key={task.key} className="flex items-center gap-4 px-4 py-3 hover:bg-muted/30 transition-colors">
              <div className="flex items-center gap-2 w-32 shrink-0">
                <task.icon className="size-4 shrink-0" />
                <span className="text-sm font-medium">{t(`taskTypes.${task.translationKey}`)}</span>
              </div>
              <div className="flex-1 text-xs text-muted-foreground truncate">
                {current?.assignment_mode === "follow_admin"
                  ? t("followAdmin")
                  : `${current?.provider ?? "-"} / ${current?.model ?? "-"}`}
              </div>
              <Select value={selectedValue} onValueChange={(v) => handleChange(task.key, v)}>
                <SelectTrigger className={cn("w-64", isDirty && "ring-2 ring-primary/40")}>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value={FOLLOW_ADMIN_VALUE}>{t("followAdmin")}</SelectItem>
                  {taskPresets.map((preset) => (
                    <SelectItem key={preset.id} value={preset.id}>
                      {preset.name} ({PROVIDERS.find((p) => p.key === preset.provider)?.label ?? preset.provider} / {preset.model_name})
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          );
        })}
      </div>
      {error && <p className="px-4 py-2 text-xs text-destructive">{error}</p>}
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

  const groupedTasks = useMemo(() => {
    return GROUPS.map((group) => ({
      ...group,
      tasks: taskTypes.filter((t) => t.group === group.key),
    }));
  }, [taskTypes]);

  return (
    <div className="space-y-3">
      {groupedTasks.map((group) => {
        const isExpanded = expandedGroups.has(group.key);
        return (
          <div key={group.key} className="rounded-2xl border border-border/60 bg-background/80 overflow-hidden">
            <button
              onClick={() => toggleGroup(group.key)}
              className="w-full flex items-center justify-between px-4 py-3 hover:bg-muted/30 transition-colors"
            >
              <div className="flex items-center gap-2">
                <group.icon className="size-5 shrink-0" />
                <span className="text-sm font-medium">
                  {t(`groups.${group.translationKey}`)} ({group.tasks.length})
                </span>
              </div>
              {isExpanded ? <ChevronUp className="size-4" /> : <ChevronDown className="size-4" />}
            </button>
            <AnimatePresence>
              {isExpanded && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: "auto", opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  transition={{ duration: 0.2 }}
                  className="overflow-hidden"
                >
                  <div className="border-t border-border/30 divide-y divide-border/20">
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
              )}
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

  useEffect(() => {
    setSelectedValue(currentValue);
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
      setError(err instanceof ApiError ? err.message : tc("saveFailed"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="px-4 py-3 space-y-2">
      <div className="flex items-center gap-2">
        <task.icon className="size-4 shrink-0" />
        <span className="text-sm font-medium">{t(`taskTypes.${task.translationKey}`)}</span>
      </div>
      <div className="text-xs text-muted-foreground">
        {t("current")}: {current?.assignment_mode === "follow_admin"
          ? t("followAdmin")
          : `${current?.provider ?? "-"} / ${current?.model ?? "-"}`}
      </div>
      <div className="flex gap-2">
        <Select value={selectedValue} onValueChange={setSelectedValue}>
          <SelectTrigger className={cn("flex-1", isDirty && "ring-2 ring-primary/40")}>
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
        <Button size="sm" onClick={handleSave} disabled={saving || !isDirty}>
          {saving ? "..." : tc("save")}
        </Button>
      </div>
      {error && <p className="text-xs text-destructive">{error}</p>}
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
          <div className="rounded-2xl border p-4 space-y-3">
            {Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="flex items-center gap-4">
                <Skeleton className="h-4 w-32" />
                <Skeleton className="h-4 flex-1" />
                <Skeleton className="h-10 w-64" />
              </div>
            ))}
          </div>
        </div>
        <div className="md:hidden space-y-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <div key={i} className="rounded-2xl border p-4">
              <Skeleton className="h-6 w-40 mb-3" />
            </div>
          ))}
        </div>
      </div>
    </SettingsPanelCard>
  );
}
