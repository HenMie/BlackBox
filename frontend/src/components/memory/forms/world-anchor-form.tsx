"use client";

import { useId, useState } from "react";
import { useTranslations } from "next-intl";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { MemoryFormBase } from "../memory-form-base";
import { JsonFieldEditor } from "../json-field-editor";
import type { MemoryFormProps } from "./index";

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

export function WorldAnchorForm({ record, onSave, onCancel, saving = false }: MemoryFormProps) {
  const t = useTranslations("memory");
  const recentLifeTrackId = useId();
  const [recentLifeTrack, setRecentLifeTrack] = useState(record?.recent_life_track ?? "");
  const [content, setContent] = useState<Record<string, string>>(
    recordContentToStringMap(record?.content)
  );

  function handleSave() {
    onSave({
      recent_life_track: recentLifeTrack,
      content: stringMapToContent(content),
    });
  }

  return (
    <MemoryFormBase onSave={handleSave} onCancel={onCancel} saving={saving}>
      <div className="space-y-3">
        <div className="space-y-1.5">
          <Label htmlFor={recentLifeTrackId}>{t("recentLifeTrack")}</Label>
          <Textarea
            id={recentLifeTrackId}
            value={recentLifeTrack}
            onChange={(e) => setRecentLifeTrack(e.target.value)}
            rows={4}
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
