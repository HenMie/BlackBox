"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Sparkles, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  createTableFillScheme,
  deleteTableFillScheme,
  duplicateTableFillScheme,
  updateTableFillScheme,
  useTableFill,
  useTableFillSchemes,
} from "@/hooks/use-table-fill";
import { TableFillPreview } from "@/components/memory/table-fill-preview";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

const DEFAULT_FILL_PROMPT = `你是一个记忆管理助手。你的任务是根据角色设定和对话记录，分析并生成记忆表格的填充/更新/删除指令。
## 角色信息
- 名称: {character_name}
- 人设: {character_persona}

## 可操作的记忆表格
{table_desc}

## 输出格式要求
你必须输出严格的 JSON，格式如下：
~~~json
{
  "thought": "你的分析思路（简要说明为什么要做这些操作）",
  "instructions": [
    {
      "op": "insert",
      "table": "表名",
      "data": {
        "typed_field_name": "值",
        "content": {"key": "value"}
      }
    },
    {
      "op": "update",
      "table": "表名",
      "record_id": "要更新的记录UUID",
      "data": {
        "typed_field_name": "新值",
        "content": {"key": "value"}
      }
    },
    {
      "op": "delete",
      "table": "表名",
      "record_id": "要删除的记录UUID"
    }
  ]
}
~~~

## 规则
1. single-row 表(world_anchor, mental_state) 如果已有记录就用 update，没有就用 insert
2. update 和 delete 必须提供 record_id（从当前数据中获取）
3. insert 时不需要 record_id
4. content 字段是 JSONB 自由字段，可以存放任意结构化数据
5. 对于 update 操作，data 中只需包含要修改的字段
6. 不要做无意义的操作，只在确实需要时才生成指令
7. 如果没有需要操作的内容，返回空的 instructions 数组`;

const CUSTOM_VALUE = "__custom__";
const SCHEME_NAME_INPUT_ID = "table-fill-scheme-name-input";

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
  const [promptText, setPromptText] = useState(DEFAULT_FILL_PROMPT);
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

  useEffect(() => {
    refreshSchemes();
  }, [refreshSchemes]);

  useEffect(() => {
    if (schemes.length === 0) {
      setUseCustomPrompt(true);
      setSelectedSchemeId(null);
      if (!promptText.trim()) {
        setPromptText(DEFAULT_FILL_PROMPT);
      }
      return;
    }

    if (useCustomPrompt) {
      return;
    }

    if (!selectedSchemeId || !schemes.some((item) => item.id === selectedSchemeId)) {
      const first = schemes[0];
      setSelectedSchemeId(first.id);
      setSchemeName(first.name);
      setPromptText(first.prompt_text);
    }
  }, [schemes, selectedSchemeId, promptText, useCustomPrompt]);

  useEffect(() => {
    if (!selectedScheme || useCustomPrompt) {
      return;
    }
    setSchemeName(selectedScheme.name);
    setPromptText(selectedScheme.prompt_text);
  }, [selectedScheme, useCustomPrompt]);

  useEffect(() => {
    if (!recentlyDuplicatedSchemeId) {
      return;
    }

    const node = schemeItemRefs.current[recentlyDuplicatedSchemeId];
    if (node) {
      node.scrollIntoView({
        behavior: "smooth",
        block: "nearest",
        inline: "center",
      });
    }

    const timer = window.setTimeout(() => {
      setRecentlyDuplicatedSchemeId(null);
    }, 1800);

    return () => window.clearTimeout(timer);
  }, [recentlyDuplicatedSchemeId, schemes]);

  async function handleClick() {
    await generate({
      conversationId,
      schemeId: useCustomPrompt ? null : selectedSchemeId,
      promptText,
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
    if (!schemeName.trim() || !promptText.trim()) return;
    setSavingScheme(true);
    try {
      const created = await createTableFillScheme({
        name: schemeName.trim(),
        prompt_text: promptText.trim(),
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
    if (!selectedSchemeId || !schemeName.trim() || !promptText.trim()) return;
    setSavingScheme(true);
    try {
      await updateTableFillScheme(selectedSchemeId, {
        name: schemeName.trim(),
        prompt_text: promptText.trim(),
      });
      await refreshSchemes();
    } finally {
      setSavingScheme(false);
    }
  }

  async function handleDeleteScheme() {
    if (!selectedSchemeId) return;
    if (!confirm(t("schemeDeleteConfirm"))) return;
    setSavingScheme(true);
    try {
      await deleteTableFillScheme(selectedSchemeId);
      setUseCustomPrompt(true);
      setSelectedSchemeId(null);
      setSchemeName("");
      setPromptText(DEFAULT_FILL_PROMPT);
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
      setPromptText(duplicated.prompt_text);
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

  return (
    <div className="w-full space-y-3 rounded-md border p-3">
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
            disabled={savingScheme}
          />
        </div>

        <Button
          variant="outline"
          onClick={!useCustomPrompt && selectedSchemeId ? handleSaveScheme : handleCreateScheme}
          disabled={savingScheme || !schemeName.trim() || !promptText.trim()}
        >
          {savingScheme ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
          {!useCustomPrompt && selectedSchemeId ? t("saveScheme") : t("createScheme")}
        </Button>

        <Button
          variant="outline"
          onClick={handleDeleteScheme}
          disabled={useCustomPrompt || !selectedSchemeId || savingScheme}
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
                  ref={(el) => {
                    schemeItemRefs.current[scheme.id] = el;
                  }}
                  type="button"
                  onClick={() => {
                    setUseCustomPrompt(false);
                    setSelectedSchemeId(scheme.id);
                  }}
                  className={[
                    "shrink-0 rounded-full border px-3 py-1.5 text-xs transition-colors",
                    selected ? "border-primary bg-primary/10 text-primary" : "border-border text-muted-foreground hover:text-foreground",
                    highlighted ? "ring-2 ring-primary/60" : "",
                  ].join(" ")}
                >
                  {scheme.name}
                </button>
              );
            })}
          </div>
        </div>
      )}

      <div className="space-y-1.5">
        <Label className="text-xs text-muted-foreground">{t("fillPrompt")}</Label>
        <Textarea
          className="min-h-44 font-mono text-xs"
          value={promptText}
          onChange={(e) => setPromptText(e.target.value)}
          placeholder={t("fillPromptPlaceholder")}
        />
      </div>

      <Button
        variant="ghost"
        size="sm"
        className="gap-1.5 text-xs text-muted-foreground h-7"
        onClick={handleClick}
        disabled={generating || !promptText.trim()}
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
