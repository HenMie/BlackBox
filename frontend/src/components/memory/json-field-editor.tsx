"use client";

import { useTranslations } from "next-intl";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Trash2 } from "lucide-react";

interface JsonFieldEditorProps {
  value: Record<string, string>;
  onChange: (val: Record<string, string>) => void;
  disabled?: boolean;
}

export function JsonFieldEditor({ value, onChange, disabled }: JsonFieldEditorProps) {
  const t = useTranslations("memory");
  const entries = Object.entries(value);

  function handleKeyChange(oldKey: string, newKey: string) {
    const result: Record<string, string> = {};
    for (const [k, v] of Object.entries(value)) {
      if (k === oldKey) {
        result[newKey] = v;
      } else {
        result[k] = v;
      }
    }
    onChange(result);
  }

  function handleValueChange(key: string, newValue: string) {
    onChange({ ...value, [key]: newValue });
  }

  function handleRemove(key: string) {
    const rest = { ...value };
    delete rest[key];
    onChange(rest);
  }

  function handleAdd() {
    // Find a unique key name
    let idx = 0;
    let newKey = "";
    do {
      newKey = idx === 0 ? "" : `key_${idx}`;
      idx++;
    } while (newKey in value);
    onChange({ ...value, [newKey]: "" });
  }

  return (
    <div className="space-y-2">
      {entries.map(([key, val], index) => (
        <div key={index} className="flex items-center gap-2">
          <Input
            value={key}
            onChange={(e) => handleKeyChange(key, e.target.value)}
            placeholder={t("key")}
            className="flex-1 font-mono text-xs"
            disabled={disabled}
          />
          <Input
            value={val}
            onChange={(e) => handleValueChange(key, e.target.value)}
            placeholder={t("value")}
            className="flex-1 font-mono text-xs"
            disabled={disabled}
          />
          <Button
            type="button"
            variant="ghost"
            size="icon-xs"
            onClick={() => handleRemove(key)}
            disabled={disabled}
            aria-label={t("removeProperty")}
          >
            <Trash2 className="h-3 w-3 text-destructive" />
          </Button>
        </div>
      ))}
      <Button
        type="button"
        variant="outline"
        size="sm"
        onClick={handleAdd}
        disabled={disabled}
      >
        {t("addProperty")}
      </Button>
    </div>
  );
}
