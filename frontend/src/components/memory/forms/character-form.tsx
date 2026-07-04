"use client";

import { useId, useState } from "react";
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

export function CharacterForm({ record, onSave, onCancel, saving = false }: MemoryFormProps) {
  const t = useTranslations("memory");
  const nameId = useId();
  const relationshipId = useId();
  const descriptionId = useId();
  const recentDynamicsId = useId();
  const [name, setName] = useState(record?.name ?? "");
  const [relationship, setRelationship] = useState(record?.relationship ?? "");
  const [description, setDescription] = useState(record?.description ?? "");
  const [recentDynamics, setRecentDynamics] = useState(record?.recent_dynamics ?? "");
  const [content, setContent] = useState<Record<string, string>>(
    recordContentToStringMap(record?.content)
  );

  function handleSave() {
    onSave({
      name,
      relationship,
      description,
      recent_dynamics: recentDynamics,
      content: stringMapToContent(content),
    });
  }

  return (
    <MemoryFormBase onSave={handleSave} onCancel={onCancel} saving={saving}>
      <div className="space-y-3">
        <div className="space-y-1.5">
          <Label htmlFor={nameId}>{t("name")} *</Label>
          <Input
            id={nameId}
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor={relationshipId}>{t("relationship")}</Label>
          <Input
            id={relationshipId}
            value={relationship}
            onChange={(e) => setRelationship(e.target.value)}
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
          <Label htmlFor={recentDynamicsId}>{t("recentDynamics")}</Label>
          <Textarea
            id={recentDynamicsId}
            value={recentDynamics}
            onChange={(e) => setRecentDynamics(e.target.value)}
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
