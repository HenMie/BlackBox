"use client";

import { useState, useEffect, useId, useRef, useCallback, type ReactNode } from "react";
import { useTranslations } from "next-intl";
import { AnimatePresence, motion } from "framer-motion";
import { FileText, Loader2, Plus, Trash2 } from "lucide-react";
import { MOTION_DURATION } from "@/components/motion";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { SchemeImpactWarning } from "@/components/scheme-impact-warning";
import { EditorHeader } from "@/components/prompts/editor-header";
import PromptCanvas, {
  type PromptCanvasRef,
} from "@/components/prompts/prompt-canvas";
import {
  useTemplate,
  updateTemplate,
  duplicateTemplate,
  fetchBoundCharacters,
} from "@/hooks/use-prompts";
import {
  usePromptSchemes,
  createPromptScheme,
  deletePromptScheme,
  type PromptSchemeCreate,
} from "@/hooks/use-prompt-schemes";
import { createTemplate } from "@/hooks/use-prompts";
import { ApiError } from "@/lib/api";

const NONE_VALUE = "__none__";
type Scope = "chat" | "diary" | "moment";

function createScopeBusyState(): Record<Scope, boolean> {
  return { chat: false, diary: false, moment: false };
}

function resolvePromptManagementError(error: unknown, fallback: string) {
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

interface PromptManagementAlertMessage {
  title: string;
  detail: string;
}

interface PromptManagementStatusMessage {
  title: string;
  detail?: string;
  action?: ReactNode;
}

function PromptManagementInlineAlert({
  title,
  detail,
  children,
}: PromptManagementAlertMessage & {
  children?: ReactNode;
}) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-live="assertive"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className="space-y-2 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
    >
      <p id={titleId} className="font-medium">{title}</p>
      <p id={detailId}>{detail}</p>
      {children}
    </div>
  );
}

function PromptManagementInlineStatus({
  title,
  detail,
  action,
}: PromptManagementStatusMessage) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="status"
      aria-live="polite"
      aria-labelledby={titleId}
      aria-describedby={detail ? detailId : undefined}
      className="flex items-center justify-center py-12"
    >
      <div className="max-w-sm space-y-3 text-center">
        <div className="mx-auto w-fit rounded-full bg-muted p-4">
          <FileText aria-hidden="true" className="size-8 text-muted-foreground" />
        </div>
        <div className="space-y-1">
          <p id={titleId} className="text-sm font-medium">{title}</p>
          {detail ? (
            <p id={detailId} className="text-xs leading-5 text-muted-foreground">
              {detail}
            </p>
          ) : null}
        </div>
        {action ? <div className="flex justify-center">{action}</div> : null}
      </div>
    </div>
  );
}

interface PromptManagementDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  chatSchemeId?: string | null;
  diarySchemeId?: string | null;
  momentSchemeId?: string | null;
  onChatSchemeChange?: (id: string | null) => void;
  onDiarySchemeChange?: (id: string | null) => void;
  onMomentSchemeChange?: (id: string | null) => void;
  characterId?: string;
}

