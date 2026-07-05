"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { Copy, Loader2, Lock } from "lucide-react";
import { type TemplateWithBlocks } from "@/hooks/use-prompts";
import { filterPresetsByType, useModelPresets } from "@/hooks/use-model-presets";
import { Badge } from "@/components/ui/badge";

interface EditorHeaderProps {
  template: TemplateWithBlocks;
  boundCharacters: Array<{
    id: string;
    name: string;
    avatar_url: string | null;
  }>;
  readOnly?: boolean;
  onNameChange: (name: string) => void;
  onScopeChange: (scope: string) => void;
  onDuplicate: () => void;
  duplicateBusy?: boolean;
  onTemplateUpdate: (fields: Record<string, unknown>) => void;
}

const SCOPES = ["chat", "diary", "moment"] as const;
const REASONING_EFFORTS = ["low", "medium", "high"] as const;

export function EditorHeader({
  template,
  boundCharacters,
  readOnly,
  onNameChange,
  onScopeChange,
  onDuplicate,
  duplicateBusy = false,
  onTemplateUpdate,
}: EditorHeaderProps) {
  const [editing, setEditing] = useState(false);
  const [nameValue, setNameValue] = useState(template.name);
  const inputRef = useRef<HTMLInputElement>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout>>(null);
  const t = useTranslations("prompts");
  const scopeLabels = t.raw("scopes") as Record<string, string>;
  const { presets } = useModelPresets();
  const textPresets = filterPresetsByType(presets, "text");

  const debouncedUpdate = useCallback(
    (fields: Record<string, unknown>) => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
      debounceRef.current = setTimeout(() => {
        onTemplateUpdate(fields);
      }, 300);
    },
    [onTemplateUpdate]
  );

  useEffect(() => {
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, []);

  // Auto-focus input when entering edit mode
  useEffect(() => {
    if (editing) {
      inputRef.current?.focus();
      inputRef.current?.select();
    }
  }, [editing]);

  function handleSave() {
    const trimmed = nameValue.trim();
    if (trimmed && trimmed !== template.name) {
      onNameChange(trimmed);
    }
    setEditing(false);
  }

  function handleKeyDown(e: React.KeyboardEvent) {
    if (e.key === "Enter") {
      handleSave();
    } else if (e.key === "Escape") {
      setNameValue(template.name);
      setEditing(false);
    }
  }

  const visibleChars = boundCharacters.slice(0, 3);
  const hiddenChars = boundCharacters.slice(3);
  const extraCount = hiddenChars.length;
  const editTemplateNameLabel = t("editTemplateNameFor", { name: template.name });
  const templateNameFieldLabel = t("templateNameFor", { name: template.name });
  const duplicateTemplateLabel = duplicateBusy
    ? t("duplicatingTemplate")
    : t("duplicateTemplateFor", { name: template.name });
  const moreBoundCharactersLabel =
    extraCount > 0
      ? t("moreBoundCharactersFor", {
          count: extraCount,
          name: template.name,
          names: hiddenChars.map((char) => char.name).join(", "),
        })
      : "";
  const scopeLabel = t("scopeFor", { name: template.name });
  const modelPresetLabel = t("editor.modelPresetFor", { name: template.name });
  const temperatureLabel = t("editor.temperatureFor", { name: template.name });
  const topPLabel = t("editor.topPFor", { name: template.name });
  const maxTokensLabel = t("editor.maxTokensFor", { name: template.name });
  const reasoningEffortLabel = t("editor.reasoningEffortFor", { name: template.name });
  const enableThinkingLabel = t("editor.enableThinkingFor", { name: template.name });

  return (
    <div className="space-y-3">
      {/* Row 1: Name + Scope + Right-side buttons (existing) */}
      <div className="flex items-center gap-3 flex-wrap">
        {/* Name - inline edit */}
        {editing && !readOnly ? (
          <Input
            ref={inputRef}
            className="h-8 w-64 text-sm"
            aria-label={templateNameFieldLabel}
            title={templateNameFieldLabel}
            value={nameValue}
            onChange={(e) => setNameValue(e.target.value)}
            onKeyDown={handleKeyDown}
            onBlur={handleSave}
          />
        ) : (
          <h1 className="text-lg font-semibold">
            {readOnly ? (
              template.name
            ) : (
              <button
                type="button"
                className="rounded-sm text-left transition-colors hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                onClick={() => {
                  setNameValue(template.name);
                  setEditing(true);
                }}
                aria-label={editTemplateNameLabel}
                title={editTemplateNameLabel}
              >
                {template.name}
              </button>
            )}
          </h1>
        )}

        {readOnly && (
          <Badge variant="secondary" className="text-xs shrink-0 gap-1">
            <Lock aria-hidden="true" className="size-3" />
            {t("defaultTemplate")}
          </Badge>
        )}

        {/* Scope selector */}
        <Select value={template.scope} onValueChange={onScopeChange} disabled={readOnly}>
          <SelectTrigger
            className="h-7 w-auto text-xs"
            aria-label={scopeLabel}
            title={scopeLabel}
          >
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {SCOPES.map((s) => (
              <SelectItem key={s} value={s}>
                {scopeLabels[s] ?? s}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        {/* Right side */}
        <div className="ml-auto flex items-center gap-2">
          {/* Avatar group */}
          {boundCharacters.length > 0 && (
            <TooltipProvider>
              <div className="flex items-center -space-x-1.5">
                {visibleChars.map((char) => (
                  <Tooltip key={char.id}>
                    <TooltipTrigger asChild>
                      <Avatar className="h-6 w-6 border-2 border-background">
                        <AvatarImage src={char.avatar_url ?? undefined} />
                        <AvatarFallback className="text-[10px]">
                          {char.name[0]?.toUpperCase()}
                        </AvatarFallback>
                      </Avatar>
                    </TooltipTrigger>
                    <TooltipContent>
                      <p className="text-xs">{char.name}</p>
                    </TooltipContent>
                  </Tooltip>
                ))}
                {extraCount > 0 && (
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <div
                        role="img"
                        aria-label={moreBoundCharactersLabel}
                        title={moreBoundCharactersLabel}
                        className="flex items-center justify-center h-6 w-6 rounded-full bg-muted border-2 border-background text-[10px] font-medium"
                      >
                        +{extraCount}
                      </div>
                    </TooltipTrigger>
                    <TooltipContent>
                      <p className="text-xs">{moreBoundCharactersLabel}</p>
                    </TooltipContent>
                  </Tooltip>
                )}
              </div>
            </TooltipProvider>
          )}

          {/* Duplicate button */}
          <Button
            variant="outline"
            size="sm"
            onClick={onDuplicate}
            disabled={duplicateBusy}
            aria-busy={duplicateBusy}
            aria-label={duplicateTemplateLabel}
            title={duplicateTemplateLabel}
          >
            {duplicateBusy ? (
              <Loader2 aria-hidden="true" className="size-3.5 mr-1 animate-spin" />
            ) : (
              <Copy aria-hidden="true" className="size-3.5 mr-1" />
            )}
            {duplicateBusy ? t("duplicatingTemplate") : t("duplicate")}
          </Button>
        </div>
      </div>

      {/* Row 2: Model configuration */}
      <div className="flex items-center gap-x-4 gap-y-2 flex-wrap text-sm">
        {/* Model Preset */}
        <div className="flex items-center gap-1.5">
          <Label className="text-xs text-muted-foreground whitespace-nowrap">
            {t("editor.modelPreset")}
          </Label>
          <Select
            value={template.model_preset_id ?? "__none__"}
            disabled={readOnly}
            onValueChange={(v) =>
              debouncedUpdate({
                model_preset_id: v === "__none__" ? null : v,
              })
            }
          >
            <SelectTrigger
              className="h-7 w-40 text-xs"
              aria-label={modelPresetLabel}
              title={modelPresetLabel}
            >
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="__none__">--</SelectItem>
              {textPresets.map((p) => (
                <SelectItem key={p.id} value={p.id}>
                  {p.name} ({p.model_name})
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        {/* Temperature */}
        <div className="flex items-center gap-1.5">
          <Label className="text-xs text-muted-foreground whitespace-nowrap">
            {t("editor.temperature")}
          </Label>
          <input
            type="range"
            aria-label={temperatureLabel}
            title={temperatureLabel}
            min={0}
            max={2}
            step={0.1}
            value={template.temperature}
            disabled={readOnly}
            onChange={(e) =>
              debouncedUpdate({ temperature: parseFloat(e.target.value) })
            }
            className="w-20 h-1.5 accent-primary"
          />
          <span className="text-xs tabular-nums w-7 text-center">
            {template.temperature.toFixed(1)}
          </span>
        </div>

        {/* Top P */}
        <div className="flex items-center gap-1.5">
          <Label className="text-xs text-muted-foreground whitespace-nowrap">
            {t("editor.topP")}
          </Label>
          <input
            type="range"
            aria-label={topPLabel}
            title={topPLabel}
            min={0}
            max={1}
            step={0.05}
            value={template.top_p}
            disabled={readOnly}
            onChange={(e) =>
              debouncedUpdate({ top_p: parseFloat(e.target.value) })
            }
            className="w-20 h-1.5 accent-primary"
          />
          <span className="text-xs tabular-nums w-7 text-center">
            {template.top_p.toFixed(2)}
          </span>
        </div>

        {/* Max Tokens */}
        <div className="flex items-center gap-1.5">
          <Label className="text-xs text-muted-foreground whitespace-nowrap">
            {t("editor.maxTokens")}
          </Label>
          <Input
            type="number"
            aria-label={maxTokensLabel}
            title={maxTokensLabel}
            min={1}
            className="h-7 w-24 text-xs"
            value={template.max_tokens}
            disabled={readOnly}
            onChange={(e) =>
              debouncedUpdate({ max_tokens: parseInt(e.target.value, 10) || 0 })
            }
          />
        </div>

        {/* Reasoning Effort */}
        <div className="flex items-center gap-1.5">
          <Label className="text-xs text-muted-foreground whitespace-nowrap">
            {t("editor.reasoningEffort")}
          </Label>
          <Select
            value={template.reasoning_effort ?? "__none__"}
            disabled={readOnly}
            onValueChange={(v) =>
              debouncedUpdate({
                reasoning_effort: v === "__none__" ? null : v,
              })
            }
          >
            <SelectTrigger
              className="h-7 w-24 text-xs"
              aria-label={reasoningEffortLabel}
              title={reasoningEffortLabel}
            >
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="__none__">--</SelectItem>
              {REASONING_EFFORTS.map((r) => (
                <SelectItem key={r} value={r}>
                  {r}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        {/* Enable Thinking */}
        <div className="flex items-center gap-1.5">
          <Label className="text-xs text-muted-foreground whitespace-nowrap">
            {t("editor.enableThinking")}
          </Label>
          <Switch
            checked={template.enable_thinking}
            disabled={readOnly}
            aria-label={enableThinkingLabel}
            title={enableThinkingLabel}
            onCheckedChange={(checked) =>
              debouncedUpdate({ enable_thinking: checked })
            }
          />
        </div>
      </div>
    </div>
  );
}
