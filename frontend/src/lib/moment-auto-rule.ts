import type { MomentAutoRule } from "@/hooks/use-characters";

const TIME_PATTERN = /^(?:[01]\d|2[0-3]):[0-5]\d$/;

export const DEFAULT_MOMENT_AUTO_RULE: MomentAutoRule = {
  mode: "fixed_time",
  daily_max_posts: 1,
  fixed_time: { time: "20:00" },
  probability: { interval_minutes: 60, probability: 0.3 },
  random_window: { start_time: "09:00", end_time: "22:00", posts_per_day: 1 },
};

function toInt(value: unknown, fallback: number): number {
  const parsed = Number.parseInt(String(value), 10);
  return Number.isNaN(parsed) ? fallback : parsed;
}

function toFloat(value: unknown, fallback: number): number {
  const parsed = Number.parseFloat(String(value));
  return Number.isNaN(parsed) ? fallback : parsed;
}

function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}

function toTime(value: unknown, fallback: string): string {
  const text = String(value ?? "");
  return TIME_PATTERN.test(text) ? text : fallback;
}

export function normalizeMomentAutoRule(raw: unknown): MomentAutoRule {
  const rule = (raw && typeof raw === "object" ? raw : {}) as Record<string, unknown>;
  const fixed = (rule.fixed_time as Record<string, unknown> | undefined) ?? {};
  const probability = (rule.probability as Record<string, unknown> | undefined) ?? {};
  const randomWindow = (rule.random_window as Record<string, unknown> | undefined) ?? {};

  const mode = String(rule.mode ?? DEFAULT_MOMENT_AUTO_RULE.mode);
  const normalizedMode: MomentAutoRule["mode"] =
    mode === "probability" || mode === "random_window" ? mode : "fixed_time";

  const normalized: MomentAutoRule = {
    mode: normalizedMode,
    daily_max_posts: clamp(toInt(rule.daily_max_posts, 1), 1, 5),
    fixed_time: {
      time: toTime(fixed.time, DEFAULT_MOMENT_AUTO_RULE.fixed_time.time),
    },
    probability: {
      interval_minutes: clamp(
        toInt(probability.interval_minutes, DEFAULT_MOMENT_AUTO_RULE.probability.interval_minutes),
        1,
        1440,
      ),
      probability: clamp(
        toFloat(probability.probability, DEFAULT_MOMENT_AUTO_RULE.probability.probability),
        0,
        1,
      ),
    },
    random_window: {
      start_time: toTime(randomWindow.start_time, DEFAULT_MOMENT_AUTO_RULE.random_window.start_time),
      end_time: toTime(randomWindow.end_time, DEFAULT_MOMENT_AUTO_RULE.random_window.end_time),
      posts_per_day: clamp(
        toInt(randomWindow.posts_per_day, DEFAULT_MOMENT_AUTO_RULE.random_window.posts_per_day),
        1,
        5,
      ),
    },
  };

  if (normalized.random_window.posts_per_day > normalized.daily_max_posts) {
    normalized.random_window.posts_per_day = normalized.daily_max_posts;
  }
  return normalized;
}
