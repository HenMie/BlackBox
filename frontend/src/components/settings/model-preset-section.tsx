"use client";

import { useCallback, useState } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Plus, Pencil, Trash2, CheckCircle, XCircle } from "lucide-react";
import {
  useModelPresets,
  deleteModelPreset,
  validatePreset,
  type ModelPreset,
} from "@/hooks/use-model-presets";
import { ModelPresetDialog } from "./model-preset-dialog";

const PRESET_TYPE_LABEL_KEYS: Record<string, string> = {
  text: "typeText",
  embedding: "typeEmbedding",
  image_generation: "typeImageGeneration",
  rerank: "typeRerank",
};

export function ModelPresetSection({ onPresetsChanged }: { onPresetsChanged?: () => void } = {}) {
  const { presets, loading, error, refresh } = useModelPresets();
  const t = useTranslations("modelPresets");
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingPreset, setEditingPreset] = useState<ModelPreset | null>(null);

  const handleRefresh = useCallback(() => {
    refresh();
    onPresetsChanged?.();
  }, [refresh, onPresetsChanged]);

  function handleAdd() {
    setEditingPreset(null);
    setDialogOpen(true);
  }

  function handleEdit(preset: ModelPreset) {
    setEditingPreset(preset);
    setDialogOpen(true);
  }

  if (loading) {
    return <p className="text-sm text-muted-foreground">{t("validating")}</p>;
  }

  return (
    <section className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-medium">{t("title")}</h2>
        </div>
        <Button variant="outline" size="sm" onClick={handleAdd}>
          <Plus className="size-4 mr-1" />
          {t("add")}
        </Button>
      </div>

      {presets.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("noPresets")}</p>
      ) : (
        <div className="space-y-2">
          {presets.map((preset) => (
            <PresetCard
              key={preset.id}
              preset={preset}
              onEdit={() => handleEdit(preset)}
              onDeleted={handleRefresh}
              onValidated={handleRefresh}
            />
          ))}
        </div>
      )}

      {error && <p className="text-xs text-destructive">{error}</p>}

      <ModelPresetDialog
        open={dialogOpen}
        onOpenChange={setDialogOpen}
        preset={editingPreset}
        onSaved={handleRefresh}
      />
    </section>
  );
}

function PresetCard({
  preset,
  onEdit,
  onDeleted,
  onValidated,
}: {
  preset: ModelPreset;
  onEdit: () => void;
  onDeleted: () => void;
  onValidated: () => void;
}) {
  const t = useTranslations("modelPresets");
  const [validating, setValidating] = useState(false);
  const [deleting, setDeleting] = useState(false);

  async function handleValidate() {
    setValidating(true);
    try {
      const result = await validatePreset(preset.id);
      onValidated();
      if (result.is_valid) {
        toast.success(t("validateSuccess"));
      } else {
        toast.error(t("invalid"));
      }
    } catch {
      toast.error(t("validateFailed"));
    } finally {
      setValidating(false);
    }
  }

  async function handleDelete() {
    if (!confirm(t("deleteConfirm"))) return;
    setDeleting(true);
    try {
      await deleteModelPreset(preset.id);
      onDeleted();
    } catch {
      toast.error(t("deleteFailed"));
    } finally {
      setDeleting(false);
    }
  }

  return (
    <Card>
      <CardContent className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 py-3 px-4">
        <div className="flex items-center gap-3 min-w-0">
          <span className="font-medium text-sm truncate">{preset.name}</span>
          <Badge variant="secondary" className="text-xs shrink-0">
            {preset.provider}
          </Badge>
          <Badge variant="outline" className="text-xs shrink-0">
            {t(PRESET_TYPE_LABEL_KEYS[preset.preset_type] ?? "typeText")}
          </Badge>
          <code className="text-xs text-muted-foreground truncate">{preset.model_name}</code>
          {preset.is_valid ? (
            <CheckCircle className="size-3.5 text-green-500 shrink-0" />
          ) : (
            <XCircle className="size-3.5 text-destructive shrink-0" />
          )}
        </div>
        <div className="flex items-center gap-1 shrink-0">
          <Button variant="ghost" size="sm" onClick={onEdit}>
            <Pencil className="size-3.5" />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={handleValidate}
            disabled={validating}
          >
            {validating ? "..." : t("validate")}
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className="text-destructive"
            onClick={handleDelete}
            disabled={deleting}
          >
            <Trash2 className="size-3.5" />
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
