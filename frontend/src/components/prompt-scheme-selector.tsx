"use client";

import { useEffect, useId, useRef, useState } from "react";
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
type PromptScope = PromptSchemeSelectorProps["scope"];

interface ScopedNameState {
  scope: PromptScope;
  value: string;
}

interface ScopedCreateError {
  readonly scope: PromptScope;
  readonly title: string;
  readonly message: string;
}

interface CreateRequestState {
  scope: PromptScope;
  requestSeq: number;
}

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
  const tCommon = useTranslations("common");
  const selectLabelId = useId();
  const createSchemeNameId = useId();
  const loadErrorTitleId = useId();
  const loadErrorDetailId = useId();
  const createErrorTitleId = useId();
  const createErrorDetailId = useId();
  const { schemes, loading, error, refresh } = usePromptSchemes(scope);
  const scopeRef = useRef(scope);
  const createRequestSeqRef = useRef(0);
  const activeCreateRequestRef = useRef<CreateRequestState | null>(null);
  const [createOpenScope, setCreateOpenScope] = useState<PromptScope | null>(null);
  const [newNameState, setNewNameState] = useState<ScopedNameState>({
    scope,
    value: "",
  });
  const [creatingState, setCreatingState] = useState<CreateRequestState | null>(null);
  const [createErrorState, setCreateErrorState] = useState<ScopedCreateError | null>(null);
  scopeRef.current = scope;

  const createOpen = createOpenScope === scope;
  const newName = newNameState.scope === scope ? newNameState.value : "";
  const creating = creatingState?.scope === scope;
  const createError =
    createErrorState?.scope === scope ? createErrorState : null;
  const createSchemeSubmitLabel = creating
    ? t("creatingScheme")
    : t("createScheme");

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
    const requestName = newName.trim();
    if (!requestName || activeCreateRequestRef.current?.scope === scope) return;

    const requestScope = scope;
    const requestSeq = createRequestSeqRef.current + 1;
    const requestState = { scope: requestScope, requestSeq };
    createRequestSeqRef.current = requestSeq;
    activeCreateRequestRef.current = requestState;
    setCreatingState(requestState);
    setCreateErrorState((current) =>
      current?.scope === requestScope ? null : current,
    );

    const isCurrentRequest = () =>
      activeCreateRequestRef.current?.requestSeq === requestSeq &&
      activeCreateRequestRef.current.scope === requestScope &&
      scopeRef.current === requestScope;

    try {
      const template = await createTemplate({
        name: requestName,
        scope: requestScope,
      });
      if (!isCurrentRequest()) return;

      const scheme = await createPromptScheme({
        name: requestName,
        scope: requestScope,
        template_id: template.id,
      });
      if (!isCurrentRequest()) return;

      await refresh();
      if (!isCurrentRequest()) return;

      onChange(scheme.id);
      setCreateOpenScope((current) =>
        current === requestScope ? null : current,
      );
      setNewNameState((current) =>
        current.scope === requestScope ? { scope: requestScope, value: "" } : current,
      );
    } catch (error) {
      if (!isCurrentRequest()) return;
      const fallback = t("createSchemeFailed");
      setCreateErrorState({
        scope: requestScope,
        title: fallback,
        message: resolveSchemeSelectorError(error, fallback),
      });
    } finally {
      setCreatingState((current) =>
        current?.requestSeq === requestSeq && current.scope === requestScope
          ? null
          : current,
      );
      if (
        activeCreateRequestRef.current?.requestSeq === requestSeq &&
        activeCreateRequestRef.current.scope === requestScope
      ) {
        activeCreateRequestRef.current = null;
      }
    }
  };

  const handleCreateOpenChange = (open: boolean) => {
    if (!open && activeCreateRequestRef.current?.scope === scope) return;
    if (!open) {
      activeCreateRequestRef.current = null;
      setCreatingState((current) =>
        current?.scope === scope ? null : current,
      );
      setNewNameState((current) =>
        current.scope === scope ? { scope, value: "" } : current,
      );
    }
    setCreateErrorState((current) =>
      current?.scope === scope ? null : current,
    );
    setCreateOpenScope(open ? scope : null);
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
        <div
          role="alert"
          aria-labelledby={loadErrorTitleId}
          aria-describedby={loadErrorDetailId}
          className="space-y-2 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
        >
          <p id={loadErrorDetailId} className="font-medium">{error}</p>
          <p id={loadErrorTitleId} className="text-muted-foreground">{t("schemeLoadFailed")}</p>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="h-8 rounded-lg bg-background/80 text-xs"
            title={t("retryLoad")}
            onClick={() => void refresh()}
          >
            {t("retryLoad")}
          </Button>
        </div>
      ) : null}

      {/* Create new scheme dialog */}
      <Dialog open={createOpen} onOpenChange={handleCreateOpenChange}>
        <DialogContent showCloseButton={!creating}>
          <DialogHeader>
            <DialogTitle>{t("schemeCreateTitle")}</DialogTitle>
            <DialogDescription>{t("schemeCreateDesc")}</DialogDescription>
          </DialogHeader>
          <div className="space-y-3 py-2">
            {createError ? (
              <div
                role="alert"
                aria-labelledby={createErrorTitleId}
                aria-describedby={createErrorDetailId}
                className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
              >
                <p id={createErrorTitleId} className="sr-only">
                  {createError.title}
                </p>
                <p id={createErrorDetailId}>{createError.message}</p>
              </div>
            ) : null}
            <div className="space-y-1">
              <Label htmlFor={createSchemeNameId}>{t("schemeName")}</Label>
              <Input
                id={createSchemeNameId}
                value={newName}
                disabled={creating}
                onChange={(e) =>
                  setNewNameState({ scope, value: e.target.value })
                }
                placeholder={t("schemeNamePlaceholder")}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    void handleCreate();
                  }
                }}
              />
            </div>
          </div>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => handleCreateOpenChange(false)}
              disabled={creating}
              aria-label={tCommon("cancel")}
              title={tCommon("cancel")}
            >
              {tCommon("cancel")}
            </Button>
            <Button
              type="button"
              onClick={handleCreate}
              disabled={creating || !newName.trim()}
              aria-busy={creating}
              aria-label={createSchemeSubmitLabel}
              title={createSchemeSubmitLabel}
            >
              {createSchemeSubmitLabel}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
