const HEALTHY_RUNTIME_STATUSES = new Set(["healthy", "ok", "ready"]);

export function isHindsightHealthy(
  runtimeStatus: string | null | undefined,
): boolean {
  if (!runtimeStatus) return false;
  return HEALTHY_RUNTIME_STATUSES.has(runtimeStatus.trim().toLowerCase());
}
