"use client";

import { useState, useEffect, useRef } from "react";
import { useTranslations } from "next-intl";
import { AnimatePresence, motion } from "framer-motion";
import { FileText, Plus, Trash2 } from "lucide-react";
import { MOTION_DURATION } from "@/components/motion";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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
} from "@/hooks/use-prompt-schemes";
import { createTemplate } from "@/hooks/use-prompts";

const NONE_VALUE = "__none__";
type Scope = "chat" | "diary" | "moment";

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

  // Determine if we are in character-bound mode (with scheme callbacks)
  const isCharacterMode = !!(onChatSchemeChange || onDiarySchemeChange || onMomentSchemeChange);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-5xl max-h-[88vh] flex flex-col p-0 gap-0">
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
}: {
  scope: Scope;
  selectedSchemeId: string | null;
  onSchemeChange?: (id: string | null) => void;
  characterId?: string;
  isCharacterMode: boolean;
}) {
  const t = useTranslations("promptManagement");
  const tc = useTranslations("character");

  const { schemes, loading: schemesLoading, refresh: refreshSchemes } = usePromptSchemes(scope);

  // In global mode (no character), manage a local scheme selection
  const [localSchemeId, setLocalSchemeId] = useState<string | null>(null);
  const activeSchemeId = isCharacterMode ? selectedSchemeId : localSchemeId;

  // Auto-select first scheme if none selected in global mode
  useEffect(() => {
    if (!isCharacterMode && !localSchemeId && schemes.length > 0) {
      const defaultScheme = schemes.find((s) => s.is_default);
      setLocalSchemeId(defaultScheme?.id ?? schemes[0].id);
    }
  }, [isCharacterMode, localSchemeId, schemes]);

  const handleSchemeChange = (id: string | null) => {
    if (isCharacterMode && onSchemeChange) {
      onSchemeChange(id);
    } else {
      setLocalSchemeId(id);
    }
  };

  // Resolve template_id from selected scheme
  const activeScheme = schemes.find((s) => s.id === activeSchemeId);
  const templateId = activeScheme?.template_id ?? null;

  // Create scheme
  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [creating, setCreating] = useState(false);

  const handleCreateScheme = async () => {
    if (!newName.trim()) return;
    setCreating(true);
    try {
      const template = await createTemplate({ name: newName.trim(), scope });
      const scheme = await createPromptScheme({
        name: newName.trim(),
        scope,
        template_id: template.id,
      });
      await refreshSchemes();
      handleSchemeChange(scheme.id);
      setCreateOpen(false);
      setNewName("");
    } catch {
      // ignore
    } finally {
      setCreating(false);
    }
  };

  // Delete scheme
  const handleDeleteScheme = async () => {
    if (!activeSchemeId) return;
    const scheme = schemes.find((s) => s.id === activeSchemeId);
    if (!scheme || scheme.is_default) return;
    if (!confirm(t("deleteSchemeConfirm", { name: scheme.name }))) return;
    try {
      await deletePromptScheme(activeSchemeId);
      await refreshSchemes();
      handleSchemeChange(null);
    } catch {
      // ignore
    }
  };

  return (
    <div className="space-y-4">
      {/* Scheme selector row */}
      <div className="flex items-end gap-2 flex-wrap">
        <div className="flex-1 min-w-48 space-y-1.5">
          <Label className="text-sm">{t("selectScheme")}</Label>
          <Select
            value={activeSchemeId ?? NONE_VALUE}
            onValueChange={(v) => handleSchemeChange(v === NONE_VALUE ? null : v)}
            disabled={schemesLoading}
          >
            <SelectTrigger>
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
          onClick={() => setCreateOpen(true)}
          className="shrink-0"
        >
          <Plus className="size-3.5 mr-1" />
          {t("createScheme")}
        </Button>

        {activeSchemeId && activeScheme && !activeScheme.is_default && (
          <Button
            variant="outline"
            size="sm"
            onClick={handleDeleteScheme}
            className="shrink-0 text-destructive hover:text-destructive"
          >
            <Trash2 className="size-3.5" />
          </Button>
        )}
      </div>

      {/* Impact warning */}
      {isCharacterMode && activeSchemeId && characterId && (
        <SchemeImpactWarning
          schemeId={activeSchemeId}
          currentCharacterId={characterId}
        />
      )}

      <Separator />

      {/* Template editor */}
      {activeSchemeId && templateId ? (
        <TemplateEditor
          key={templateId}
          templateId={templateId}
          characterId={characterId}
        />
      ) : activeSchemeId && !templateId ? (
        <div className="flex items-center justify-center py-12">
          <div className="text-center space-y-2">
            <div className="rounded-full bg-muted p-4 mx-auto w-fit">
              <FileText className="size-8 text-muted-foreground" />
            </div>
            <p className="text-sm text-muted-foreground">{t("noTemplate")}</p>
          </div>
        </div>
      ) : (
        <div className="flex items-center justify-center py-12">
          <div className="text-center space-y-2">
            <div className="rounded-full bg-muted p-4 mx-auto w-fit">
              <FileText className="size-8 text-muted-foreground" />
            </div>
            <p className="text-sm font-medium">{t("selectSchemeHint")}</p>
          </div>
        </div>
      )}

      {/* Create scheme dialog */}
      {createOpen && (
        <Dialog open={createOpen} onOpenChange={setCreateOpen}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{tc("schemeCreateTitle")}</DialogTitle>
              <DialogDescription className="sr-only">{tc("schemeCreateTitle")}</DialogDescription>
            </DialogHeader>
            <div className="space-y-3 py-2">
              <div className="space-y-1">
                <Label>{tc("schemeName")}</Label>
                <Input
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder={tc("schemeNamePlaceholder")}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") handleCreateScheme();
                  }}
                />
              </div>
            </div>
            <div className="flex justify-end">
              <Button
                onClick={handleCreateScheme}
                disabled={creating || !newName.trim()}
              >
                {creating ? "..." : tc("createScheme")}
              </Button>
            </div>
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
}: {
  templateId: string;
  characterId?: string;
}) {
  const tCommon = useTranslations("common");
  const { template, loading, refresh: refreshTemplate } = useTemplate(templateId);
  const [boundCharacters, setBoundCharacters] = useState<
    Array<{ id: string; name: string; avatar_url: string | null }>
  >([]);
  const canvasRef = useRef<PromptCanvasRef>(null);

  useEffect(() => {
    if (!templateId) return;
    let cancelled = false;
    fetchBoundCharacters(templateId)
      .then((chars) => {
        if (!cancelled) setBoundCharacters(chars);
      })
      .catch(() => {
        if (!cancelled) setBoundCharacters([]);
      });
    return () => {
      cancelled = true;
    };
  }, [templateId]);

  const handleNameChange = async (name: string) => {
    if (!templateId || template?.is_default) return;
    try {
      await updateTemplate(templateId, { name });
      await refreshTemplate({ silent: true });
    } catch {
      // ignore
    }
  };

  const handleScopeChange = async (scope: string) => {
    if (!templateId || template?.is_default) return;
    try {
      await updateTemplate(templateId, { scope });
      await refreshTemplate({ silent: true });
    } catch {
      // ignore
    }
  };

  const handleDuplicate = async () => {
    if (!templateId) return;
    try {
      await duplicateTemplate(templateId);
    } catch {
      // ignore
    }
  };

  const handleTemplateUpdate = async (fields: Record<string, unknown>) => {
    if (!templateId) return;
    try {
      await updateTemplate(templateId, fields as Parameters<typeof updateTemplate>[1]);
      await refreshTemplate({ silent: true });
    } catch {
      // ignore
    }
  };

  if (loading || !template) {
    return (
      <div className="flex items-center justify-center py-12">
        <p className="text-sm text-muted-foreground">{tCommon("loading")}</p>
      </div>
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
        <EditorHeader
          template={template}
          boundCharacters={boundCharacters}
          readOnly={template.is_default}
          onNameChange={handleNameChange}
          onScopeChange={handleScopeChange}
          onDuplicate={handleDuplicate}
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
