"use client";

import { type ReactNode, useId, useState } from "react";
import { useTranslations } from "next-intl";
import { useLocale } from "next-intl";
import { Plus, Trash2, Package, Pencil, Loader2, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from "@/components/ui/dialog";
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
import { FileUploader } from "@/components/file-uploader";
import {
  useStickerPacks,
  useStickerPackDetail,
} from "@/hooks/use-stickers";
import { getMediaUrl, type MediaAsset } from "@/hooks/use-media";
import { ApiError, api } from "@/lib/api";
import { cn } from "@/lib/utils";

function resolveStickerGridErrorMessage(error: unknown, fallback: string) {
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

function getStickerLabel(tags: string, t: ReturnType<typeof useTranslations>) {
  return tags.split(",")[0]?.trim() || tags.trim() || t("unnamedSticker");
}

interface StickerInlineErrorProps {
  title: string;
  detail: string;
  className?: string;
  children?: ReactNode;
}

function StickerInlineError({ title, detail, className, children }: StickerInlineErrorProps) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className={cn(
        "rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive",
        className,
      )}
    >
      <div className="space-y-1">
        <p id={titleId} className="font-medium">{title}</p>
        <p id={detailId}>{detail}</p>
      </div>
      {children}
    </div>
  );
}

export function StickerGrid() {
  const t = useTranslations("stickers");
  const tc = useTranslations("common");
  const {
    packs,
    loading: packsLoading,
    error: packsError,
    refresh: refreshPacks,
    createPack,
    updatePack,
    deletePack,
  } = useStickerPacks();
  const [selectedPackId, setSelectedPackId] = useState<string | null>(null);
  const [newPackName, setNewPackName] = useState("");
  const [creatingPack, setCreatingPack] = useState(false);
  const [packActionError, setPackActionError] = useState("");
  const [addStickerOpen, setAddStickerOpen] = useState(false);
  const [renamePackOpen, setRenamePackOpen] = useState(false);
  const [renamePackName, setRenamePackName] = useState("");
  const [renamePackError, setRenamePackError] = useState("");
  const [renamingPack, setRenamingPack] = useState(false);
  const [pendingDeletePack, setPendingDeletePack] = useState<{ id: string; name: string } | null>(null);
  const [deletingPack, setDeletingPack] = useState(false);
  const [deletePackError, setDeletePackError] = useState("");
  const [deletingStickerId, setDeletingStickerId] = useState<string | null>(null);
  const [stickerActionError, setStickerActionError] = useState("");

  const { pack: activePack, loading: packLoading, error: packError, addSticker, deleteSticker, refresh: refreshActivePack } =
    useStickerPackDetail(selectedPackId);
  const currentActivePack = activePack?.id === selectedPackId ? activePack : null;
  const createPackButtonLabel = creatingPack ? tc("creating") : t("createPack");
  const renamePackLabel = t("renamePack");
  const addStickerLabel = t("addSticker");
  const retryLoadLabel = t("retryLoad");
  const renamePackNameLabel = t("packName");
  const renameCancelLabel = tc("cancel");
  const renameSubmitLabel = renamingPack ? tc("saving") : tc("save");
  const deletePackCancelLabel = tc("cancel");
  const deletePackActionLabel = deletingPack ? t("deletingPack") : tc("delete");
  const packListError = packActionError || packsError;
  const packListErrorTitle = packActionError ? t("createPackFailed") : t("loadPacksFailed");

  async function handleCreatePack() {
    if (!newPackName.trim() || creatingPack) return;

    setCreatingPack(true);
    setPackActionError("");
    try {
      const pack = await createPack(newPackName.trim());
      setNewPackName("");
      setSelectedPackId(pack.id);
    } catch (error) {
      setPackActionError(
        resolveStickerGridErrorMessage(error, t("createPackFailed")),
      );
    } finally {
      setCreatingPack(false);
    }
  }

  function handleOpenRenamePack() {
    if (!currentActivePack) return;
    setRenamePackName(currentActivePack.name);
    setRenamePackError("");
    setRenamePackOpen(true);
  }

  async function handleRenamePackSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!currentActivePack || !renamePackName.trim()) return;

    setRenamingPack(true);
    setRenamePackError("");
    try {
      await updatePack(currentActivePack.id, renamePackName.trim());
      setRenamePackOpen(false);
      await refreshActivePack();
    } catch (error) {
      setRenamePackError(
        resolveStickerGridErrorMessage(error, t("renamePackFailed")),
      );
    } finally {
      setRenamingPack(false);
    }
  }

  async function handleDeletePackConfirm() {
    if (!pendingDeletePack || deletingPack) return;

    setDeletingPack(true);
    setDeletePackError("");
    try {
      await deletePack(pendingDeletePack.id);
      if (selectedPackId === pendingDeletePack.id) {
        setSelectedPackId(null);
      }
      setPendingDeletePack(null);
    } catch (error) {
      setDeletePackError(
        resolveStickerGridErrorMessage(error, t("deletePackFailed")),
      );
    } finally {
      setDeletingPack(false);
    }
  }

  async function handleDeleteSticker(stickerId: string) {
    if (deletingStickerId) return;

    setStickerActionError("");
    setDeletingStickerId(stickerId);
    try {
      await deleteSticker(stickerId);
    } catch (error) {
      setStickerActionError(
        resolveStickerGridErrorMessage(error, t("deleteStickerFailed")),
      );
    } finally {
      setDeletingStickerId(null);
    }
  }

  return (
    <>
      <div className="flex h-full flex-col gap-4 lg:flex-row">
        <div className="paper-note flex w-full shrink-0 flex-col gap-3 rounded-[1.5rem] border-transparent px-3 py-3 lg:w-56">
        <div className="space-y-2">
          <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-[0.18em] text-muted-foreground">
            <Package className="size-3.5" />
            <span>{t("managementTitle")}</span>
          </div>
          <div className="flex gap-2">
            <Input
              aria-label={t("packName")}
              placeholder={t("packNamePlaceholder")}
              value={newPackName}
              onChange={(e) => setNewPackName(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  void handleCreatePack();
                }
              }}
              disabled={creatingPack}
              className="h-9 border-paper-border/40 bg-paper/70 text-sm shadow-none"
            />
            <Button
              size="icon-sm"
              onClick={() => void handleCreatePack()}
              disabled={creatingPack || !newPackName.trim()}
              aria-busy={creatingPack ? "true" : undefined}
              aria-live={creatingPack ? "polite" : undefined}
              aria-atomic={creatingPack ? "true" : undefined}
              aria-label={createPackButtonLabel}
              title={createPackButtonLabel}
              className="shrink-0"
            >
              {creatingPack ? (
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              ) : (
                <Plus className="size-4" aria-hidden="true" />
              )}
            </Button>
          </div>
          {packListError && (
            <StickerInlineError title={packListErrorTitle} detail={packListError}>
              {packsError && (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="mt-2"
                  onClick={() => void refreshPacks()}
                  aria-label={retryLoadLabel}
                  title={retryLoadLabel}
                >
                  {retryLoadLabel}
                </Button>
              )}
            </StickerInlineError>
          )}
        </div>

        <ScrollArea className="min-h-0 flex-1">
          <div className="flex flex-col gap-2 pr-1">
            {packsLoading ? (
              <p role="status" aria-busy="true" className="rounded-lg bg-paper/45 px-3 py-2 text-sm text-muted-foreground">
                {t("loading")}
              </p>
            ) : packs.length === 0 ? (
              <p role="status" className="rounded-lg bg-paper/45 px-3 py-2 text-sm text-muted-foreground">
                {t("noPacks")}
              </p>
            ) : packs.map((pack) => {
              const packName = pack.name.trim() || t("unnamedPack");
              const deletePackLabel = t("deletePackFor", { name: packName });

              return (
                <div
                  key={pack.id}
                  className={`group flex items-center gap-1 rounded-[1.15rem] border p-1 text-left text-sm transition-colors ${
                    selectedPackId === pack.id
                      ? "border-paper-border/70 bg-[linear-gradient(135deg,oklch(1_0_0/0.42),transparent_26%),var(--paper-strong)] text-foreground shadow-[0_14px_28px_oklch(0.27_0.018_50/0.08)]"
                      : "border-transparent bg-paper/38 text-muted-foreground hover:bg-paper-muted/60 hover:text-foreground"
                  }`}
                >
                  <button
                    type="button"
                    aria-label={packName}
                    title={packName}
                    aria-pressed={selectedPackId === pack.id}
                    onClick={() => setSelectedPackId(pack.id)}
                    className="flex min-w-0 flex-1 items-center gap-2 rounded-[0.9rem] px-2 py-1.5 text-left outline-none transition-colors focus-visible:ring-2 focus-visible:ring-ring/45 focus-visible:ring-offset-2 focus-visible:ring-offset-background"
                  >
                    <Package className="size-4 shrink-0" />
                    <span className="flex-1 truncate">{packName}</span>
                  </button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon-xs"
                    onClick={() => {
                      setDeletePackError("");
                      setPendingDeletePack({ id: pack.id, name: packName });
                    }}
                    aria-label={deletePackLabel}
                    title={deletePackLabel}
                    className="shrink-0 md:opacity-0 md:group-focus-within:opacity-100 md:group-hover:opacity-100"
                  >
                    <Trash2 className="size-3" />
                  </Button>
                </div>
              );
            })}
          </div>
        </ScrollArea>
      </div>

      <div className="flex min-h-0 flex-1 flex-col gap-3">
        {packLoading && !currentActivePack ? (
          <div role="status" aria-busy="true" className="paper-note flex flex-1 items-center justify-center rounded-[1.6rem] border-transparent bg-paper/62 px-6 py-10 text-center text-sm text-muted-foreground shadow-none">
            {t("loading")}
          </div>
        ) : packError && !currentActivePack ? (
          <StickerInlineError
            title={t("loadPackFailed")}
            detail={packError}
            className="paper-note flex flex-1 items-center justify-center rounded-[1.6rem] border-transparent bg-destructive/10 px-6 py-10 text-center text-sm shadow-none"
          >
            <div className="pt-1">
              <Button
                type="button"
                variant="outline"
                onClick={() => void refreshActivePack()}
                aria-label={retryLoadLabel}
                title={retryLoadLabel}
              >
                {retryLoadLabel}
              </Button>
            </div>
          </StickerInlineError>
        ) : currentActivePack ? (
          <>
            <div className="paper-divider flex items-center justify-between gap-3 border-b border-paper-border/50 pb-3">
              <h3 className="text-lg font-semibold">{currentActivePack.name}</h3>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={handleOpenRenamePack}
                  title={renamePackLabel}
                >
                  <Pencil className="size-4" />
                  {renamePackLabel}
                </Button>
                <Button
                  size="sm"
                  onClick={() => setAddStickerOpen(true)}
                  title={addStickerLabel}
                >
                  <Plus className="size-4" />
                  {addStickerLabel}
                </Button>
              </div>
            </div>
            {packError && (
              <StickerInlineError title={t("loadPackFailed")} detail={packError}>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="mt-2"
                  disabled={packLoading}
                  aria-busy={packLoading}
                  onClick={() => void refreshActivePack()}
                  aria-label={retryLoadLabel}
                  title={retryLoadLabel}
                >
                  {retryLoadLabel}
                </Button>
              </StickerInlineError>
            )}
            {stickerActionError && (
              <StickerInlineError title={t("deleteStickerFailed")} detail={stickerActionError} />
            )}

            {currentActivePack.stickers.length === 0 ? (
              <div className="paper-note flex flex-1 items-center justify-center rounded-[1.6rem] border-transparent bg-paper/62 px-6 py-10 text-center shadow-none">
                <div className="space-y-3">
                  <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-[1.2rem] bg-paper-muted/80 text-primary">
                    <Sparkles className="size-5" />
                  </div>
                  <p className="text-sm leading-6 text-muted-foreground">{t("noStickersInPack")}</p>
                </div>
              </div>
            ) : (
              <div className="grid grid-cols-4 gap-3 sm:grid-cols-6 md:grid-cols-8">
                {currentActivePack.stickers.map((sticker) => {
                  const stickerLabel = getStickerLabel(sticker.tags, t);
                  const deleteStickerLabel = t("deleteStickerFor", { name: stickerLabel });
                  const stickerDeleting = deletingStickerId === sticker.id;
                  const deleteStickerActionLabel = stickerDeleting ? tc("deleting") : deleteStickerLabel;

                  return (
                    <Card
                      key={sticker.id}
                      className="group relative gap-2 overflow-hidden rounded-[1.35rem] border-paper-border/55 bg-[linear-gradient(180deg,oklch(1_0_0/0.46),transparent_22%),var(--paper)] p-2 shadow-none"
                    >
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={getMediaUrl(sticker.media_asset_id)}
                        alt={sticker.tags || stickerLabel}
                        className="aspect-square w-full rounded-[1rem] bg-paper-muted/45 object-contain"
                        loading="lazy"
                      />
                      <p className="truncate px-1 text-center text-xs text-muted-foreground">
                        {stickerLabel}
                      </p>
                      <Button
                        variant="destructive"
                        size="icon-xs"
                        className="absolute top-2 right-2 md:opacity-0 md:group-hover:opacity-100"
                        onClick={() => void handleDeleteSticker(sticker.id)}
                        disabled={stickerDeleting}
                        aria-busy={stickerDeleting ? "true" : undefined}
                        aria-live={stickerDeleting ? "polite" : undefined}
                        aria-atomic={stickerDeleting ? "true" : undefined}
                        aria-label={deleteStickerActionLabel}
                        title={deleteStickerActionLabel}
                      >
                        {stickerDeleting ? (
                          <Loader2 className="size-3 animate-spin" aria-hidden="true" />
                        ) : (
                          <Trash2 className="size-3" aria-hidden="true" />
                        )}
                      </Button>
                    </Card>
                  );
                })}
              </div>
            )}

            <AddStickerDialog
              open={addStickerOpen}
              onOpenChange={setAddStickerOpen}
              onAdd={addSticker}
            />

            <Dialog
              open={renamePackOpen}
              onOpenChange={(v) => {
                if (!v && renamingPack) return;
                setRenamePackOpen(v);
                if (!v) setRenamePackError("");
              }}
            >
              <DialogContent
                showCloseButton={!renamingPack}
                className="border-paper-border/55 bg-[linear-gradient(180deg,oklch(1_0_0/0.4),transparent_20%),var(--paper)] p-6 shadow-none sm:max-w-md"
              >
                <DialogHeader className="paper-divider border-b border-paper-border/45 pb-3">
                  <DialogTitle>{t("renamePackDialogTitle")}</DialogTitle>
                  <DialogDescription className="sr-only">
                    {t("renamePackDialogDesc")}
                  </DialogDescription>
                </DialogHeader>
                <form onSubmit={handleRenamePackSubmit} className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="rename-pack-name">{renamePackNameLabel}</Label>
                    <Input
                      id="rename-pack-name"
                      aria-label={renamePackNameLabel}
                      title={renamePackNameLabel}
                      value={renamePackName}
                      onChange={(e) => setRenamePackName(e.target.value)}
                      required
                      maxLength={100}
                      placeholder={t("packNamePlaceholder")}
                      disabled={renamingPack}
                    />
                  </div>
                  {renamePackError && (
                    <StickerInlineError
                      title={t("renamePackFailed")}
                      detail={renamePackError}
                    />
                  )}
                  <DialogFooter>
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => setRenamePackOpen(false)}
                      disabled={renamingPack}
                      aria-label={renameCancelLabel}
                      title={renameCancelLabel}
                    >
                      {renameCancelLabel}
                    </Button>
                    <Button
                      type="submit"
                      disabled={renamingPack || !renamePackName.trim()}
                      aria-busy={renamingPack}
                      aria-label={renameSubmitLabel}
                      title={renameSubmitLabel}
                    >
                      {renameSubmitLabel}
                    </Button>
                  </DialogFooter>
                </form>
              </DialogContent>
            </Dialog>
          </>
        ) : (
          <div className="paper-note flex flex-1 items-center justify-center rounded-[1.6rem] border-transparent bg-paper/62 px-6 py-10 text-center shadow-none">
            <div className="space-y-3">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-[1.2rem] bg-paper-muted/80 text-primary">
                <Package className="size-5" />
              </div>
              <p className="text-sm leading-6 text-muted-foreground">{t("selectOrCreatePack")}</p>
            </div>
          </div>
        )}
      </div>
    </div>
      <AlertDialog
        open={!!pendingDeletePack}
        onOpenChange={(open) => {
          if (!open && !deletingPack) {
            setPendingDeletePack(null);
            setDeletePackError("");
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("deletePack")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("deletePackConfirm", { name: pendingDeletePack?.name ?? "" })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          {deletePackError && (
            <StickerInlineError title={t("deletePackFailed")} detail={deletePackError} />
          )}
          <AlertDialogFooter>
            <AlertDialogCancel
              disabled={deletingPack}
              aria-label={deletePackCancelLabel}
              title={deletePackCancelLabel}
            >
              {deletePackCancelLabel}
            </AlertDialogCancel>
            <AlertDialogAction
              onClick={(event) => {
                event.preventDefault();
                void handleDeletePackConfirm();
              }}
              disabled={deletingPack}
              aria-busy={deletingPack ? "true" : undefined}
              aria-live={deletingPack ? "polite" : undefined}
              aria-atomic={deletingPack ? "true" : undefined}
              aria-label={deletePackActionLabel}
              title={deletePackActionLabel}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {deletingPack && (
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              )}
              {deletePackActionLabel}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}

export interface AddStickerDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onAdd: (
    mediaAssetId: string,
    tags: string
  ) => Promise<unknown>;
}

export function AddStickerDialog({ open, onOpenChange, onAdd }: AddStickerDialogProps) {
  const t = useTranslations("stickers");
  const tc = useTranslations("common");
  const locale = useLocale();
  const [mediaAssetId, setMediaAssetId] = useState<string | null>(null);
  const [tags, setTags] = useState("");
  const [autoTagging, setAutoTagging] = useState(false);
  const [saving, setSaving] = useState(false);
  const [autoTagError, setAutoTagError] = useState("");
  const [addStickerError, setAddStickerError] = useState("");
  const tagsLabel = t("label");
  const autoTaggingLabel = t("autoTagging");
  const cancelLabel = tc("cancel");
  const submitLabel = saving ? t("adding") : t("add");

  function reset() {
    setMediaAssetId(null);
    setTags("");
    setAutoTagging(false);
    setAutoTagError("");
    setAddStickerError("");
  }

  async function handleUploaded(asset: MediaAsset) {
    setMediaAssetId(asset.id);
    setAutoTagging(true);
    setAutoTagError("");
    setAddStickerError("");
    try {
      const res = await api<{ tags: string[] }>("/v1/stickers/auto-tag", {
        method: "POST",
        body: JSON.stringify({ media_asset_id: asset.id, locale }),
      });
      if (res.tags.length > 0) {
        setTags(res.tags.join(", "));
      }
    } catch (error) {
      setAutoTagError(
        resolveStickerGridErrorMessage(error, t("autoTagFailed")),
      );
    } finally {
      setAutoTagging(false);
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!mediaAssetId || !tags.trim()) return;
    setSaving(true);
    setAddStickerError("");
    try {
      await onAdd(mediaAssetId, tags.trim());
      reset();
      onOpenChange(false);
    } catch (error) {
      setAddStickerError(
        resolveStickerGridErrorMessage(error, t("addStickerFailed")),
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(v) => {
        if (!v && saving) return;
        if (v) reset();
        onOpenChange(v);
      }}
    >
      <DialogContent
        showCloseButton={!saving}
        className="border-paper-border/55 bg-[linear-gradient(180deg,oklch(1_0_0/0.4),transparent_20%),var(--paper)] p-6 shadow-none sm:max-w-md"
      >
        <DialogHeader className="paper-divider border-b border-paper-border/45 pb-3">
          <DialogTitle>{t("addStickerDialogTitle")}</DialogTitle>
          <DialogDescription className="sr-only">
            {t("addStickerDialogDesc")}
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <FileUploader
            accept="image/*"
            maxSizeMB={5}
            onUploaded={handleUploaded}
          />
          {mediaAssetId && (
            <p className="text-xs text-muted-foreground">{t("imageUploaded")}</p>
          )}
          {autoTagError && (
            <StickerInlineError
              title={t("autoTagFailed")}
              detail={autoTagError}
            />
          )}
          <div className="space-y-2">
            <Label htmlFor="sticker-tags">{tagsLabel}</Label>
            {autoTagging ? (
              <div
                role="status"
                aria-busy="true"
                aria-live="polite"
                aria-atomic="true"
                aria-label={autoTaggingLabel}
                className="flex items-center gap-2 text-sm text-muted-foreground"
              >
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                {autoTaggingLabel}
              </div>
            ) : (
              <Input
                id="sticker-tags"
                aria-label={tagsLabel}
                title={tagsLabel}
                value={tags}
                onChange={(e) => setTags(e.target.value)}
                required
                maxLength={1000}
                placeholder={t("labelPlaceholder")}
                disabled={saving}
              />
            )}
          </div>
          {addStickerError && (
            <StickerInlineError
              title={t("addStickerFailed")}
              detail={addStickerError}
            />
          )}
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
              disabled={saving}
              aria-label={cancelLabel}
              title={cancelLabel}
            >
              {cancelLabel}
            </Button>
            <Button
              type="submit"
              disabled={saving || !mediaAssetId || !tags.trim() || autoTagging}
              aria-busy={saving ? "true" : undefined}
              aria-live={saving ? "polite" : undefined}
              aria-atomic={saving ? "true" : undefined}
              aria-label={submitLabel}
              title={submitLabel}
            >
              {saving && (
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              )}
              {submitLabel}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
