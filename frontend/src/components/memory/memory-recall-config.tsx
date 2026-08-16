"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { Loader2, RotateCcw } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import type { MemoryRecallConfig as RecallConfig } from "@/hooks/use-characters";
import { MemoryInlineError } from "./memory-inline-error";
import { MemoryLoadingStatus } from "./memory-loading-status";

interface MemoryRecallConfigProps {
  characterId: string;
}

const DEFAULTS: RecallConfig = {
  vector_max_distance: 0.85,
  characters_recall_k: 8,
  events_recall_k: 12,
  tasks_recall_k: 8,
  characters_keep_k: 4,
  events_keep_k: 7,
  tasks_keep_k: 4,
  chat_recall_k: 10,
  chat_keep_k: 5,
  chunk_context_enabled: true,
  chunk_context_keep_k: 4,
  recent_summary_skip_turns: 10,
  recent_summary_load_turns: 12,
  recent_summary_keep_k: 6,
};

const CONSTRAINTS = {
  vector_max_distance: { min: 0.1, max: 1.0, step: 0.05 },
  characters_recall_k: { min: 1, max: 50 },
  events_recall_k: { min: 1, max: 50 },
  tasks_recall_k: { min: 1, max: 50 },
  characters_keep_k: { min: 1, max: 50 },
  events_keep_k: { min: 1, max: 50 },
  tasks_keep_k: { min: 1, max: 50 },
  chat_recall_k: { min: 1, max: 50 },
  chat_keep_k: { min: 1, max: 50 },
  chunk_context_keep_k: { min: 1, max: 20 },
  recent_summary_skip_turns: { min: 0, max: 100 },
  recent_summary_load_turns: { min: 1, max: 200 },
  recent_summary_keep_k: { min: 1, max: 50 },
} as const;

function validateConfig(config: RecallConfig, t: ReturnType<typeof useTranslations<"memory">>) {
  if (config.characters_keep_k > config.characters_recall_k) {
    return t("recallCharactersKeepError");
  }
  if (config.events_keep_k > config.events_recall_k) {
    return t("recallEventsKeepError");
  }
  if (config.tasks_keep_k > config.tasks_recall_k) {
    return t("recallTasksKeepError");
  }
  if (config.chat_keep_k > config.chat_recall_k) {
    return t("recallChatKeepError");
  }
  if (config.recent_summary_keep_k > config.recent_summary_load_turns) {
    return t("recallRecentSummaryKeepError");
  }
  return null;
}

