import type { DiaryAutoRule } from "@/hooks/use-characters";

const TIME_PATTERN = /^(?:[01]\d|2[0-3]):[0-5]\d$/;

export const DEFAULT_DIARY_AUTO_RULE: DiaryAutoRule = {
  time: "23:00",
};

export function normalizeDiaryAutoRule(raw: unknown): DiaryAutoRule {
  const rule = (raw && typeof raw === "object" ? raw : {}) as Record<string, unknown>;
  const text = String(rule.time ?? DEFAULT_DIARY_AUTO_RULE.time);
  return {
    time: TIME_PATTERN.test(text) ? text : DEFAULT_DIARY_AUTO_RULE.time,
  };
}
