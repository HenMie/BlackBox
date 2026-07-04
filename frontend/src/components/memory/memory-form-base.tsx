"use client";

import { type ReactNode } from "react";
import { useTranslations } from "next-intl";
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
  const tc = useTranslations("common");

  return (
    <div className="space-y-4">
      {children}
      {error && (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      )}
      <div className="flex items-center gap-2 pt-2">
        <Button type="button" size="sm" onClick={onSave} disabled={saving}>
          {saving ? tc("saving") : tc("save")}
        </Button>
        {onCancel && (
          <Button type="button" size="sm" variant="outline" onClick={onCancel} disabled={saving}>
            {tc("cancel")}
          </Button>
        )}
      </div>
    </div>
  );
}