export function PromptManagementDialog({
  open,
  onOpenChange,
  chatSchemeId,
  diarySchemeId,
  momentSchemeId,
  onChatSchemeChange,
  onDiarySchemeChange,
  onMomentSchemeChange,
  characterId,
}: PromptManagementDialogProps) {
  const t = useTranslations("promptManagement");

  const [activeScope, setActiveScope] = useState<Scope>("chat");
  const [scopeBusyState, setScopeBusyState] = useState<Record<Scope, boolean>>(
    createScopeBusyState,
  );

  // Determine if we are in character-bound mode (with scheme callbacks)
  const isCharacterMode = !!(onChatSchemeChange || onDiarySchemeChange || onMomentSchemeChange);
  const dialogBusy = Object.values(scopeBusyState).some(Boolean);

  const handleScopeBusyChange = useCallback((scope: Scope, busy: boolean) => {
    setScopeBusyState((prev) => (
      prev[scope] === busy ? prev : { ...prev, [scope]: busy }
    ));
  }, []);

  const handleDialogOpenChange = useCallback((nextOpen: boolean) => {
    if (!nextOpen && dialogBusy) return;
    onOpenChange(nextOpen);
    if (!nextOpen) {
      setScopeBusyState(createScopeBusyState());
    }
  }, [dialogBusy, onOpenChange]);

  return (
    <Dialog open={open} onOpenChange={handleDialogOpenChange}>
      <DialogContent
        className="sm:max-w-5xl max-h-[88vh] flex flex-col p-0 gap-0"
        showCloseButton={!dialogBusy}
      >
        <DialogHeader className="px-6 pt-6 pb-0 shrink-0">
          <DialogTitle>{t("title")}</DialogTitle>
          <DialogDescription className="sr-only">{t("title")}</DialogDescription>
        </DialogHeader>

        <Tabs
          value={activeScope}
          onValueChange={(v) => setActiveScope(v as Scope)}
          className="flex flex-col flex-1 min-h-0"
        >
          <div className="px-6 pt-3 shrink-0">
            <TabsList>
              <TabsTrigger value="chat">{t("scopeChat")}</TabsTrigger>
              <TabsTrigger value="diary">{t("scopeDiary")}</TabsTrigger>
              <TabsTrigger value="moment">{t("scopeMoment")}</TabsTrigger>
            </TabsList>
          </div>

          <div className="flex-1 min-h-0 overflow-y-auto px-6 pb-6">
            {(["chat", "diary", "moment"] as Scope[]).map((scope) => (
              <TabsContent key={scope} value={scope} className="mt-4 data-[state=inactive]:hidden">
                <ScopeTabContent
                  scope={scope}
                  selectedSchemeId={
                    scope === "chat" ? chatSchemeId ?? null :
                    scope === "diary" ? diarySchemeId ?? null :
                    momentSchemeId ?? null
                  }
                  onSchemeChange={
                    scope === "chat" ? onChatSchemeChange :
                    scope === "diary" ? onDiarySchemeChange :
                    onMomentSchemeChange
                  }
                  characterId={characterId}
                  isCharacterMode={isCharacterMode}
                  onBusyChange={handleScopeBusyChange}
                />
              </TabsContent>
            ))}
          </div>
        </Tabs>
      </DialogContent>
    </Dialog>
  );
}

// ── Per-scope tab content ────────────────────────────────────

