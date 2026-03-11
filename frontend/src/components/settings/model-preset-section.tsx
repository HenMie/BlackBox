"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { CheckCircle, XCircle } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useModelPresets, validatePreset } from "@/hooks/use-model-presets";
import { ModelPresetPricingSummary } from "@/components/model-preset-pricing-summary";

const PRESET_TYPE_LABEL_KEYS: Record<string, string> = {
  text: "typeText",
  embedding: "typeEmbedding",
  image_generation: "typeImageGeneration",
  rerank: "typeRerank",
};

interface ModelPresetSectionProps {
  onPresetsChanged?: () => void;
}

export function ModelPresetSection({ onPresetsChanged }: ModelPresetSectionProps) {
  const t = useTranslations("modelPresets");
  const { presets, loading, error, refresh } = useModelPresets();
  const [validatingId, setValidatingId] = useState<string | null>(null);

  async function handleValidate(id: string) {
    setValidatingId(id);
    try {
      await validatePreset(id);
      await refresh();
      onPresetsChanged?.();
    } finally {
      setValidatingId(null);
    }
  }

  if (loading) {
    return <p className="text-sm text-muted-foreground">{t("loading")}</p>;
  }

  if (error) {
    return <p className="text-sm text-destructive">{error}</p>;
  }

  if (presets.length === 0) {
    return <p className="text-sm text-muted-foreground">{t("noPresets")}</p>;
  }

  return (
    <div className="space-y-3">
      <p className="text-xs text-muted-foreground">{t("readOnlyHint")}</p>
      {presets.map((preset) => (
        <Card key={preset.id}>
          <CardContent className="flex flex-col gap-3 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0 space-y-3">
              <div className="flex flex-wrap items-center gap-2">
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
              <ModelPresetPricingSummary preset={preset} />
            </div>

            <Button variant="outline" size="sm" onClick={() => handleValidate(preset.id)} disabled={validatingId === preset.id}>
              {validatingId === preset.id ? t("validating") : t("validate")}
            </Button>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
