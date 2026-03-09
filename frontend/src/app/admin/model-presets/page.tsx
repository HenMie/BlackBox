"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { CheckCircle, Pencil, Plus, Trash2, XCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ModelTaskDefaultsSection } from "@/components/admin/model-task-defaults-section";
import { ModelPresetDialog } from "@/components/settings/model-preset-dialog";
import {
  deleteAdminModelPreset,
  useAdminModelPresets,
  validateAdminPreset,
} from "@/hooks/use-admin-model-presets";
import { type ModelPreset } from "@/hooks/use-model-presets";

const PRESET_TYPE_LABEL_KEYS: Record<string, string> = {
  text: "typeText",
  embedding: "typeEmbedding",
  image_generation: "typeImageGeneration",
  rerank: "typeRerank",
};

function formatPrice(value: number): string {
  const formatted = Number(value).toFixed(6).replace(/0+$/, "").replace(/\.$/, "");
  return formatted || "0";
}

export default function AdminModelPresetsPage() {
  const t = useTranslations("admin.modelPresets");
  const { presets, loading, error, refresh } = useAdminModelPresets();
  const [presetsVersion, setPresetsVersion] = useState(0);

  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingPreset, setEditingPreset] = useState<ModelPreset | null>(null);
  const [validatingId, setValidatingId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  async function refreshPresets() {
    await refresh();
    setPresetsVersion((value) => value + 1);
  }

  function handleAdd() {
    setEditingPreset(null);
    setDialogOpen(true);
  }

  function handleEdit(preset: ModelPreset) {
    setEditingPreset(preset);
    setDialogOpen(true);
  }

  async function handleValidate(preset: ModelPreset) {
    setValidatingId(preset.id);

    try {
      const result = await validateAdminPreset(preset.id);
      await refresh();

      if (result.is_valid) {
        toast.success(result.message || t("validateSuccess"));
      } else {
        toast.error(result.message || t("invalid"));
      }
    } catch {
      toast.error(t("validateFailed"));
    } finally {
      setValidatingId(null);
    }
  }

  async function handleDelete(preset: ModelPreset) {
    if (!confirm(t("deleteConfirm", { name: preset.name }))) {
      return;
    }

    setDeletingId(preset.id);

    try {
      await deleteAdminModelPreset(preset.id);
      await refreshPresets();
      toast.success(t("deleteSuccess"));
    } catch {
      toast.error(t("deleteFailed"));
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-4 p-4 md:p-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t("title")}</h1>
          <p className="text-sm text-muted-foreground">{t("description")}</p>
        </div>
        <Button size="sm" className="gap-1.5" onClick={handleAdd}>
          <Plus className="size-4" />
          {t("add")}
        </Button>
      </div>

      {loading ? (
        <div className="space-y-2">
          {Array.from({ length: 3 }).map((_, index) => (
            <Card key={index} className="border-border/50 bg-card/50 backdrop-blur-sm">
              <CardContent className="px-4 py-3">
                <Skeleton className="mb-2 h-5 w-56" />
                <Skeleton className="mb-3 h-4 w-72" />
                <Skeleton className="h-8 w-40" />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : presets.length === 0 ? (
        <Card className="border-dashed border-border/60 bg-card/30">
          <CardContent className="py-10 text-center text-sm text-muted-foreground">
            {t("noPresets")}
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-2">
          {presets.map((preset) => (
            <Card key={preset.id} className="border-border/50 bg-card/50 backdrop-blur-sm">
              <CardContent className="flex flex-col gap-3 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0 space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="truncate text-sm font-medium">{preset.name}</span>
                    <Badge variant="secondary" className="shrink-0 text-xs">
                      {preset.provider}
                    </Badge>
                    <Badge variant="outline" className="shrink-0 text-xs">
                      {t(PRESET_TYPE_LABEL_KEYS[preset.preset_type] ?? "typeText")}
                    </Badge>
                    <Badge
                      variant="outline"
                      className={preset.is_valid
                        ? "shrink-0 border-green-500/40 text-xs text-green-600 dark:text-green-400"
                        : "shrink-0 border-destructive/40 text-xs text-destructive"
                      }
                    >
                      {preset.is_valid ? (
                        <CheckCircle className="mr-1 size-3.5" />
                      ) : (
                        <XCircle className="mr-1 size-3.5" />
                      )}
                      {preset.is_valid ? t("valid") : t("invalid")}
                    </Badge>
                  </div>
                  <p className="break-all text-xs text-muted-foreground">
                    {t("modelName")}: <code>{preset.model_name}</code>
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {t("priceSummary", {
                      input: formatPrice(preset.input_price_per_million),
                      cached: formatPrice(preset.cached_input_price_per_million),
                      output: formatPrice(preset.output_price_per_million),
                    })}
                  </p>
                </div>

                <div className="flex shrink-0 items-center gap-1">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => handleValidate(preset)}
                    disabled={validatingId === preset.id}
                  >
                    {validatingId === preset.id ? t("validating") : t("validate")}
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => handleEdit(preset)}
                    title={t("edit")}
                  >
                    <Pencil className="size-4" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="text-destructive"
                    onClick={() => handleDelete(preset)}
                    disabled={deletingId === preset.id}
                    title={t("delete")}
                  >
                    <Trash2 className="size-4" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {error && <p className="text-xs text-destructive">{error}</p>}

      <ModelTaskDefaultsSection
        presets={presets}
        presetsVersion={presetsVersion}
      />

      <ModelPresetDialog
        open={dialogOpen}
        onOpenChange={setDialogOpen}
        preset={editingPreset}
        onSaved={refreshPresets}
      />
    </div>
  );
}
