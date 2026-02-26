export function safeFromHref(raw: string | null): string {
  if (!raw || !raw.startsWith("/") || raw.startsWith("//")) return "/settings";

  const origin =
    typeof window !== "undefined" && window.location?.origin
      ? window.location.origin
      : "http://localhost";

  try {
    const url = new URL(raw, origin);
    if (url.origin !== origin) return "/settings";
    return url.pathname + url.search;
  } catch {
    return "/settings";
  }
}

export function resolvePromptBackAction(historyLength: number): "back" | "replace" {
  return historyLength > 1 ? "back" : "replace";
}
