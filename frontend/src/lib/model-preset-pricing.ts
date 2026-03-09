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