function resolveRecallConfigError(error: unknown, fallback: string): string {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

export function MemoryRecallConfig({ characterId }: MemoryRecallConfigProps) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const memoryLoadFailedText = t("memoryLoadFailed");
  const recallSaveFailedText = t("recallSaveFailed");
  const [config, setConfig] = useState<RecallConfig>({ ...DEFAULTS });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [hasLoadedConfig, setHasLoadedConfig] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const characterIdRef = useRef(characterId);
  const loadRequestSeqRef = useRef(0);
  const saveRequestSeqRef = useRef(0);
  const editRevisionRef = useRef(0);
  characterIdRef.current = characterId;

  const error = useMemo(() => validateConfig(config, t), [config, t]);

  const loadConfig = useCallback(async () => {
    const requestCharacterId = characterId;
    const requestSeq = loadRequestSeqRef.current + 1;
    loadRequestSeqRef.current = requestSeq;
    const isCurrentLoadRequest = () => (
      loadRequestSeqRef.current === requestSeq &&
      characterIdRef.current === requestCharacterId
    );

    try {
      setLoading(true);
      setLoadError(null);
      const char = await api<{ memory_recall_config: RecallConfig }>(`/v1/characters/${requestCharacterId}`);
      if (!isCurrentLoadRequest()) return;
      setConfig({ ...DEFAULTS, ...char.memory_recall_config });
      setHasLoadedConfig(true);
      setDirty(false);
      setSaveError(null);
    } catch (error) {
      if (!isCurrentLoadRequest()) return;
      setLoadError(resolveRecallConfigError(error, memoryLoadFailedText));
    } finally {
      if (isCurrentLoadRequest()) {
        setLoading(false);
      }
    }
  }, [characterId, memoryLoadFailedText]);

  useEffect(() => {
    saveRequestSeqRef.current += 1;
    editRevisionRef.current += 1;
    setHasLoadedConfig(false);
    setDirty(false);
    setSaveError(null);
    setSaving(false);
    loadConfig();
  }, [loadConfig]);

  function updateField<K extends keyof RecallConfig>(key: K, value: RecallConfig[K]) {
    editRevisionRef.current += 1;
    setConfig((prev) => ({ ...prev, [key]: value }));
    setDirty(true);
  }

  async function handleSave() {
    if (error) {
      toast.error(error);
      return;
    }
    const requestCharacterId = characterId;
    const requestSeq = saveRequestSeqRef.current + 1;
    const submittedEditRevision = editRevisionRef.current;
    saveRequestSeqRef.current = requestSeq;
    const isCurrentSaveRequest = () => (
      saveRequestSeqRef.current === requestSeq &&
      characterIdRef.current === requestCharacterId
    );

    setSaving(true);
    setSaveError(null);
    try {
      await api(`/v1/characters/${requestCharacterId}`, {
        method: "PATCH",
        body: JSON.stringify({ memory_recall_config: config }),
      });
      if (!isCurrentSaveRequest()) return;
      if (editRevisionRef.current === submittedEditRevision) {
        setDirty(false);
      }
      toast.success(t("recallSaved"));
    } catch (error) {
      if (!isCurrentSaveRequest()) return;
      const detail = resolveRecallConfigError(error, recallSaveFailedText);
      setSaveError(detail);
      toast.error(detail);
    } finally {
      if (isCurrentSaveRequest()) {
        setSaving(false);
      }
    }
  }

  function handleReset() {
    editRevisionRef.current += 1;
    setConfig({ ...DEFAULTS });
    setDirty(true);
  }

  if (loading && !hasLoadedConfig) {
    return <MemoryLoadingStatus>{tc("loading")}</MemoryLoadingStatus>;
  }

  if (!hasLoadedConfig && loadError) {
    return (
      <div className="space-y-3">
        <MemoryInlineError title={t("memoryLoadFailed")} detail={loadError} />
        <Button
          size="sm"
          variant="outline"
          onClick={loadConfig}
          disabled={loading}
          aria-label={t("retryLoad")}
          title={t("retryLoad")}
        >
          {loading ? tc("loading") : t("retryLoad")}
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <p className="text-xs leading-relaxed text-muted-foreground">{t("recallConfigHint")}</p>

      {loadError && (
        <MemoryInlineError title={t("memoryLoadFailed")} detail={loadError} />
      )}
      {saveError && (
        <MemoryInlineError title={t("recallSaveFailed")} detail={saveError} />
      )}

      <div className="space-y-2 rounded-md border p-3">
        <p className="text-sm font-medium">{t("recallSectionStructured")}</p>
        <NumberField
          label={t("recallCharactersRecall")}
          description={t("recallCharactersRecallDesc")}
          value={config.characters_recall_k}
          onChange={(value) => updateField("characters_recall_k", value)}
          {...CONSTRAINTS.characters_recall_k}
        />
        <NumberField
          label={t("recallCharactersKeep")}
          description={t("recallCharactersKeepDesc")}
          value={config.characters_keep_k}
          onChange={(value) => updateField("characters_keep_k", value)}
          {...CONSTRAINTS.characters_keep_k}
        />
        <NumberField
          label={t("recallEventsRecall")}
          description={t("recallEventsRecallDesc")}
          value={config.events_recall_k}
          onChange={(value) => updateField("events_recall_k", value)}
          {...CONSTRAINTS.events_recall_k}
        />
        <NumberField
          label={t("recallEventsKeep")}
          description={t("recallEventsKeepDesc")}
          value={config.events_keep_k}
          onChange={(value) => updateField("events_keep_k", value)}
          {...CONSTRAINTS.events_keep_k}
        />
        <NumberField
          label={t("recallTasksRecall")}
          description={t("recallTasksRecallDesc")}
          value={config.tasks_recall_k}
          onChange={(value) => updateField("tasks_recall_k", value)}
          {...CONSTRAINTS.tasks_recall_k}
        />
        <NumberField
          label={t("recallTasksKeep")}
          description={t("recallTasksKeepDesc")}
          value={config.tasks_keep_k}
          onChange={(value) => updateField("tasks_keep_k", value)}
          {...CONSTRAINTS.tasks_keep_k}
        />
      </div>

      <div className="space-y-2 rounded-md border p-3">
        <p className="text-sm font-medium">{t("recallSectionChat")}</p>
        <NumberField
          label={t("recallChatRecall")}
          description={t("recallChatRecallDesc")}
          value={config.chat_recall_k}
          onChange={(value) => updateField("chat_recall_k", value)}
          {...CONSTRAINTS.chat_recall_k}
        />
        <NumberField
          label={t("recallChatKeep")}
          description={t("recallChatKeepDesc")}
          value={config.chat_keep_k}
          onChange={(value) => updateField("chat_keep_k", value)}
          {...CONSTRAINTS.chat_keep_k}
        />
        <NumberField
          label={t("recallVectorMaxDistance")}
          description={t("recallVectorMaxDistanceDesc")}
          value={config.vector_max_distance}
          onChange={(value) => updateField("vector_max_distance", value)}
          {...CONSTRAINTS.vector_max_distance}
        />
      </div>

      <div className="space-y-2 rounded-md border p-3">
        <p className="text-sm font-medium">{t("recallSectionSummary")}</p>
        <div className="flex items-center justify-between rounded-md border p-3">
          <div className="space-y-0.5">
            <Label className="text-sm font-medium">{t("recallChunkContextEnabled")}</Label>
            <p className="text-xs text-muted-foreground">{t("recallChunkContextEnabledDesc")}</p>
          </div>
          <Switch
            checked={config.chunk_context_enabled}
            onCheckedChange={(checked: boolean) => updateField("chunk_context_enabled", checked)}
          />
        </div>
        <NumberField
          label={t("recallChunkContextKeep")}
          description={t("recallChunkContextKeepDesc")}
          value={config.chunk_context_keep_k}
          onChange={(value) => updateField("chunk_context_keep_k", value)}
          {...CONSTRAINTS.chunk_context_keep_k}
        />
        <NumberField
          label={t("recallRecentSummarySkipTurns")}
          description={t("recallRecentSummarySkipTurnsDesc")}
          value={config.recent_summary_skip_turns}
          onChange={(value) => updateField("recent_summary_skip_turns", value)}
          {...CONSTRAINTS.recent_summary_skip_turns}
        />
        <NumberField
          label={t("recallRecentSummaryLoadTurns")}
          description={t("recallRecentSummaryLoadTurnsDesc")}
          value={config.recent_summary_load_turns}
          onChange={(value) => updateField("recent_summary_load_turns", value)}
          {...CONSTRAINTS.recent_summary_load_turns}
        />
        <NumberField
          label={t("recallRecentSummaryKeep")}
          description={t("recallRecentSummaryKeepDesc")}
          value={config.recent_summary_keep_k}
          onChange={(value) => updateField("recent_summary_keep_k", value)}
          {...CONSTRAINTS.recent_summary_keep_k}
        />
      </div>

      {error ? (
        <MemoryInlineError
          title={t("recallValidationFailed")}
          detail={error}
          className="border-transparent bg-transparent p-0 text-xs"
        />
      ) : null}

      <div className="flex items-center gap-2 pt-1">
        <Button
          size="sm"
          onClick={handleSave}
          disabled={saving || !dirty || Boolean(error) || !hasLoadedConfig}
          aria-busy={saving ? "true" : undefined}
          aria-live={saving ? "polite" : undefined}
          aria-atomic={saving ? "true" : undefined}
          className="cursor-pointer gap-1.5"
        >
          {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
          {saving ? tc("saving") : tc("save")}
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={handleReset}
          disabled={saving}
          className="cursor-pointer gap-1.5"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          {t("recallResetDefaults")}
        </Button>
      </div>
    </div>
  );
}

function NumberField({
  label,
  description,
  value,
  onChange,
  min,
  max,
  step,
}: {
  label: string;
  description: string;
  value: number;
  onChange: (value: number) => void;
  min: number;
  max: number;
  step?: number;
}) {
  return (
    <div className="flex flex-col gap-2 rounded-md border p-3 sm:flex-row sm:items-center">
      <div className="flex-1 space-y-0.5">
        <Label className="text-sm font-medium">{label}</Label>
        <p className="text-xs text-muted-foreground">{description}</p>
      </div>
      <Input
        type="number"
        className="h-8 w-[110px] text-xs"
        value={value}
        aria-label={label}
        min={min}
        max={max}
        step={step ?? 1}
        onChange={(event) => {
          const nextValue = step !== undefined
            ? Number.parseFloat(event.target.value)
            : Number.parseInt(event.target.value, 10);
          if (!Number.isNaN(nextValue) && nextValue >= min && nextValue <= max) {
            onChange(nextValue);
          }
        }}
      />
    </div>
  );
}
