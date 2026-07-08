"use client";

import { type ReactNode, useId } from "react";
import { useTranslations } from "next-intl";
import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";

interface MemoryFormBaseProps {
  children: ReactNode;
  onSave: () => void;
  onCancel?: () => void;
  saving: boolean;
  error?: string;
}

export function MemoryFormBase({
  children,
  onSave,
  onCancel,
  saving,
  error,
}: MemoryFormBaseProps) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const errorTitleId = useId();
  const errorDetailId = useId();
  const saveLabel = saving ? tc("saving") : tc("save");
  const cancelLabel = tc("cancel");

  return (
    <div className="space-y-4">
      {children}
      {error && (
        <div
          role="alert"
          aria-labelledby={errorTitleId}
          aria-describedby={errorDetailId}
          className="space-y-0.5 text-xs text-destructive"
        >
          <p id={errorTitleId} className="font-medium">{t("memorySaveFailed")}</p>
          <p id={errorDetailId}>{error}</p>
        </div>
      )}
      <div className="flex items-center gap-2 pt-2">
        <Button
          type="button"
          size="sm"
          onClick={onSave}
          disabled={saving}
          aria-label={saveLabel}
          aria-busy={saving ? "true" : undefined}
          aria-live={saving ? "polite" : undefined}
          aria-atomic={saving ? "true" : undefined}
          title={saveLabel}
          className="gap-1.5"
        >
          {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
          {saveLabel}
        </Button>
        {onCancel && (
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={onCancel}
            disabled={saving}
            aria-label={cancelLabel}
            title={cancelLabel}
          >
            {cancelLabel}
          </Button>
        )}
      </div>
    </div>
  );
}
