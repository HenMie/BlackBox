"use client";

import { useState, useRef, useEffect } from "react";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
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
import { Copy } from "lucide-react";
import { type TemplateWithBlocks } from "@/hooks/use-prompts";

interface EditorHeaderProps {
  template: TemplateWithBlocks;
  boundCharacters: Array<{
    id: string;
    name: string;
    avatar_url: string | null;
  }>;
  onNameChange: (name: string) => void;
  onScopeChange: (scope: string) => void;
  onDuplicate: () => void;
}

const SCOPES = ["chat", "diary", "moment"] as const;

export function EditorHeader({
  template,
  boundCharacters,
  onNameChange,
  onScopeChange,
  onDuplicate,
}: EditorHeaderProps) {
  const [editing, setEditing] = useState(false);
  const [nameValue, setNameValue] = useState(template.name);
  const inputRef = useRef<HTMLInputElement>(null);
  const t = useTranslations("prompts");
  const scopeLabels = t.raw("scopes") as Record<string, string>;

  // Sync name when template changes
  useEffect(() => {
    setNameValue(template.name);
    setEditing(false);
  }, [template.id, template.name]);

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
  const extraCount = Math.max(0, boundCharacters.length - 3);

  return (
    <div className="flex items-center gap-3 flex-wrap">
      {/* Name - inline edit */}
      {editing ? (
        <Input
          ref={inputRef}
          className="h-8 w-64 text-sm"
          value={nameValue}
          onChange={(e) => setNameValue(e.target.value)}
          onKeyDown={handleKeyDown}
          onBlur={handleSave}
        />
      ) : (
        <h1
          className="text-lg font-semibold cursor-pointer hover:text-primary transition-colors"
          onClick={() => {
            setNameValue(template.name);
            setEditing(true);
          }}
        >
          {template.name}
        </h1>
      )}

      {/* Scope selector */}
      <Select value={template.scope} onValueChange={onScopeChange}>
        <SelectTrigger className="h-7 w-auto text-xs">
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
                <div className="flex items-center justify-center h-6 w-6 rounded-full bg-muted border-2 border-background text-[10px] font-medium">
                  +{extraCount}
                </div>
              )}
            </div>
          </TooltipProvider>
        )}

        {/* Duplicate button */}
        <Button variant="outline" size="sm" onClick={onDuplicate}>
          <Copy className="size-3.5 mr-1" />
          {t("duplicate")}
        </Button>
      </div>
    </div>
  );
}
