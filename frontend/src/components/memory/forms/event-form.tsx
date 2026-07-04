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

export function EventForm({ record, onSave, onCancel, saving = false }: MemoryFormProps) {
  const t = useTranslations("memory");
  const titleId = useId();
  const eventDateId = useId();
  const descriptionId = useId();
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
          <Label htmlFor={titleId}>{t("title")} *</Label>
          <Input
            id={titleId}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            required
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor={eventDateId}>{t("eventDate")}</Label>
          <Input
            id={eventDateId}
            type="datetime-local"
            value={eventDate}
            onChange={(e) => setEventDate(e.target.value)}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor={descriptionId}>{t("description")}</Label>
          <Textarea
            id={descriptionId}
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
