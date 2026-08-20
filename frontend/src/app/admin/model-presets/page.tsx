"use client";

import { useId, useRef, useState, type ReactNode } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { CheckCircle, Pencil, Plus, Trash2, XCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { ModelTaskDefaultsSection } from "@/components/admin/model-task-defaults-section";
import { HindsightEnvironmentSection } from "@/components/admin/hindsight-environment-section";
import { ModelCatalogSection } from "@/components/admin/model-catalog-section";
import { ModelPresetDialog } from "@/components/settings/model-preset-dialog";
import { deleteAdminModelPreset, useAdminModelPresets, validateAdminPreset } from "@/hooks/use-admin-model-presets";
import { type ModelPreset } from "@/hooks/use-model-presets";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";
import { ModelPresetPricingSummary } from "@/components/model-preset-pricing-summary";

const PRESET_TYPE_LABEL_KEYS: Record<string, string> = {
  text: "typeText",
  image_generation: "typeImageGeneration",
};

function ModelPresetInlineAlert({
  title,
  detail,
  action,
  className,
}: {
  title: string;
  detail: string;
  action?: ReactNode;
  className?: string;
}) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className={cn(
        "rounded-[1.25rem] border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm",
        className,
      )}
    >
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0">
          <p id={titleId} className="sr-only">{title}</p>
          <p id={detailId} className="break-words text-destructive">{detail}</p>
        </div>
        {action ? <div className="shrink-0">{action}</div> : null}
      </div>
    </div>
  );
}

