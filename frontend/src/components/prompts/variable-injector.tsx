"use client";

import { useTranslations } from "next-intl";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

const VARIABLE_NAMESPACES = [
  { ns: "system", keys: ["date", "time", "timezone", "language"] },
  { ns: "user", keys: ["name", "display_name"] },
  { ns: "chat", keys: ["history_summary", "recent_messages"] },
  { ns: "memory", keys: ["world_anchor", "mental_state", "characters", "tasks", "chat_summaries", "events"] },
  { ns: "rag", keys: ["context", "relevance_score"] },
  { ns: "api", keys: ["model", "provider"] },
  { ns: "custom", keys: [] },
];

function VariableInjector({ onInsert }: { onInsert: (variable: string) => void }) {
  const t = useTranslations("prompts.editor");
  return (
    <Select onValueChange={(v) => onInsert(v)}>
      <SelectTrigger className="h-6 w-[160px] text-xs">
        <SelectValue placeholder={t("insertVariable")} />
      </SelectTrigger>
      <SelectContent>
        {VARIABLE_NAMESPACES.map((ns) =>
          ns.keys.map((key) => (
            <SelectItem key={`${ns.ns}.${key}`} value={`${ns.ns}.${key}`}>
              {`{{${ns.ns}.${key}}}`}
            </SelectItem>
          ))
        )}
      </SelectContent>
    </Select>
  );
}

export { VariableInjector, VARIABLE_NAMESPACES };
