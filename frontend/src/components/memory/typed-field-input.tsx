"use client";

import { useTranslations } from "next-intl";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type {
  TableSchemeColumnDef,
  TableSchemeColumnUIType,
} from "@/hooks/use-table-scheme";

const CUSTOM_VALUE_TOKEN = "__custom__";
const EMPTY_BOOL_TOKEN = "__empty__";

function pad2(value: number): string {
  return value.toString().padStart(2, "0");
}

function isValidDate(date: Date): boolean {
  return !Number.isNaN(date.getTime());
}

function toLocalDate(date: Date): string {
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`;
}

function toLocalTime(date: Date): string {
  return `${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
}

function toLocalDatetime(date: Date): string {
  return `${toLocalDate(date)}T${toLocalTime(date)}`;
}

function parseMaybeDate(value: string): Date | null {
  const date = new Date(value);
  return isValidDate(date) ? date : null;
}

export function resolveColumnUiType(column: TableSchemeColumnDef): TableSchemeColumnUIType {
  if (column.ui_type) return column.ui_type;
  const typedField = column.typed_field ?? column.key;
  if (typedField === "source_date" || typedField === "event_date") return "datetime";
  // Backward-compat: old built-in schemes may miss ui_type metadata.
  if (column.key === "wake_time") return "datetime";
  if (typedField === "status") return "select";
  if (column.description.length > 50) return "textarea";
  return "text";
}

export function normalizeColumnInputValue(rawValue: unknown, column: TableSchemeColumnDef): string {
  if (rawValue === null || rawValue === undefined) return "";
  const value = typeof rawValue === "string" ? rawValue : String(rawValue);
  const uiType = resolveColumnUiType(column);
  if (value === "") return "";

  if (uiType === "date") {
    if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return value;
    const date = parseMaybeDate(value);
    return date ? toLocalDate(date) : value;
  }
  if (uiType === "time") {
    if (/^\d{2}:\d{2}$/.test(value)) return value;
    const matched = value.match(/T(\d{2}:\d{2})/);
    if (matched) return matched[1];
    const date = parseMaybeDate(value);
    return date ? toLocalTime(date) : value;
  }
  if (uiType === "datetime") {
    if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) return value;
    const date = parseMaybeDate(value);
    return date ? toLocalDatetime(date) : value;
  }
  if (uiType === "boolean") {
    if (value === "true" || value === "false") return value;
    return "";
  }
  return value;
}

export function coerceColumnContentValue(value: string, column: TableSchemeColumnDef): unknown {
  const uiType = resolveColumnUiType(column);
  if (uiType === "number") {
    if (!value.trim()) return "";
    const numeric = Number(value);
    return Number.isFinite(numeric) ? numeric : value;
  }
  if (uiType === "boolean") {
    if (value === "true") return true;
    if (value === "false") return false;
    return "";
  }
  return value;
}

export function coerceTypedFieldValue(value: string, column: TableSchemeColumnDef): unknown {
  if (!value.trim()) return null;
  const uiType = resolveColumnUiType(column);
  if (uiType === "number") {
    const numeric = Number(value);
    return Number.isFinite(numeric) ? numeric : null;
  }
  if (uiType === "boolean") {
    if (value === "true") return true;
    if (value === "false") return false;
    return null;
  }
  return value;
}

function resolveSelectOptions(column: TableSchemeColumnDef): string[] {
  const base = column.ui_options?.length ? column.ui_options : column.examples;
  return Array.from(new Set((base ?? []).map((item) => item.trim()).filter(Boolean)));
}

interface TypedFieldInputProps {
  column: TableSchemeColumnDef;
  value: string;
  onChange: (next: string) => void;
  disabled?: boolean;
  ariaLabel?: string;
}

export function TypedFieldInput({
  column,
  value,
  onChange,
  disabled,
  ariaLabel,
}: TypedFieldInputProps) {
  const t = useTranslations("memory");
  const uiType = resolveColumnUiType(column);
  const options = resolveSelectOptions(column);
  const placeholder = column.ui_placeholder || column.description || column.name;
  const controlLabel = ariaLabel || column.name || placeholder || column.key;
  const customValueLabel = `${controlLabel} ${t("customValue")}`;

  if (uiType === "textarea") {
    return (
      <Textarea
        aria-label={controlLabel}
        title={controlLabel}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        rows={3}
        disabled={disabled}
      />
    );
  }

  if (uiType === "date" || uiType === "time" || uiType === "datetime" || uiType === "number") {
    const inputType = uiType === "datetime" ? "datetime-local" : uiType;
    return (
      <Input
        aria-label={controlLabel}
        title={controlLabel}
        type={inputType}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        disabled={disabled}
      />
    );
  }

  if (uiType === "boolean") {
    return (
      <Select
        value={value ? value : EMPTY_BOOL_TOKEN}
        onValueChange={(next) => onChange(next === EMPTY_BOOL_TOKEN ? "" : next)}
        disabled={disabled}
      >
        <SelectTrigger className="w-full" aria-label={controlLabel} title={controlLabel}>
          <SelectValue placeholder={placeholder || t("customValuePlaceholder")} />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={EMPTY_BOOL_TOKEN}>{t("unsetValue")}</SelectItem>
          <SelectItem value="true">{t("boolTrue")}</SelectItem>
          <SelectItem value="false">{t("boolFalse")}</SelectItem>
        </SelectContent>
      </Select>
    );
  }

  if (uiType === "select") {
    return (
      <div className="space-y-1.5">
        {options.length > 0 && (
          <Select
            value={options.includes(value) ? value : CUSTOM_VALUE_TOKEN}
            onValueChange={(next) => {
              if (next !== CUSTOM_VALUE_TOKEN) onChange(next);
            }}
            disabled={disabled}
          >
            <SelectTrigger className="w-full" aria-label={controlLabel} title={controlLabel}>
              <SelectValue placeholder={placeholder || t("customValuePlaceholder")} />
            </SelectTrigger>
            <SelectContent>
              {options.map((option) => (
                <SelectItem key={option} value={option}>
                  {option}
                </SelectItem>
              ))}
              <SelectItem value={CUSTOM_VALUE_TOKEN}>{t("customValue")}</SelectItem>
            </SelectContent>
          </Select>
        )}
        <Input
          aria-label={customValueLabel}
          title={customValueLabel}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={t("customValuePlaceholder")}
          disabled={disabled}
        />
      </div>
    );
  }

  return (
    <Input
      aria-label={controlLabel}
      title={controlLabel}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      placeholder={placeholder}
      disabled={disabled}
    />
  );
}
