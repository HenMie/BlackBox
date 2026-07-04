"use client";

import { CircleHelp } from "lucide-react";
import { useTranslations } from "next-intl";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ModelPresetPricingSummary } from "@/components/model-preset-pricing-summary";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import type { ModelPreset } from "@/hooks/use-model-presets";

type PriceFieldKey =
  | "inputPrice"
  | "cacheWriteInputPrice"
  | "cacheReadInputPrice"
  | "outputPrice";

const PRICE_FIELD_CONFIG: Array<{
  key: PriceFieldKey;
  helpKey?: string;
}> = [
  { key: "inputPrice" },
  { key: "cacheWriteInputPrice", helpKey: "cacheWriteInputPriceHelp" },
  { key: "cacheReadInputPrice", helpKey: "cacheReadInputPriceHelp" },
  { key: "outputPrice" },
];

function PriceFieldLabel({ label, help }: { label: string; help?: string }) {
  if (!help) {
    return <Label className="text-xs">{label}</Label>;
  }

  return (
    <div className="flex items-center gap-1">
      <Label className="text-xs">{label}</Label>
      <TooltipProvider>
        <Tooltip>
          <TooltipTrigger asChild>
            <button
              type="button"
              className="text-muted-foreground"
              aria-label={help}
              title={help}
            >
              <CircleHelp className="size-3.5" />
            </button>
          </TooltipTrigger>
          <TooltipContent side="top" className="max-w-xs">
            {help}
          </TooltipContent>
        </Tooltip>
      </TooltipProvider>
    </div>
  );
}

interface ModelPresetPricingEditorProps {
  values: Record<PriceFieldKey, string>;
  onChange: (key: PriceFieldKey, value: string) => void;
  previewPreset: Pick<
    ModelPreset,
    | "input_price_per_million"
    | "cache_write_input_price_per_million"
    | "cache_read_input_price_per_million"
    | "output_price_per_million"
  >;
}

export function ModelPresetPricingEditor({
  values,
  onChange,
  previewPreset,
}: ModelPresetPricingEditorProps) {
  const t = useTranslations("admin.modelPresets");

  return (
    <div className="space-y-3 rounded-lg border border-border/60 bg-muted/20 p-3">
      <div className="space-y-1">
        <p className="text-sm font-medium">{t("pricingTitle")}</p>
        <p className="text-xs text-muted-foreground">{t("priceHint")}</p>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {PRICE_FIELD_CONFIG.map((field) => (
          <div key={field.key} className="space-y-1">
            <PriceFieldLabel
              label={t(field.key)}
              help={field.helpKey ? t(field.helpKey) : undefined}
            />
            <Input
              type="number"
              min="0"
              step="0.000001"
              value={values[field.key]}
              onChange={(e) => onChange(field.key, e.target.value)}
              aria-label={t(field.key)}
            />
          </div>
        ))}
      </div>

      <ModelPresetPricingSummary preset={previewPreset} />
    </div>
  );
}