function ScopeTabContent({
  scope,
  selectedSchemeId,
  onSchemeChange,
  characterId,
  isCharacterMode,
  onBusyChange,
}: {
  scope: Scope;
  selectedSchemeId: string | null;
  onSchemeChange?: (id: string | null) => void;
  characterId?: string;
  isCharacterMode: boolean;
  onBusyChange?: (scope: Scope, busy: boolean) => void;
}) {
  const t = useTranslations("promptManagement");
  const tc = useTranslations("character");
  const common = useTranslations("common");
  const schemeSelectLabelId = useId();
  const createSchemeNameId = useId();

  const {
    schemes,
    loading: schemesLoading,
    error: schemesError,
    refresh: refreshSchemes,
  } = usePromptSchemes(scope);

  // In global mode (no character), manage a local scheme selection
  const [localSchemeId, setLocalSchemeId] = useState<string | null>(null);
  const activeSchemeId = isCharacterMode ? selectedSchemeId : localSchemeId;

  // Keep global-mode local selection bound to the currently visible schemes.
  useEffect(() => {
    if (isCharacterMode) return;
    if (schemes.length === 0) {
      if (localSchemeId) {
        setLocalSchemeId(null);
      }
      return;
    }

    const localSchemeExists = localSchemeId
      ? schemes.some((scheme) => scheme.id === localSchemeId)
      : false;
    if (!localSchemeExists) {
      const defaultScheme = schemes.find((s) => s.is_default);
      setLocalSchemeId(defaultScheme?.id ?? schemes[0].id);
    }
  }, [isCharacterMode, localSchemeId, schemes]);

  const handleSchemeChange = (id: string | null) => {
    if (activeSchemeId !== id) {
      setActionError(null);
    }
    if (isCharacterMode && onSchemeChange) {
      onSchemeChange(id);
    } else {
      setLocalSchemeId(id);
    }
  };

  // Resolve template_id from selected scheme
  const activeScheme = schemes.find((s) => s.id === activeSchemeId);
  const templateId = activeScheme?.template_id ?? null;
  const activeSchemeIdRef = useRef(activeSchemeId);
  activeSchemeIdRef.current = activeSchemeId;

  // Create scheme
  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [creating, setCreating] = useState(false);
  const [deletingSchemeId, setDeletingSchemeId] = useState<string | null>(null);
  const [deleteConfirmSchemeId, setDeleteConfirmSchemeId] = useState<string | null>(null);
  const [templateBusy, setTemplateBusy] = useState(false);
  const createOpenRef = useRef(createOpen);
  const createDialogSessionSeqRef = useRef(0);
  const createRequestSeqRef = useRef(0);
  const activeCreateRequestRef = useRef<number | null>(null);
  const deletingSchemeIdRef = useRef<string | null>(null);
  const [actionError, setActionError] = useState<PromptManagementAlertMessage | null>(null);
  createOpenRef.current = createOpen;

  const handleCreateOpenChange = (open: boolean) => {
    if (!open && activeCreateRequestRef.current !== null) return;
    createDialogSessionSeqRef.current += 1;
    if (!open) {
      activeCreateRequestRef.current = null;
      setCreating(false);
      setActionError(null);
      setNewName("");
    }
    setCreateOpen(open);
  };

  const handleCreateScheme = async () => {
    const requestName = newName.trim();
    if (!requestName || activeCreateRequestRef.current !== null) return;

    const requestSeq = createRequestSeqRef.current + 1;
    const requestDialogSessionSeq = createDialogSessionSeqRef.current;
    createRequestSeqRef.current = requestSeq;
    activeCreateRequestRef.current = requestSeq;
    setCreating(true);
    setActionError(null);

    const isCurrentCreateRequest = () =>
      activeCreateRequestRef.current === requestSeq &&
      createOpenRef.current &&
      createDialogSessionSeqRef.current === requestDialogSessionSeq;

    try {
      const template = await createTemplate({ name: requestName, scope });
      if (!isCurrentCreateRequest()) return;

      const scheme = await createPromptScheme({
        name: requestName,
        scope,
        template_id: template.id,
      });
      if (!isCurrentCreateRequest()) return;

      await refreshSchemes();
      if (!isCurrentCreateRequest()) return;

      handleSchemeChange(scheme.id);
      setCreateOpen(false);
      setNewName("");
    } catch (error) {
      if (!isCurrentCreateRequest()) return;
      setActionError({
        title: t("createSchemeFailed"),
        detail: resolvePromptManagementError(error, t("createSchemeFailed")),
      });
    } finally {
      if (activeCreateRequestRef.current === requestSeq) {
        activeCreateRequestRef.current = null;
        setCreating(false);
      }
    }
  };

  // Delete scheme
  const handleDeleteClick = () => {
    if (!activeSchemeId || deletingSchemeIdRef.current === activeSchemeId) return;
    const scheme = schemes.find((s) => s.id === activeSchemeId);
    if (!scheme || scheme.is_default) return;
    setActionError(null);
    setDeleteConfirmSchemeId(scheme.id);
  };

  const handleDeleteScheme = async () => {
    const requestSchemeId = deleteConfirmSchemeId ?? activeSchemeId;
    if (!requestSchemeId || deletingSchemeIdRef.current === requestSchemeId) return;
    const scheme = schemes.find((s) => s.id === requestSchemeId);
    if (!scheme || scheme.is_default) {
      setDeleteConfirmSchemeId(null);
      return;
    }
    deletingSchemeIdRef.current = requestSchemeId;
    setDeletingSchemeId(requestSchemeId);
    setActionError(null);
    try {
      await deletePromptScheme(requestSchemeId);
      await refreshSchemes();
      setDeleteConfirmSchemeId(null);
      if (activeSchemeIdRef.current === requestSchemeId) {
        handleSchemeChange(null);
      }
    } catch (error) {
      setDeleteConfirmSchemeId(null);
      if (activeSchemeIdRef.current === requestSchemeId) {
        setActionError({
          title: t("deleteSchemeFailed"),
          detail: resolvePromptManagementError(error, t("deleteSchemeFailed")),
        });
      }
    } finally {
      setDeletingSchemeId((current) =>
        current === requestSchemeId ? null : current,
      );
      if (deletingSchemeIdRef.current === requestSchemeId) {
        deletingSchemeIdRef.current = null;
      }
    }
  };

  const deletingActiveScheme = !!activeSchemeId && deletingSchemeId === activeSchemeId;
  const deleteConfirmScheme = deleteConfirmSchemeId
    ? schemes.find((scheme) => scheme.id === deleteConfirmSchemeId) ?? null
    : null;
  const deletingConfirmedScheme = !!deleteConfirmScheme
    && deletingSchemeId === deleteConfirmScheme.id;
  const deleteSchemeLabel = activeScheme
    ? t("deleteSchemeFor", { name: activeScheme.name })
    : t("deleteScheme");
  const deletingSchemeLabel = activeScheme
    ? t("deletingSchemeFor", { name: activeScheme.name })
    : common("deleting");
  const deleteConfirmButtonLabel = deleteConfirmScheme
    ? t("deleteSchemeFor", { name: deleteConfirmScheme.name })
    : t("deleteScheme");
  const deletingConfirmButtonLabel = deleteConfirmScheme
    ? t("deletingSchemeFor", { name: deleteConfirmScheme.name })
    : common("deleting");
  const createSchemeLabel = t("createScheme");
  const createSchemeSubmitLabel = creating ? t("creatingScheme") : tc("createScheme");
  const scopeBusy = creating || deletingSchemeId !== null || templateBusy;

  useEffect(() => {
    onBusyChange?.(scope, scopeBusy);
    return () => {
      onBusyChange?.(scope, false);
    };
  }, [onBusyChange, scope, scopeBusy]);

  useEffect(() => {
    setTemplateBusy(false);
  }, [templateId]);

  return (
    <div className="space-y-4">
      {schemesError ? (
        <PromptManagementInlineAlert
          title={t("schemeLoadFailed")}
          detail={schemesError}
        >
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="h-8 rounded-lg bg-background/80 text-xs"
            aria-label={t("retryLoad")}
            title={t("retryLoad")}
            onClick={() => void refreshSchemes()}
          >
            {t("retryLoad")}
          </Button>
        </PromptManagementInlineAlert>
      ) : null}
      {actionError && !createOpen ? (
        <PromptManagementInlineAlert {...actionError} />
      ) : null}
      {/* Scheme selector row */}
      <div className="flex items-end gap-2 flex-wrap">
        <div className="flex-1 min-w-48 space-y-1.5">
          <Label id={schemeSelectLabelId} className="text-sm">{t("selectScheme")}</Label>
          <Select
            value={activeSchemeId ?? NONE_VALUE}
            onValueChange={(v) => handleSchemeChange(v === NONE_VALUE ? null : v)}
            disabled={schemesLoading}
          >
            <SelectTrigger aria-labelledby={schemeSelectLabelId}>
              <SelectValue placeholder={tc("selectScheme")} />
            </SelectTrigger>
            <SelectContent>
              {!isCharacterMode && (
                <SelectItem value={NONE_VALUE}>{tc("noScheme")}</SelectItem>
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
        </div>

        <Button
          variant="outline"
          size="sm"
          onClick={() => handleCreateOpenChange(true)}
          aria-label={createSchemeLabel}
          title={createSchemeLabel}
          className="shrink-0"
        >
          <Plus aria-hidden="true" className="size-3.5 mr-1" />
          {createSchemeLabel}
        </Button>

        {activeSchemeId && activeScheme && !activeScheme.is_default && (
          <Button
            variant="outline"
            size="sm"
            onClick={handleDeleteClick}
            disabled={deletingActiveScheme}
            aria-busy={deletingActiveScheme}
            aria-label={deletingActiveScheme ? deletingSchemeLabel : deleteSchemeLabel}
            title={deletingActiveScheme ? deletingSchemeLabel : deleteSchemeLabel}
            className="shrink-0 text-destructive hover:text-destructive"
          >
            {deletingActiveScheme ? (
              <Loader2 aria-hidden="true" className="size-3.5 animate-spin" />
            ) : (
              <Trash2 aria-hidden="true" className="size-3.5" />
            )}
          </Button>
        )}
      </div>

      {deleteConfirmScheme ? (
        <AlertDialog
          open={!!deleteConfirmScheme}
          onOpenChange={(open) => {
            if (!open && !deletingConfirmedScheme) {
              setDeleteConfirmSchemeId(null);
            }
          }}
        >
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>
                {t("deleteSchemeDialogTitle", { name: deleteConfirmScheme.name })}
              </AlertDialogTitle>
              <AlertDialogDescription>
                {t("deleteSchemeDialogDescription", { name: deleteConfirmScheme.name })}
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel disabled={deletingConfirmedScheme}>
                {common("cancel")}
              </AlertDialogCancel>
              <Button
                type="button"
                variant="destructive"
                disabled={deletingConfirmedScheme}
                aria-busy={deletingConfirmedScheme}
                aria-label={
                  deletingConfirmedScheme
                    ? deletingConfirmButtonLabel
                    : deleteConfirmButtonLabel
                }
                title={
                  deletingConfirmedScheme
                    ? deletingConfirmButtonLabel
                    : deleteConfirmButtonLabel
                }
                onClick={() => void handleDeleteScheme()}
              >
                {deletingConfirmedScheme ? (
                  <Loader2 aria-hidden="true" className="size-3.5 animate-spin" />
                ) : null}
                {deletingConfirmedScheme
                  ? deletingConfirmButtonLabel
                  : deleteConfirmButtonLabel}
              </Button>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      ) : null}

      {/* Impact warning */}
      {isCharacterMode && activeSchemeId && characterId && (
        <SchemeImpactWarning
          schemeId={activeSchemeId}
          currentCharacterId={characterId}
        />
      )}

      <Separator />

      {/* Template editor */}
      {schemesLoading && schemes.length === 0 ? (
        <PromptManagementInlineStatus
          title={t("schemeLoading")}
          detail={t("schemeLoadingDescription")}
        />
      ) : schemes.length === 0 ? (
        <PromptManagementInlineStatus
          title={t("schemeEmptyTitle")}
          detail={t("schemeEmptyDescription")}
          action={
            <Button
              type="button"
              size="sm"
              variant="outline"
              aria-label={createSchemeLabel}
              title={createSchemeLabel}
              onClick={() => handleCreateOpenChange(true)}
            >
              <Plus aria-hidden="true" className="size-3.5 mr-1" />
              {createSchemeLabel}
            </Button>
          }
        />
      ) : activeSchemeId && templateId ? (
        <TemplateEditor
          key={templateId}
          templateId={templateId}
          characterId={characterId}
          onDuplicateTemplate={async (sourceTemplateId) => {
            const duplicatedTemplate = await duplicateTemplate(sourceTemplateId);
            const scheme = await createPromptScheme({
              name: duplicatedTemplate.name,
              scope,
              template_id: duplicatedTemplate.id,
              model_preset_id: duplicatedTemplate.model_preset_id,
              temperature: duplicatedTemplate.temperature,
              top_p: duplicatedTemplate.top_p,
              max_tokens: duplicatedTemplate.max_tokens,
              reasoning_effort:
                duplicatedTemplate.reasoning_effort as PromptSchemeCreate["reasoning_effort"],
              enable_thinking: duplicatedTemplate.enable_thinking,
            });
            await refreshSchemes();
            handleSchemeChange(scheme.id);
          }}
          onBusyChange={setTemplateBusy}
        />
      ) : activeSchemeId && !templateId ? (
        <PromptManagementInlineStatus
          title={t("noTemplate")}
          detail={t("noTemplateDescription")}
        />
      ) : (
        <PromptManagementInlineStatus
          title={t("selectSchemeHint")}
          detail={t("selectSchemeDescription")}
        />
      )}

      {/* Create scheme dialog */}
      {createOpen && (
        <Dialog open={createOpen} onOpenChange={handleCreateOpenChange}>
          <DialogContent showCloseButton={!creating}>
            <DialogHeader>
              <DialogTitle>{tc("schemeCreateTitle")}</DialogTitle>
              <DialogDescription>{t("schemeCreateDesc")}</DialogDescription>
            </DialogHeader>
            <div className="space-y-3 py-2">
              {actionError ? (
                <PromptManagementInlineAlert {...actionError} />
              ) : null}
              <div className="space-y-1">
                <Label htmlFor={createSchemeNameId}>{tc("schemeName")}</Label>
                <Input
                  id={createSchemeNameId}
                  value={newName}
                  disabled={creating}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder={tc("schemeNamePlaceholder")}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      void handleCreateScheme();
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
                aria-label={common("cancel")}
                title={common("cancel")}
              >
                {common("cancel")}
              </Button>
              <Button
                type="button"
                onClick={handleCreateScheme}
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
      )}
    </div>
  );
}

// ── Template editor (EditorHeader + PromptCanvas) ────────────

function TemplateEditor({
  templateId,
  characterId,
  onDuplicateTemplate,
  onBusyChange,
}: {
  templateId: string;
  characterId?: string;
  onDuplicateTemplate: (templateId: string) => Promise<void>;
  onBusyChange?: (busy: boolean) => void;
}) {
  const tCommon = useTranslations("common");
  const t = useTranslations("promptManagement");
  const boundCharactersLoadFailedText = t("boundCharactersLoadFailed");
  const {
    template,
    loading,
    error,
    refresh: refreshTemplate,
  } = useTemplate(templateId);
  const [boundCharacters, setBoundCharacters] = useState<
    Array<{ id: string; name: string; avatar_url: string | null }>
  >([]);
  const [boundCharactersError, setBoundCharactersError] =
    useState<PromptManagementAlertMessage | null>(null);
  const [actionError, setActionError] = useState<PromptManagementAlertMessage | null>(null);
  const [duplicating, setDuplicating] = useState(false);
  const [templateWriteCount, setTemplateWriteCount] = useState(0);
  const duplicateRequestActiveRef = useRef(false);
  const canvasRef = useRef<PromptCanvasRef>(null);
  const templateBusy = duplicating || templateWriteCount > 0;

  useEffect(() => {
    onBusyChange?.(templateBusy);
  }, [templateBusy, onBusyChange]);

  useEffect(() => () => {
    onBusyChange?.(false);
  }, [onBusyChange]);

  const beginTemplateWrite = () => {
    let finished = false;
    setTemplateWriteCount((count) => count + 1);
    return () => {
      if (finished) return;
      finished = true;
      setTemplateWriteCount((count) => count - 1);
    };
  };

  const loadBoundCharacters = async () => {
    if (!templateId) return;
    setBoundCharactersError(null);
    try {
      const chars = await fetchBoundCharacters(templateId);
      setBoundCharacters(chars);
    } catch (error) {
      setBoundCharactersError({
        title: boundCharactersLoadFailedText,
        detail: resolvePromptManagementError(error, boundCharactersLoadFailedText),
      });
    }
  };

  useEffect(() => {
    if (!templateId) return;
    let cancelled = false;
    fetchBoundCharacters(templateId)
      .then((chars) => {
        if (!cancelled) {
          setBoundCharacters(chars);
          setBoundCharactersError(null);
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setBoundCharactersError({
            title: boundCharactersLoadFailedText,
            detail: resolvePromptManagementError(error, boundCharactersLoadFailedText),
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [templateId, boundCharactersLoadFailedText]);

  const handleNameChange = async (name: string) => {
    if (!templateId || template?.is_default) return;
    const finishTemplateWrite = beginTemplateWrite();
    setActionError(null);
    try {
      await updateTemplate(templateId, { name });
      await refreshTemplate({ silent: true });
    } catch (error) {
      setActionError({
        title: t("templateUpdateFailed"),
        detail: resolvePromptManagementError(error, t("templateUpdateFailed")),
      });
    } finally {
      finishTemplateWrite();
    }
  };

  const handleScopeChange = async (scope: string) => {
    if (!templateId || template?.is_default) return;
    const finishTemplateWrite = beginTemplateWrite();
    setActionError(null);
    try {
      await updateTemplate(templateId, { scope });
      await refreshTemplate({ silent: true });
    } catch (error) {
      setActionError({
        title: t("templateUpdateFailed"),
        detail: resolvePromptManagementError(error, t("templateUpdateFailed")),
      });
    } finally {
      finishTemplateWrite();
    }
  };

  const handleDuplicate = async () => {
    if (!templateId || duplicateRequestActiveRef.current) return;
    duplicateRequestActiveRef.current = true;
    setDuplicating(true);
    setActionError(null);
    try {
      await onDuplicateTemplate(templateId);
    } catch (error) {
      setActionError({
        title: t("duplicateTemplateFailed"),
        detail: resolvePromptManagementError(error, t("duplicateTemplateFailed")),
      });
    } finally {
      duplicateRequestActiveRef.current = false;
      setDuplicating(false);
    }
  };

  const handleTemplateUpdate = async (fields: Record<string, unknown>) => {
    if (!templateId) return;
    const finishTemplateWrite = beginTemplateWrite();
    setActionError(null);
    try {
      await updateTemplate(templateId, fields as Parameters<typeof updateTemplate>[1]);
      await refreshTemplate({ silent: true });
    } catch (error) {
      setActionError({
        title: t("templateUpdateFailed"),
        detail: resolvePromptManagementError(error, t("templateUpdateFailed")),
      });
    } finally {
      finishTemplateWrite();
    }
  };

  if (loading && !template) {
    return (
      <div className="flex items-center justify-center py-12">
        <p className="text-sm text-muted-foreground">{tCommon("loading")}</p>
      </div>
    );
  }

  if (!template) {
    return (
      <PromptManagementInlineAlert
        title={t("templateLoadFailed")}
        detail={error ?? t("templateLoadFailed")}
      >
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="h-8 rounded-lg bg-background/80 text-xs"
          aria-label={t("retryLoad")}
          title={t("retryLoad")}
          onClick={() => void refreshTemplate()}
        >
          {t("retryLoad")}
        </Button>
      </PromptManagementInlineAlert>
    );
  }

  return (
    <AnimatePresence mode="wait">
      <motion.div
        key={templateId}
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: -8 }}
        transition={{ duration: MOTION_DURATION.fast }}
        className="space-y-4"
      >
        {error ? (
          <PromptManagementInlineAlert
            title={t("templateLoadFailed")}
            detail={error}
          >
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="h-8 rounded-lg bg-background/80 text-xs"
              aria-label={t("retryLoad")}
              title={t("retryLoad")}
              onClick={() => void refreshTemplate({ silent: true })}
            >
              {t("retryLoad")}
            </Button>
          </PromptManagementInlineAlert>
        ) : null}
        {actionError ? (
          <PromptManagementInlineAlert {...actionError} />
        ) : null}
        {boundCharactersError ? (
          <PromptManagementInlineAlert {...boundCharactersError}>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="h-8 rounded-lg bg-background/80 text-xs"
              aria-label={t("retryLoad")}
              title={t("retryLoad")}
              onClick={() => void loadBoundCharacters()}
            >
              {t("retryLoad")}
            </Button>
          </PromptManagementInlineAlert>
        ) : null}
        {loading ? (
          <p role="status" className="text-xs text-muted-foreground">{tCommon("loading")}</p>
        ) : null}
        <EditorHeader
          template={template}
          boundCharacters={boundCharacters}
          readOnly={template.is_default}
          onNameChange={handleNameChange}
          onScopeChange={handleScopeChange}
          onDuplicate={handleDuplicate}
          duplicateBusy={duplicating}
          onTemplateUpdate={handleTemplateUpdate}
        />
        <PromptCanvas
          ref={canvasRef}
          template={template}
          characterId={characterId}
          readOnly={template.is_default}
          onRefresh={() => {
            void refreshTemplate({ silent: true });
          }}
        />
      </motion.div>
    </AnimatePresence>
  );
}
