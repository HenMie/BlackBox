"use client";

import { useEffect, useId, useState } from "react";
import { useTranslations } from "next-intl";
import { Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  createPromptScheme,
  usePromptSchemes,
} from "@/hooks/use-prompt-schemes";
import { createTemplate } from "@/hooks/use-prompts";
import { ApiError } from "@/lib/api";

interface PromptSchemeSelectorProps {
  scope: "chat" | "diary" | "moment";
  value: string | null;
  onChange: (id: string | null) => void;
  label: string;
  required?: boolean;
}

const NONE_VALUE = "__none__";

function resolveSchemeSelectorError(error: unknown, fallback: string) {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message;
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

export function PromptSchemeSelector({
  scope,
  value,
  onChange,
  label,
  required = false,
}: PromptSchemeSelectorProps) {
  const t = useTranslations("character");
  const tc = useTranslations("common");
  const selectLabelId = useId();
  const createSchemeNameId = useId();
  const { schemes, loading, error, refresh } = usePromptSchemes(scope);
  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  // Auto-select default scheme when required and no value selected
  useEffect(() => {
    if (!required || value || loading || schemes.length === 0) return;
    const defaultScheme = schemes.find((s) => s.is_default);
    if (defaultScheme) {
      onChange(defaultScheme.id);
    } else {
      onChange(schemes[0].id);
    }
  }, [required, value, loading, schemes, onChange]);

  const handleValueChange = (val: string) => {
    if (val === NONE_VALUE) {
      if (!required) onChange(null);
    } else {
      onChange(val);
    }
  };

  const handleCreate = async () => {
    if (!newName.trim()) return;
    setCreating(true);
    setCreateError(null);
    try {
      const template = await createTemplate({
        name: newName.trim(),
        scope,
      });
      const scheme = await createPromptScheme({
        name: newName.trim(),
        scope,
        template_id: template.id,
      });
      await refresh();
      onChange(scheme.id);
      setCreateOpen(false);
      setNewName("");
    } catch (error) {
      setCreateError(resolveSchemeSelectorError(error, t("createSchemeFailed")));
    } finally {
      setCreating(false);
    }
  };

  const handleCreateOpenChange = (open: boolean) => {
    if (!open) {
      setCreateError(null);
    }
    setCreateOpen(open);
  };

  return (
    <div className="space-y-2">
      <Label id={selectLabelId} className="text-sm font-medium">{label}</Label>
      <div className="flex items-center gap-2">
        <Select
          value={value ?? NONE_VALUE}
          onValueChange={handleValueChange}
          disabled={loading}
        >
          <SelectTrigger className="flex-1" aria-labelledby={selectLabelId}>
            <SelectValue placeholder={t("selectScheme")} />
          </SelectTrigger>
          <SelectContent>
            {!required && (
              <SelectItem value={NONE_VALUE}>
                {t("noScheme")}
              </SelectItem>
            )}
            {schemes.map((scheme) => (
              <SelectItem key={scheme.id} value={scheme.id}>
                {scheme.name}
                {scheme.bound_character_count > 0 && (
                  <span className="ml-2 text-xs text-muted-foreground">
                    ({scheme.bound_character_count})
                  </span>
                )}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Button
          type="button"
          variant="outline"
          size="icon"
          onClick={() => handleCreateOpenChange(true)}
          className="shrink-0"
          aria-label={t("createScheme")}
          title={t("createScheme")}
        >
          <Plus className="size-4" />
        </Button>
      </div>
      {error ? (
        <div role="alert" className="space-y-2 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive">
          <p className="font-medium">{error}</p>
          <p className="text-muted-foreground">{t("schemeLoadFailed")}</p>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="h-8 rounded-lg bg-background/80 text-xs"
            onClick={() => void refresh()}
          >
            {t("retryLoad")}
          </Button>
        </div>
      ) : null}

      {/* Create new scheme dialog */}
      <Dialog open={createOpen} onOpenChange={handleCreateOpenChange}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t("schemeCreateTitle")}</DialogTitle>
            <DialogDescription>{t("schemeCreateDesc")}</DialogDescription>
          </DialogHeader>
          <div className="space-y-3 py-2">
            {createError ? (
              <p role="alert" className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {createError}
              </p>
            ) : null}
            <div className="space-y-1">
              <Label htmlFor={createSchemeNameId}>{t("schemeName")}</Label>
              <Input
                id={createSchemeNameId}
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder={t("schemeNamePlaceholder")}
                onKeyDown={(e) => {
                  if (e.key === "Enter") handleCreate();
                }}
              />
            </div>
          </div>
          <DialogFooter>
            <Button
              onClick={handleCreate}
              disabled={creating || !newName.trim()}
              aria-busy={creating}
            >
              {creating ? tc("creating") : t("createScheme")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
