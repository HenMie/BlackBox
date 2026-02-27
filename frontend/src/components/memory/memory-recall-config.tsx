"use client";

import { useState, useEffect, useCallback } from "react";
import { useTranslations } from "next-intl";
import { api } from "@/lib/api";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { toast } from "sonner";
import { RotateCcw } from "lucide-react";

interface MemoryRecallConfigProps {
  characterId: string;
}

interface RecallConfig {
  vector_top_k: number;
  structured_top_k: number;
  vector_max_distance: number;
  chunk_context_enabled: boolean;
  summary_skip_turns: number;
  summary_load_turns: number;
}

const DEFAULTS: RecallConfig = {
  vector_top_k: 5,
  structured_top_k: 10,
  vector_max_distance: 0.85,
  chunk_context_enabled: true,
  summary_skip_turns: 5,
  summary_load_turns: 20,
};

const CONSTRAINTS = {
  vector_top_k: { min: 1, max: 50 },
  structured_top_k: { min: 1, max: 50 },
  vector_max_distance: { min: 0.1, max: 1.0, step: 0.05 },
  summary_skip_turns: { min: 0, max: 100 },
  summary_load_turns: { min: 1, max: 200 },
} as const;

export function MemoryRecallConfig({ characterId }: MemoryRecallConfigProps) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const [config, setConfig] = useState<RecallConfig>({ ...DEFAULTS });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);

  const loadConfig = useCallback(async () => {
    try {
      setLoading(true);
      const char = await api<{ memory_recall_config: Record<string, unknown> | null }>(
        `/v1/characters/${characterId}`
      );
      const rc = char.memory_recall_config;
      if (rc && typeof rc === "object") {
        setConfig({
          vector_top_k: typeof rc.vector_top_k === "number" ? rc.vector_top_k : DEFAULTS.vector_top_k,
          structured_top_k: typeof rc.structured_top_k === "number" ? rc.structured_top_k : DEFAULTS.structured_top_k,
          vector_max_distance: typeof rc.vector_max_distance === "number" ? rc.vector_max_distance : DEFAULTS.vector_max_distance,
          chunk_context_enabled: typeof rc.chunk_context_enabled === "boolean" ? rc.chunk_context_enabled : DEFAULTS.chunk_context_enabled,
          summary_skip_turns: typeof rc.summary_skip_turns === "number" ? rc.summary_skip_turns : DEFAULTS.summary_skip_turns,
          summary_load_turns: typeof rc.summary_load_turns === "number" ? rc.summary_load_turns : DEFAULTS.summary_load_turns,
        });
      } else {
        setConfig({ ...DEFAULTS });
      }
      setDirty(false);
    } catch {
      setConfig({ ...DEFAULTS });
      setDirty(false);
    } finally {
      setLoading(false);
    }
  }, [characterId]);

  useEffect(() => {
    loadConfig();
  }, [loadConfig]);

  function updateField<K extends keyof RecallConfig>(key: K, value: RecallConfig[K]) {
    setConfig((prev) => ({ ...prev, [key]: value }));
    setDirty(true);
  }

  async function handleSave() {
    setSaving(true);
    try {
      await api(`/v1/characters/${characterId}`, {
        method: "PATCH",
        body: JSON.stringify({ memory_recall_config: config }),
      });
      setDirty(false);
      toast.success(t("recallSaved"));
    } catch {
      toast.error(t("recallSaveFailed"));
    } finally {
      setSaving(false);
    }
  }

  function handleReset() {
    setConfig({ ...DEFAULTS });
    setDirty(true);
  }

  if (loading) {
    return <p className="text-sm text-muted-foreground">{tc("loading")}</p>;
  }

  return (
    <div className="space-y-5">
      <p className="text-xs text-muted-foreground leading-relaxed">
        {t("recallConfigHint")}
      </p>

      <div className="space-y-4">
        <NumberField
          label={t("recallVectorTopK")}
          description={t("recallVectorTopKDesc")}
          value={config.vector_top_k}
          onChange={(v) => updateField("vector_top_k", v)}
          {...CONSTRAINTS.vector_top_k}
        />
        <NumberField
          label={t("recallStructuredTopK")}
          description={t("recallStructuredTopKDesc")}
          value={config.structured_top_k}
          onChange={(v) => updateField("structured_top_k", v)}
          {...CONSTRAINTS.structured_top_k}
        />
        <NumberField
          label={t("recallVectorMaxDistance")}
          description={t("recallVectorMaxDistanceDesc")}
          value={config.vector_max_distance}
          onChange={(v) => updateField("vector_max_distance", v)}
          {...CONSTRAINTS.vector_max_distance}
        />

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
          label={t("recallSummarySkipTurns")}
          description={t("recallSummarySkipTurnsDesc")}
          value={config.summary_skip_turns}
          onChange={(v) => updateField("summary_skip_turns", v)}
          {...CONSTRAINTS.summary_skip_turns}
        />
        <NumberField
          label={t("recallSummaryLoadTurns")}
          description={t("recallSummaryLoadTurnsDesc")}
          value={config.summary_load_turns}
          onChange={(v) => updateField("summary_load_turns", v)}
          {...CONSTRAINTS.summary_load_turns}
        />
      </div>

      <div className="flex items-center gap-2 pt-1">
        <Button
          size="sm"
          onClick={handleSave}
          disabled={saving || !dirty}
          className="cursor-pointer"
        >
          {saving ? tc("saving") : tc("save")}
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={handleReset}
          disabled={saving}
          className="gap-1.5 cursor-pointer"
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
  onChange: (v: number) => void;
  min: number;
  max: number;
  step?: number;
}) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center gap-2 rounded-md border p-3">
      <div className="flex-1 space-y-0.5">
        <Label className="text-sm font-medium">{label}</Label>
        <p className="text-xs text-muted-foreground">{description}</p>
      </div>
      <Input
        type="number"
        className="w-[100px] h-8 text-xs"
        value={value}
        min={min}
        max={max}
        step={step ?? 1}
        onChange={(e) => {
          const v = step !== undefined ? parseFloat(e.target.value) : parseInt(e.target.value);
          if (!isNaN(v) && v >= min && v <= max) onChange(v);
        }}
      />
    </div>
  );
}
