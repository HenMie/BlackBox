"use client";

import { useState } from "react";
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
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useTemplates, createTemplate } from "@/hooks/use-prompts";

interface PromptSchemeSelectorProps {
  scope: "chat" | "diary" | "moment";
  value: string | null;
  onChange: (id: string | null) => void;
  label: string;
}

const NONE_VALUE = "__none__";

export function PromptSchemeSelector({
  scope,
  value,
  onChange,
  label,
}: PromptSchemeSelectorProps) {
  const t = useTranslations("character");
  const { templates, loading, refresh } = useTemplates(scope);
  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [creating, setCreating] = useState(false);

  const handleValueChange = (val: string) => {
    if (val === NONE_VALUE) {
      onChange(null);
    } else {
      onChange(val);
    }
  };

  const handleCreate = async () => {
    if (!newName.trim()) return;
    setCreating(true);
    try {
      const tpl = await createTemplate({
        name: newName.trim(),
        scope,
        is_active: false,
      });
      await refresh();
      onChange(tpl.id);
      setCreateOpen(false);
      setNewName("");
    } catch {
      // ignore
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="space-y-2">
      <Label className="text-sm font-medium">{label}</Label>
      <div className="flex items-center gap-2">
        <Select
          value={value ?? NONE_VALUE}
          onValueChange={handleValueChange}
          disabled={loading}
        >
          <SelectTrigger className="flex-1">
            <SelectValue placeholder={t("selectScheme")} />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={NONE_VALUE}>
              {t("noScheme")}
            </SelectItem>
            {templates.map((tpl) => (
              <SelectItem key={tpl.id} value={tpl.id}>
                {tpl.name}
                {tpl.bound_character_count > 0 && (
                  <span className="ml-2 text-xs text-muted-foreground">
                    ({tpl.bound_character_count})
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
          onClick={() => setCreateOpen(true)}
          className="shrink-0"
        >
          <Plus className="size-4" />
        </Button>
      </div>

      {/* Create new scheme dialog */}
      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t("schemeCreateTitle")}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3 py-2">
            <div className="space-y-1">
              <Label>{t("schemeName")}</Label>
              <Input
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
            >
              {creating ? "..." : t("createScheme")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
