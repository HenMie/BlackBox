export interface ModelPresetPricingValues {
  input: number;
  cacheWrite: number;
  cacheRead: number;
  output: number;
}

export interface ModelPresetPricingItem {
  key: keyof ModelPresetPricingValues;
  value: number;
}

export function normalizePriceInput(value: number | null | undefined): string {
  return String(value ?? 0);
}

export function parsePriceInput(value: string): number | null {
  const normalized = value.trim();
  if (!normalized) {
    return null;
  }

  const parsed = Number(normalized);
  if (!Number.isFinite(parsed) || parsed < 0) {
    return null;
  }

  return parsed;
}

export function formatPricePerMillion(value: number): string {
  const formatted = Number(value)
    .toFixed(6)
    .replace(/0+$/, "")
    .replace(/\.$/, "");
  return formatted || "0";
}

export function createModelPresetPricingValues(
  values: ModelPresetPricingValues,
): ModelPresetPricingValues {
  return {
    input: values.input,
    cacheWrite: values.cacheWrite,
    cacheRead: values.cacheRead,
    output: values.output,
  };
}

export function toModelPresetPricingItems(
  values: ModelPresetPricingValues,
): ModelPresetPricingItem[] {
  return [
    { key: "input", value: values.input },
    { key: "cacheWrite", value: values.cacheWrite },
    { key: "cacheRead", value: values.cacheRead },
    { key: "output", value: values.output },
  ];
}
