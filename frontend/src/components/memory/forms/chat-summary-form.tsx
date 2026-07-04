"use client";

import { useId, useState } from "react";
import { useTranslations } from "next-intl";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { MemoryFormBase } from "../memory-form-base";
import { JsonFieldEditor } from "../json-field-editor";
import type { MemoryFormProps } from "./index";
import { toDatetimeLocal } from "./datetime-utils";

function recordContentToStringMap(
  content: Record<string, unknown> | null | undefined
): Record<string, string> {
  if (!content) return {};
  const result: Record<string, string> = {};
  for (const [k, v] of Object.entries(content)) {
    result[k] = typeof v === "string" ? v : JSON.stringify(v);
  }
  return result;
}

function stringMapToContent(map: Record<string, string>): Record<string, unknown> {
  const result: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(map)) {
    try {
      result[k] = JSON.parse(v);
    } catch {
      result[k] = v;
    }
  }
  return result;
}

export function ChatSummaryForm({ record, onSave, onCancel, saving = false }: MemoryFormProps) {
  const t = useTranslations("memory");
  const summaryId = useId();
  const sourceDateId = useId();
  const [summary, setSummary] = useState(record?.summary ?? "");
  const [sourceDate, setSourceDate] = useState(toDatetimeLocal(record?.source_date));
  const [content, setContent] = useState<Record<string, string>>(
    recordContentToStringMap(record?.content)
  );

  function handleSave() {
    onSave({
      summary,
      source_date: sourceDate || null,
      content: stringMapToContent(content),
    });
  }

  return (
    <MemoryFormBase onSave={handleSave} onCancel={onCancel} saving={saving}>
      <div className="space-y-3">
        <div className="space-y-1.5">
          <Label htmlFor={summaryId}>{t("summary")} *</Label>
          <Textarea
            id={summaryId}
            value={summary}
            onChange={(e) => setSummary(e.target.value)}
            rows={4}
            required
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor={sourceDateId}>{t("sourceDate")}</Label>
          <Input
            id={sourceDateId}
            type="datetime-local"
            value={sourceDate}
            onChange={(e) => setSourceDate(e.target.value)}
          />
        </div>
        <div className="space-y-1.5">
          <Label>{t("content")}</Label>
          <JsonFieldEditor value={content} onChange={setContent} />
        </div>
      </div>
    </MemoryFormBase>
  );
}
