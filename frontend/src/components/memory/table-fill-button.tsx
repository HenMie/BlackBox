"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Sparkles, Loader2, Plus, Trash2, ChevronDown, ChevronRight, Lock } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  createSchemeBlock,
  createTableFillScheme,
  deleteSchemeBlock,
  deleteTableFillScheme,
  duplicateTableFillScheme,
  updateSchemeBlock,
  updateTableFillScheme,
  useTableFill,
  useTableFillSchemes,
  type TableFillSchemeBlock,
} from "@/hooks/use-table-fill";
import { TableFillPreview } from "@/components/memory/table-fill-preview";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Switch } from "@/components/ui/switch";
import { Badge } from "@/components/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

const CUSTOM_VALUE = "__custom__";
const SCHEME_NAME_INPUT_ID = "table-fill-scheme-name-input";

const ROLE_OPTIONS = ["system", "user", "assistant"] as const;

interface TableFillButtonProps {
  characterId: string;
  conversationId?: string;
}

export function TableFillButton({ characterId, conversationId }: TableFillButtonProps) {
  const t = useTranslations("memory");
  const locale = useLocale();
  const {
    schemes,
    loading: schemesLoading,
    refresh: refreshSchemes,
  } = useTableFillSchemes(locale);
  const { generating, applying, response, applyResult, error, generate, apply, reset } = useTableFill(characterId);

  const [previewOpen, setPreviewOpen] = useState(false);
  const [useCustomPrompt, setUseCustomPrompt] = useState(false);
  const [selectedSchemeId, setSelectedSchemeId] = useState<string | null>(null);
  const [schemeName, setSchemeName] = useState("");
  const [temperature, setTemperature] = useState(0.3);
  const [savingScheme, setSavingScheme] = useState(false);
  const [recentlyDuplicatedSchemeId, setRecentlyDuplicatedSchemeId] = useState<string | null>(null);
  const schemeItemRefs = useRef<Record<string, HTMLButtonElement | null>>({});

  function focusSchemeNameInput() {
    window.setTimeout(() => {
      const input = document.getElementById(SCHEME_NAME_INPUT_ID) as HTMLInputElement | null;
      if (!input) return;
      input.focus();
      input.select();
    }, 0);
  }

  const selectedScheme = useMemo(
    () => schemes.find((item) => item.id === selectedSchemeId) ?? null,
    [schemes, selectedSchemeId]
  );
  const isDefaultScheme = selectedScheme?.is_default ?? false;

  useEffect(() => { refreshSchemes(); }, [refreshSchemes]);

  useEffect(() => {
    if (schemes.length === 0) {
      setUseCustomPrompt(true);
      setSelectedSchemeId(null);
      return;
    }
    if (useCustomPrompt) return;
    if (!selectedSchemeId || !schemes.some((item) => item.id === selectedSchemeId)) {
      const first = schemes[0];
      setSelectedSchemeId(first.id);
      setSchemeName(first.name);
      setTemperature(first.temperature ?? 0.3);
    }
  }, [schemes, selectedSchemeId, useCustomPrompt]);

  useEffect(() => {
    if (!selectedScheme || useCustomPrompt) return;
    setSchemeName(selectedScheme.name);
    setTemperature(selectedScheme.temperature ?? 0.3);
  }, [selectedScheme, useCustomPrompt]);

  useEffect(() => {
    if (!recentlyDuplicatedSchemeId) return;
    const node = schemeItemRefs.current[recentlyDuplicatedSchemeId];
    if (node) {
      node.scrollIntoView({ behavior: "smooth", block: "nearest", inline: "center" });
    }
    const timer = window.setTimeout(() => setRecentlyDuplicatedSchemeId(null), 1800);
    return () => window.clearTimeout(timer);
  }, [recentlyDuplicatedSchemeId, schemes]);

  async function handleClick() {
    await generate({
      conversationId,
      schemeId: useCustomPrompt ? null : selectedSchemeId,
    });
    setPreviewOpen(true);
  }

  function handleClose() {
    setPreviewOpen(false);
    reset();
  }

  async function handleApply() {
    if (!response) return;
    await apply(response.instructions);
  }

  async function handleCreateScheme() {
    if (!schemeName.trim()) return;
    setSavingScheme(true);
    try {
      const created = await createTableFillScheme({
        name: schemeName.trim(),
        prompt_text: "",
        temperature,
      });
      await refreshSchemes();
      setUseCustomPrompt(false);
      setSelectedSchemeId(created.id);
      focusSchemeNameInput();
    } finally {
      setSavingScheme(false);
    }
  }

  async function handleSaveScheme() {
    if (!selectedSchemeId || !schemeName.trim()) return;
    if (isDefaultScheme) return;
    setSavingScheme(true);
    try {
      await updateTableFillScheme(selectedSchemeId, {
        name: schemeName.trim(),
        temperature,
      });
      await refreshSchemes();
    } finally {
      setSavingScheme(false);
    }
  }

  async function handleDeleteScheme() {
    if (!selectedSchemeId) return;
    if (isDefaultScheme) return;
    if (!confirm(t("schemeDeleteConfirm"))) return;
    setSavingScheme(true);
    try {
      await deleteTableFillScheme(selectedSchemeId);
      setUseCustomPrompt(true);
      setSelectedSchemeId(null);
      setSchemeName("");
      await refreshSchemes();
    } finally {
      setSavingScheme(false);
    }
  }

  async function handleDuplicateScheme() {
    if (!selectedSchemeId) return;
    setSavingScheme(true);
    try {
      const duplicated = await duplicateTableFillScheme(selectedSchemeId);
      await refreshSchemes();
      setUseCustomPrompt(false);
      setSelectedSchemeId(duplicated.id);
      setSchemeName(duplicated.name);
      setTemperature(duplicated.temperature ?? 0.3);
      setRecentlyDuplicatedSchemeId(duplicated.id);
      focusSchemeNameInput();
    } finally {
      setSavingScheme(false);
    }
  }

  function handleSchemeChange(value: string) {
    if (value === CUSTOM_VALUE) {
      setUseCustomPrompt(true);
      setSelectedSchemeId(null);
      setSchemeName("");
      return;
    }
    setUseCustomPrompt(false);
    setSelectedSchemeId(value);
  }

  const blocks = selectedScheme?.blocks ?? [];
  const hasBlocks = blocks.length > 0;

  return (
    <div className="w-full space-y-3 rounded-md border p-3">
      {/* Scheme selector + name + actions */}
      <div className="grid gap-3 md:grid-cols-[220px_1fr_auto_auto_auto] md:items-end">
        <div className="space-y-1.5">
          <Label className="text-xs text-muted-foreground">{t("fillScheme")}</Label>
          <Select
            value={useCustomPrompt ? CUSTOM_VALUE : (selectedSchemeId ?? CUSTOM_VALUE)}
            onValueChange={handleSchemeChange}
            disabled={schemesLoading || savingScheme}
          >
            <SelectTrigger className="w-full">
              <SelectValue placeholder={t("fillSchemePlaceholder")} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={CUSTOM_VALUE}>{t("fillSchemeCustom")}</SelectItem>
              {schemes.map((scheme) => (
                <SelectItem key={scheme.id} value={scheme.id}>
                  {scheme.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="space-y-1.5">
          <Label className="text-xs text-muted-foreground">{t("schemeName")}</Label>
          <Input
            id={SCHEME_NAME_INPUT_ID}
            value={schemeName}
            onChange={(e) => setSchemeName(e.target.value)}
            placeholder={t("schemeNamePlaceholder")}
            disabled={savingScheme || isDefaultScheme}
          />
        </div>

        <Button
          variant="outline"
          onClick={!useCustomPrompt && selectedSchemeId ? handleSaveScheme : handleCreateScheme}
          disabled={savingScheme || !schemeName.trim() || (!useCustomPrompt && !!selectedSchemeId && isDefaultScheme)}
        >
          {savingScheme ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
          {!useCustomPrompt && selectedSchemeId ? t("saveScheme") : t("createScheme")}
        </Button>

        <Button
          variant="outline"
          onClick={handleDeleteScheme}
          disabled={useCustomPrompt || !selectedSchemeId || savingScheme || isDefaultScheme}
        >
          {t("deleteScheme")}
        </Button>

        <Button
          variant="outline"
          onClick={handleDuplicateScheme}
          disabled={useCustomPrompt || !selectedSchemeId || savingScheme}
        >
          {t("duplicateScheme")}
        </Button>
      </div>

      {/* Scheme chips */}
      {schemes.length > 0 && (
        <div className="space-y-1.5">
          <Label className="text-xs text-muted-foreground">{t("fillScheme")}</Label>
          <div className="flex gap-2 overflow-x-auto pb-1">
            {schemes.map((scheme) => {
              const selected = !useCustomPrompt && selectedSchemeId === scheme.id;
              const highlighted = recentlyDuplicatedSchemeId === scheme.id;
              return (
                <button
                  key={scheme.id}
                  ref={(el) => { schemeItemRefs.current[scheme.id] = el; }}
                  type="button"
                  onClick={() => {
                    setUseCustomPrompt(false);
                    setSelectedSchemeId(scheme.id);
                  }}
                  className={[
                    "shrink-0 rounded-full border px-3 py-1.5 text-xs transition-colors flex items-center gap-1",
                    selected ? "border-primary bg-primary/10 text-primary" : "border-border text-muted-foreground hover:text-foreground",
                    highlighted ? "ring-2 ring-primary/60" : "",
                  ].join(" ")}
                >
                  {scheme.is_default && <Lock className="h-3 w-3" />}
                  {scheme.name}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Temperature slider */}
      {!useCustomPrompt && selectedSchemeId && (
        <div className="space-y-1.5">
          <Label className="text-xs text-muted-foreground">
            {t("temperature")}: {temperature.toFixed(1)}
          </Label>
          <input
            type="range"
            min={0}
            max={2}
            step={0.1}
            value={temperature}
            onChange={(e) => setTemperature(parseFloat(e.target.value))}
            className="w-full max-w-xs accent-primary h-1.5 cursor-pointer"
            disabled={isDefaultScheme}
          />
        </div>
      )}

      {/* Block editor */}
      {!useCustomPrompt && selectedSchemeId && (
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <Label className="text-xs text-muted-foreground">{t("fillPrompt")}</Label>
            {isDefaultScheme && (
              <span className="flex items-center gap-1 text-[10px] text-muted-foreground">
                <Lock className="h-3 w-3" />
                {t("defaultSchemeReadonly")}
              </span>
            )}
          </div>
          {!hasBlocks && (
            <p className="text-xs text-muted-foreground py-2">{t("blockEmpty")}</p>
          )}
          {blocks.map((block) => (
            <BlockCard
              key={block.id}
              block={block}
              onRefresh={refreshSchemes}
              readOnly={isDefaultScheme}
            />
          ))}
          {!isDefaultScheme && (
            <AddBlockButton schemeId={selectedSchemeId} onCreated={refreshSchemes} />
          )}
        </div>
      )}

      {/* Generate button */}
      <Button
        variant="ghost"
        size="sm"
        className="gap-1.5 text-xs text-muted-foreground h-7"
        onClick={handleClick}
        disabled={generating || (useCustomPrompt) || (!useCustomPrompt && !selectedSchemeId)}
      >
        {generating ? <Loader2 className="h-3 w-3 animate-spin" /> : <Sparkles className="h-3 w-3" />}
        {generating ? t("generating") : t("aiTableFill")}
      </Button>

      <TableFillPreview
        open={previewOpen && !!response}
        onOpenChange={(open) => { if (!open) handleClose(); }}
        response={response}
        onApply={handleApply}
        applying={applying}
        applyResult={applyResult}
        error={error}
      />
    </div>
  );
}

function BlockCard({
  block,
  onRefresh,
  readOnly = false,
}: {
  block: TableFillSchemeBlock;
  onRefresh: () => Promise<void>;
  readOnly?: boolean;
}) {
  const t = useTranslations("memory");
  const [expanded, setExpanded] = useState(false);
  const [saving, setSaving] = useState(false);
  const [title, setTitle] = useState(block.title);
  const [role, setRole] = useState(block.role);
  const [content, setContent] = useState(block.content);
  const [enabled, setEnabled] = useState(block.enabled);

  // Sync local state when block changes from server
  useEffect(() => {
    setTitle(block.title);
    setRole(block.role);
    setContent(block.content);
    setEnabled(block.enabled);
  }, [block]);

  const roleLabel: Record<string, string> = {
    system: t("roleSystem"),
    user: t("roleUser"),
    assistant: t("roleAssistant"),
  };

  async function handleSave() {
    setSaving(true);
    try {
      await updateSchemeBlock(block.id, { role, title, content, enabled });
      await onRefresh();
      setExpanded(false);
    } finally {
      setSaving(false);
    }
  }

  async function handleToggleEnabled(checked: boolean) {
    setEnabled(checked);
    await updateSchemeBlock(block.id, { enabled: checked });
    await onRefresh();
  }

  async function handleDelete() {
    if (!confirm(t("deleteBlockConfirm"))) return;
    await deleteSchemeBlock(block.id);
    await onRefresh();
  }

  return (
    <div className={`rounded-md border ${!enabled ? "opacity-50" : ""}`}>
      {/* Collapsed header */}
      <div
        className="flex items-center gap-2 p-2.5 cursor-pointer hover:bg-muted/50 transition-colors"
        onClick={() => setExpanded(!expanded)}
      >
        {expanded ? (
          <ChevronDown className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
        ) : (
          <ChevronRight className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
        )}
        <Badge variant="outline" className="text-[10px] px-1.5 py-0 shrink-0">
          {roleLabel[block.role] ?? block.role}
        </Badge>
        <span className="text-sm truncate flex-1">{block.title}</span>
        {!readOnly && (
          <Switch
            checked={enabled}
            onCheckedChange={handleToggleEnabled}
            onClick={(e) => e.stopPropagation()}
            className="shrink-0 scale-75"
          />
        )}
        {!readOnly && (
          <Button
            variant="ghost"
            size="icon"
            className="h-6 w-6 shrink-0 text-muted-foreground hover:text-destructive"
            onClick={(e) => { e.stopPropagation(); handleDelete(); }}
          >
            <Trash2 className="h-3 w-3" />
          </Button>
        )}
      </div>

      {/* Expanded editor */}
      {expanded && (
        <div className="border-t p-2.5 space-y-2">
          <div className="grid gap-2 grid-cols-[100px_1fr]">
            <div className="space-y-1">
              <Label className="text-xs text-muted-foreground">{t("blockRole")}</Label>
              <Select value={role} onValueChange={setRole} disabled={readOnly}>
                <SelectTrigger className="h-8 text-xs">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {ROLE_OPTIONS.map((r) => (
                    <SelectItem key={r} value={r}>{roleLabel[r] ?? r}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label className="text-xs text-muted-foreground">{t("blockTitle")}</Label>
              <Input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder={t("blockTitlePlaceholder")}
                className="h-8 text-xs"
                disabled={readOnly}
              />
            </div>
          </div>

          <div className="space-y-1">
            <Label className="text-xs text-muted-foreground">{t("blockContent")}</Label>
            <Textarea
              className="min-h-32 font-mono text-xs"
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder={t("blockContentPlaceholder")}
              readOnly={readOnly}
            />
            <p className="text-[10px] text-muted-foreground">
              {"{character_name}"} {"{character_persona}"} {"{table_desc}"}
            </p>
          </div>

          {!readOnly && (
            <div className="flex justify-end">
              <Button size="sm" onClick={handleSave} disabled={saving || !title.trim() || !content.trim()}>
                {saving ? <Loader2 className="h-3 w-3 animate-spin mr-1" /> : null}
                {t("saveScheme")}
              </Button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function AddBlockButton({
  schemeId,
  onCreated,
}: {
  schemeId: string;
  onCreated: () => Promise<void>;
}) {
  const t = useTranslations("memory");
  const [adding, setAdding] = useState(false);

  async function handleAdd() {
    setAdding(true);
    try {
      await createSchemeBlock(schemeId, {
        role: "system",
        title: "New Block",
        content: "",
        enabled: true,
        order_no: 999,
      });
      await onCreated();
    } finally {
      setAdding(false);
    }
  }

  return (
    <Button
      variant="outline"
      size="sm"
      className="w-full gap-1.5"
      onClick={handleAdd}
      disabled={adding}
    >
      {adding ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
      {t("addBlock")}
    </Button>
  );
}
