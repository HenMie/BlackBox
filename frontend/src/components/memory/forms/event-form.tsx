"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { Input } from "@/components/ui/input";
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

/** Convert ISO string to datetime-local input value (YYYY-MM-DDThh:mm) */
function toDatetimeLocal(iso: string | null | undefined): string {
  if (!iso) return "";
  return iso.slice(0, 16);
}

export function EventForm({ record, onSave, onCancel, saving = false }: MemoryFormProps) {
  const t = useTranslations("memory");
  const [title, setTitle] = useState(record?.title ?? "");
  const [eventDate, setEventDate] = useState(toDatetimeLocal(record?.event_date));
  const [description, setDescription] = useState(record?.description ?? "");
  const [content, setContent] = useState<Record<string, string>>(
    recordContentToStringMap(record?.content)
  );

  function handleSave() {
    onSave({
      title,
      event_date: eventDate || null,
      description,
      content: stringMapToContent(content),
    });
  }

  return (
    <MemoryFormBase onSave={handleSave} onCancel={onCancel} saving={saving}>
      <div className="space-y-3">
        <div className="space-y-1.5">
          <Label>{t("title")} *</Label>
          <Input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            required
          />
        </div>
        <div className="space-y-1.5">
          <Label>{t("eventDate")}</Label>
          <Input
            type="datetime-local"
            value={eventDate}
            onChange={(e) => setEventDate(e.target.value)}
          />
        </div>
        <div className="space-y-1.5">
          <Label>{t("description")}</Label>
          <Textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            rows={3}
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