export default function AdminModelPresetsPage() {
  const t = useTranslations("admin.modelPresets");
  const tc = useTranslations("common");
  const { presets, loading, error, refresh } = useAdminModelPresets();
  const [presetsVersion, setPresetsVersion] = useState(0);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingPreset, setEditingPreset] = useState<ModelPreset | null>(null);
  const [validatingId, setValidatingId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<ModelPreset | null>(null);
  const [deleteError, setDeleteError] = useState("");
  const validationSeqRef = useRef(0);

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
    const validationSeq = validationSeqRef.current + 1;
    validationSeqRef.current = validationSeq;
    setValidatingId(preset.id);
    try {
      const result = await validateAdminPreset(preset.id);
      if (validationSeqRef.current !== validationSeq) return;

      await refresh();
      if (result.is_valid) {
        toast.success(result.message || t("validateSuccess"));
      } else {
        toast.error(result.message || t("invalid"));
      }
    } catch (error) {
      if (validationSeqRef.current !== validationSeq) return;

      toast.error(resolveModelPresetActionError(error, t("validateFailed")));
    } finally {
      if (validationSeqRef.current !== validationSeq) return;

      setValidatingId(null);
    }
  }

  async function handleDelete() {
    if (!deleteTarget) return;
    const target = deleteTarget;
    setDeletingId(target.id);
    setDeleteError("");
    try {
      await deleteAdminModelPreset(target.id);
      await refreshPresets();
      setDeleteTarget(null);
      toast.success(t("deleteSuccess"));
    } catch (error) {
      const message = resolveModelPresetActionError(error, t("deleteFailed"));
      setDeleteError(message);
      toast.error(message);
    } finally {
      setDeletingId(null);
    }
  }

  function openDeleteDialog(preset: ModelPreset) {
    setDeleteError("");
    setDeleteTarget(preset);
  }

  const emptyLoadError = error && presets.length === 0;

  return (
    <div className="mx-auto max-w-6xl space-y-5 px-4 py-5 md:px-6 md:py-6">
      <section className="paper-panel paper-shell rounded-[1.75rem] border-transparent bg-paper/80 px-5 py-5 shadow-none">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div className="space-y-2">
            <p className="text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">
              模型方案册
            </p>
            <h1 className="text-2xl font-semibold tracking-[0.01em]">{t("title")}</h1>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">{t("description")}</p>
          </div>
          <Button size="sm" className="gap-1.5 self-start sm:self-auto" onClick={handleAdd}><Plus className="size-4" />{t("add")}</Button>
        </div>
      </section>

      <section className="paper-note rounded-[1.5rem] border-transparent px-4 py-4">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <p className="text-sm font-medium text-foreground">阅读顺序</p>
            <p className="mt-1 text-sm leading-6 text-muted-foreground">
              先看方案名、提供方与有效性，再往下看模型名和价格摘要；确认无误后再做验证、编辑或删除。
            </p>
          </div>
          <p className="text-xs leading-5 text-muted-foreground sm:max-w-56">
            页面底部还会继续承接任务默认模型，不需要跳页就能完成整套配置。
          </p>
        </div>
      </section>

      <ModelCatalogSection onPresetCreated={refreshPresets} />

      {loading && presets.length === 0 ? (
        <div className="space-y-3">{Array.from({ length: 3 }).map((_, index) => <Card key={index} className="rounded-[1.75rem] border-paper-border/25 bg-paper/80 shadow-none"><CardContent className="px-4 py-4"><Skeleton className="mb-2 h-5 w-56" /><Skeleton className="mb-3 h-4 w-72" /><Skeleton className="h-20 w-full" /></CardContent></Card>)}</div>
      ) : emptyLoadError ? (
        <ModelPresetInlineAlert
          title={t("loadFailed")}
          detail={error}
          className="rounded-[1.75rem] px-6 py-6"
          action={
            <Button variant="outline" size="sm" onClick={refresh}>
              {t("retryLoad")}
            </Button>
          }
        />
      ) : presets.length === 0 ? (
        <Card className="rounded-[1.75rem] border-dashed border-paper-border/30 bg-paper/74 shadow-none">
          <CardContent className="py-10 text-center">
            <p className="text-sm font-medium text-foreground">{t("noPresets")}</p>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">
              还没有可复用的管理员方案；新建后就能继续为不同任务类型指定默认模型。
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3" role="list" aria-label={t("presetList")}>
          {error ? (
            <ModelPresetInlineAlert
              title={t("loadFailed")}
              detail={error}
              action={
                <Button variant="outline" size="sm" onClick={refresh}>
                  {t("retryLoad")}
                </Button>
              }
            />
          ) : null}
          {loading ? (
            <p role="status" className="text-xs text-muted-foreground">{t("loading")}</p>
          ) : null}
          {presets.map((preset) => (
            <Card key={preset.id} className="rounded-[1.75rem] border-paper-border/25 bg-paper/80 shadow-none shadow-[0_20px_50px_oklch(0.31_0.03_55/0.06)]" role="listitem">
              <CardContent className="flex flex-col gap-4 px-4 py-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0 space-y-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="truncate text-sm font-medium">{preset.name}</span>
                    <Badge variant="secondary" className="shrink-0 text-xs">{preset.provider}</Badge>
                    <Badge variant="outline" className="shrink-0 text-xs">{t(PRESET_TYPE_LABEL_KEYS[preset.preset_type] ?? "typeText")}</Badge>
                    <Badge variant="outline" className={preset.is_valid ? "shrink-0 border-primary/20 bg-gold-soft/45 text-xs text-foreground" : "shrink-0 border-destructive/40 text-xs text-destructive"}>
                      {preset.is_valid ? <CheckCircle className="mr-1 size-3.5" /> : <XCircle className="mr-1 size-3.5" />}
                      {preset.is_valid ? t("valid") : t("invalid")}
                    </Badge>
                  </div>
                  <p className="break-all text-xs text-muted-foreground">{t("modelName")}: <code>{preset.model_name}</code></p>
                  <ModelPresetPricingSummary preset={preset} />
                </div>
                <div className="flex shrink-0 flex-wrap items-center gap-1">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => handleValidate(preset)}
                    disabled={validatingId === preset.id}
                    aria-busy={validatingId === preset.id}
                    aria-label={t("validateFor", { name: preset.name })}
                    title={t("validateFor", { name: preset.name })}
                  >
                    {validatingId === preset.id ? t("validating") : t("validate")}
                  </Button>
                  <Button variant="ghost" size="icon" onClick={() => handleEdit(preset)} title={t("editFor", { name: preset.name })} aria-label={t("editFor", { name: preset.name })}><Pencil className="size-4" /></Button>
                  <Button variant="ghost" size="icon" className="text-destructive" onClick={() => openDeleteDialog(preset)} disabled={deletingId === preset.id} title={t("deleteFor", { name: preset.name })} aria-label={t("deleteFor", { name: preset.name })}><Trash2 className="size-4" /></Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <HindsightEnvironmentSection />
      {!emptyLoadError ? (
        <ModelTaskDefaultsSection presets={presets} presetsVersion={presetsVersion} />
      ) : null}
      <AlertDialog
        open={deleteTarget !== null}
        onOpenChange={(open) => {
          if (deletingId) return;
          if (!open) {
            setDeleteTarget(null);
            setDeleteError("");
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("delete")}</AlertDialogTitle>
            <AlertDialogDescription>
              {deleteTarget ? t("deleteConfirmWithDefaults", { name: deleteTarget.name }) : null}
            </AlertDialogDescription>
          </AlertDialogHeader>
          {deleteError ? (
            <ModelPresetInlineAlert
              title={t("deleteFailed")}
              detail={deleteError}
              className="rounded-xl px-3 py-2"
            />
          ) : null}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deletingId !== null}>{tc("cancel")}</AlertDialogCancel>
            <AlertDialogAction
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
              disabled={deletingId !== null}
              aria-busy={deletingId !== null}
              onClick={(event) => {
                event.preventDefault();
                void handleDelete();
              }}
            >
              {t("delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
      <ModelPresetDialog open={dialogOpen} onOpenChange={setDialogOpen} preset={editingPreset} onSaved={refreshPresets} />
    </div>
  );
}

function resolveModelPresetActionError(error: unknown, fallback: string) {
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
