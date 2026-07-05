"use client";

import { useId, useState } from "react";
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
  const keyErrorTitleId = useId();
  const keyErrorDetailId = useId();
  const [keyError, setKeyError] = useState<string | null>(null);
  const entries = Object.entries(value);

  function handleKeyChange(oldKey: string, newKey: string) {
    if (
      newKey !== oldKey &&
      Object.prototype.hasOwnProperty.call(value, newKey)
    ) {
      setKeyError(t("duplicatePropertyKey"));
      return;
    }

    const result: Record<string, string> = {};
    for (const [k, v] of Object.entries(value)) {
      if (k === oldKey) {
        result[newKey] = v;
      } else {
        result[k] = v;
      }
    }
    setKeyError(null);
    onChange(result);
  }

  function handleValueChange(key: string, newValue: string) {
    setKeyError(null);
    onChange({ ...value, [key]: newValue });
  }

  function handleRemove(key: string) {
    const rest = Object.fromEntries(
      Object.entries(value).filter(([entryKey]) => entryKey !== key),
    );
    setKeyError(null);
    onChange(rest);
  }

  function handleAdd() {
    let idx = 0;
    let newKey = "";
    do {
      newKey = idx === 0 ? "" : `key_${idx}`;
      idx++;
    } while (newKey in value);
    setKeyError(null);
    onChange({ ...value, [newKey]: "" });
  }

  return (
    <div className="space-y-2">
      {entries.map(([key, val], index) => {
        const fieldLabel = key || index + 1;
        const removeLabel = `${t("removeProperty")} - ${fieldLabel}`;

        return (
          <div key={index} className="flex items-center gap-2">
            <Input
              value={key}
              onChange={(e) => handleKeyChange(key, e.target.value)}
              aria-label={`${t("key")} - ${fieldLabel}`}
              placeholder={t("key")}
              className="flex-1 font-mono text-xs"
              disabled={disabled}
            />
            <Input
              value={val}
              onChange={(e) => handleValueChange(key, e.target.value)}
              aria-label={`${t("value")} - ${fieldLabel}`}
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
              aria-label={removeLabel}
              title={removeLabel}
            >
              <Trash2 className="h-3 w-3 text-destructive" aria-hidden="true" />
            </Button>
          </div>
        );
      })}
      {keyError ? (
        <div
          role="alert"
          aria-labelledby={keyErrorTitleId}
          aria-describedby={keyErrorDetailId}
          className="space-y-0.5 text-xs text-destructive"
        >
          <p id={keyErrorTitleId} className="font-medium">{t("propertyKeyError")}</p>
          <p id={keyErrorDetailId}>{keyError}</p>
        </div>
      ) : null}
      <Button
        type="button"
        variant="outline"
        size="sm"
        onClick={handleAdd}
        disabled={disabled}
        aria-label={t("addProperty")}
        title={t("addProperty")}
      >
        {t("addProperty")}
      </Button>
    </div>
  );
}
