"use client";

import { useTranslations } from "next-intl";
import type { ModelPreset } from "@/hooks/use-model-presets";
import {
  createModelPresetPricingValues,
  formatPricePerMillion,
  toModelPresetPricingItems,
} from "@/lib/model-preset-pricing";
import { cn } from "@/lib/utils";

interface ModelPresetPricingSummaryProps {
  preset: Pick<
    ModelPreset,
    | "input_price_per_million"
    | "cache_write_input_price_per_million"
    | "cache_read_input_price_per_million"
    | "output_price_per_million"
  >;
  className?: string;
}

const PRICE_LABEL_KEYS = {
  input: "inputPrice",
  cacheWrite: "cacheWriteInputPrice",
  cacheRead: "cacheReadInputPrice",
  output: "outputPrice",
} as const;

export function ModelPresetPricingSummary({
  preset,
  className,
}: ModelPresetPricingSummaryProps) {
  const t = useTranslations("modelPresets");
  const values = createModelPresetPricingValues({
    input: preset.input_price_per_million,
    cacheWrite: preset.cache_write_input_price_per_million,
    cacheRead: preset.cache_read_input_price_per_million,
    output: preset.output_price_per_million,
  });
  const items = toModelPresetPricingItems(values);

  return (
    <div className={cn("grid gap-2 sm:grid-cols-2 xl:grid-cols-4", className)}>
      {items.map((item) => (
        <div
          key={item.key}
          className="rounded-md border border-border/60 bg-background/40 px-3 py-2"
        >
          <p className="text-[11px] text-muted-foreground">
            {t(PRICE_LABEL_KEYS[item.key])}
          </p>
          <p className="mt-1 font-mono text-sm font-medium">
            {formatPricePerMillion(item.value)}
            <span className="ml-1 text-[11px] text-muted-foreground">USD / 1M</span>
          </p>
        </div>
      ))}
    </div>
  );
}
