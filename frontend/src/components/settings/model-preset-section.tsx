"use client";

import { useCallback, useState } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { CheckCircle, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import {
  useModelPresets,
  validatePreset,
  type ModelPreset,
} from "@/hooks/use-model-presets";

const PRESET_TYPE_LABEL_KEYS: Record<string, string> = {
  text: "typeText",
  embedding: "typeEmbedding",
  image_generation: "typeImageGeneration",
  rerank: "typeRerank",
};

export function ModelPresetSection({
  onPresetsChanged,
}: { onPresetsChanged?: () => void } = {}) {
  const { presets, loading, error, refresh } = useModelPresets();
  const t = useTranslations("modelPresets");

  const handleValidated = useCallback(() => {
    refresh();
    onPresetsChanged?.();
  }, [refresh, onPresetsChanged]);

  if (loading) {
    return <p className="text-sm text-muted-foreground">{t("loading")}</p>;
  }

  return (
    <section className="space-y-4">
      <div className="space-y-1">
        <h2 className="text-lg font-medium">{t("title")}</h2>
        <p className="text-sm text-muted-foreground">{t("readOnlyHint")}</p>
      </div>

      {presets.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("noPresets")}</p>
      ) : (
        <div className="space-y-2">
          {presets.map((preset) => (
            <PresetCard key={preset.id} preset={preset} onValidated={handleValidated} />
          ))}
        </div>
      )}

      {error && <p className="text-xs text-destructive">{error}</p>}
    </section>
  );
}

function PresetCard({
  preset,
  onValidated,
}: {
  preset: ModelPreset;
  onValidated: () => void;
}) {
  const t = useTranslations("modelPresets");
  const [validating, setValidating] = useState(false);

  function formatPrice(value: number) {
    if (!Number.isFinite(value)) return "0";
    return value.toFixed(value >= 1 ? 2 : 4).replace(/\.?0+$/, "");
  }

  async function handleValidate() {
    setValidating(true);

    try {
      const result = await validatePreset(preset.id);
      onValidated();

      if (result.is_valid) {
        toast.success(result.message || t("validateSuccess"));
      } else {
        toast.error(result.message || t("invalid"));
      }
    } catch {
      toast.error(t("validateFailed"));
    } finally {
      setValidating(false);
    }
  }

  return (
    <Card>
      <CardContent className="flex flex-col gap-3 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0 space-y-2">
          <div className="flex min-w-0 flex-wrap items-center gap-2">
            <span className="truncate text-sm font-medium">{preset.name}</span>
            <Badge variant="secondary" className="shrink-0 text-xs">
              {preset.provider}
            </Badge>
            <Badge variant="outline" className="shrink-0 text-xs">
              {t(PRESET_TYPE_LABEL_KEYS[preset.preset_type] ?? "typeText")}
            </Badge>
            <Badge
              variant="outline"
              className={preset.is_valid
                ? "shrink-0 border-green-500/40 text-xs text-green-600 dark:text-green-400"
                : "shrink-0 border-destructive/40 text-xs text-destructive"
              }
            >
              {preset.is_valid ? (
                <CheckCircle className="mr-1 size-3.5" />
              ) : (
                <XCircle className="mr-1 size-3.5" />
              )}
              {preset.is_valid ? t("valid") : t("invalid")}
            </Badge>
          </div>
          <p className="break-all text-xs text-muted-foreground">
            {t("modelName")}: <code>{preset.model_name}</code>
          </p>
          <p className="text-xs text-muted-foreground">
            {t("priceSummary", {
              input: formatPrice(preset.input_price_per_million),
              cached: formatPrice(preset.cached_input_price_per_million),
              output: formatPrice(preset.output_price_per_million),
            })}
          </p>
        </div>

        <Button variant="outline" size="sm" onClick={handleValidate} disabled={validating}>
          {validating ? t("validating") : t("validate")}
        </Button>
      </CardContent>
    </Card>
  );
}
