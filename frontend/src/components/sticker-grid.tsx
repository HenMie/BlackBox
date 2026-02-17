"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useLocale } from "next-intl";
import { Plus, Trash2, Package, Pencil, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from "@/components/ui/dialog";
import { FileUploader } from "@/components/file-uploader";
import {
  useStickerPacks,
  useStickerPackDetail,
} from "@/hooks/use-stickers";
import { getMediaUrl, type MediaAsset } from "@/hooks/use-media";
import { api } from "@/lib/api";
import { toast } from "sonner";

export function StickerGrid() {
  const t = useTranslations("stickers");
  const tc = useTranslations("common");
  const { packs, createPack, updatePack, deletePack } = useStickerPacks();
  const [selectedPackId, setSelectedPackId] = useState<string | null>(null);
  const [newPackName, setNewPackName] = useState("");
  const [addStickerOpen, setAddStickerOpen] = useState(false);
  const [renamePackOpen, setRenamePackOpen] = useState(false);
  const [renamePackName, setRenamePackName] = useState("");
  const [renamePackError, setRenamePackError] = useState("");
  const [renamingPack, setRenamingPack] = useState(false);

  const { pack: activePack, addSticker, deleteSticker, refresh: refreshActivePack } =
    useStickerPackDetail(selectedPackId);

  async function handleCreatePack() {
    if (!newPackName.trim()) return;
    const pack = await createPack(newPackName.trim());
    setNewPackName("");
    setSelectedPackId(pack.id);
  }

  function handleOpenRenamePack() {
    if (!activePack) return;
    setRenamePackName(activePack.name);
    setRenamePackError("");
    setRenamePackOpen(true);
  }

  async function handleRenamePackSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!activePack || !renamePackName.trim()) return;

    setRenamingPack(true);
    setRenamePackError("");
    try {
      await updatePack(activePack.id, renamePackName.trim());
      setRenamePackOpen(false);
      await refreshActivePack();
    } catch {
      setRenamePackError(t("renamePackFailed"));
    } finally {
      setRenamingPack(false);
    }
  }

  return (
    <div className="flex h-full gap-4">
      {/* Pack list sidebar */}
      <div className="flex w-48 shrink-0 flex-col gap-2">
        <div className="flex gap-1">
          <Input
            placeholder={t("packNamePlaceholder")}
            value={newPackName}
            onChange={(e) => setNewPackName(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleCreatePack()}
            className="h-8 text-sm"
          />
          <Button size="icon-sm" onClick={handleCreatePack} disabled={!newPackName.trim()}>
            <Plus className="size-4" />
          </Button>
        </div>

        <ScrollArea className="flex-1">
          <div className="flex flex-col gap-1">
            {packs.map((pack) => (
              <div
                key={pack.id}
                role="button"
                tabIndex={0}
                aria-pressed={selectedPackId === pack.id}
                onClick={() => setSelectedPackId(pack.id)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    setSelectedPackId(pack.id);
                  }
                }}
                className={`group flex items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm transition-colors ${
                  selectedPackId === pack.id
                    ? "bg-primary text-primary-foreground"
                    : "hover:bg-muted"
                }`}
              >
                <Package className="size-4 shrink-0" />
                <span className="flex-1 truncate">{pack.name}</span>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-xs"
                  onClick={(e) => {
                    e.stopPropagation();
                    deletePack(pack.id);
                    if (selectedPackId === pack.id) setSelectedPackId(null);
                  }}
                  className="md:opacity-0 md:group-hover:opacity-100"
                >
                  <Trash2 className="size-3" />
                </Button>
              </div>
            ))}
          </div>
        </ScrollArea>
      </div>

      {/* Sticker content */}
      <div className="flex flex-1 flex-col gap-3">
        {activePack ? (
          <>
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold">{activePack.name}</h3>
              <div className="flex items-center gap-2">
                <Button variant="outline" size="sm" onClick={handleOpenRenamePack}>
                  <Pencil className="size-4" />
                  {t("renamePack")}
                </Button>
                <Button size="sm" onClick={() => setAddStickerOpen(true)}>
                  <Plus className="size-4" />
                  {t("addSticker")}
                </Button>
              </div>
            </div>

            {activePack.stickers.length === 0 ? (
              <div className="flex flex-1 items-center justify-center">
                <p className="text-sm text-muted-foreground">
                  {t("noStickersInPack")}
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-4 gap-3 sm:grid-cols-6 md:grid-cols-8">
                {activePack.stickers.map((sticker) => (
                  <Card key={sticker.id} className="group relative overflow-hidden p-1">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={getMediaUrl(sticker.media_asset_id)}
                      alt={sticker.tags}
                      className="aspect-square w-full object-contain"
                      loading="lazy"
                    />
                    <p className="truncate text-center text-xs text-muted-foreground">
                      {sticker.tags.split(",")[0]?.trim() || sticker.tags}
                    </p>
                    <Button
                      variant="destructive"
                      size="icon-xs"
                      className="absolute top-1 right-1 md:opacity-0 md:group-hover:opacity-100"
                      onClick={() => deleteSticker(sticker.id)}
                    >
                      <Trash2 className="size-3" />
                    </Button>
                  </Card>
                ))}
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
                setRenamePackOpen(v);
                if (!v) setRenamePackError("");
              }}
            >
              <DialogContent className="sm:max-w-md">
                <DialogHeader>
                  <DialogTitle>{t("renamePackDialogTitle")}</DialogTitle>
                </DialogHeader>
                <form onSubmit={handleRenamePackSubmit} className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="rename-pack-name">{t("packName")}</Label>
                    <Input
                      id="rename-pack-name"
                      value={renamePackName}
                      onChange={(e) => setRenamePackName(e.target.value)}
                      required
                      maxLength={100}
                      placeholder={t("packNamePlaceholder")}
                    />
                  </div>
                  {renamePackError && (
                    <p className="text-sm text-destructive">{renamePackError}</p>
                  )}
                  <DialogFooter>
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => setRenamePackOpen(false)}
                    >
                      {tc("cancel")}
                    </Button>
                    <Button
                      type="submit"
                      disabled={renamingPack || !renamePackName.trim()}
                    >
                      {renamingPack ? tc("saving") : tc("save")}
                    </Button>
                  </DialogFooter>
                </form>
              </DialogContent>
            </Dialog>
          </>
        ) : (
          <div className="flex flex-1 items-center justify-center">
            <p className="text-sm text-muted-foreground">
              {t("selectOrCreatePack")}
            </p>
          </div>
        )}
      </div>
    </div>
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
  const locale = useLocale();
  const [mediaAssetId, setMediaAssetId] = useState<string | null>(null);
  const [tags, setTags] = useState("");
  const [autoTagging, setAutoTagging] = useState(false);
  const [saving, setSaving] = useState(false);

  function reset() {
    setMediaAssetId(null);
    setTags("");
    setAutoTagging(false);
  }

  async function handleUploaded(asset: MediaAsset) {
    setMediaAssetId(asset.id);
    setAutoTagging(true);
    try {
      const res = await api<{ tags: string[] }>("/v1/stickers/auto-tag", {
        method: "POST",
        body: JSON.stringify({ media_asset_id: asset.id, locale }),
      });
      if (res.tags.length > 0) {
        setTags(res.tags.join(", "));
      }
    } catch {
      toast.error(t("autoTagFailed"));
    } finally {
      setAutoTagging(false);
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!mediaAssetId || !tags.trim()) return;
    setSaving(true);
    try {
      await onAdd(mediaAssetId, tags.trim());
      reset();
      onOpenChange(false);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(v) => {
        if (v) reset();
        onOpenChange(v);
      }}
    >
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t("addStickerDialogTitle")}</DialogTitle>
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
          <div className="space-y-2">
            <Label htmlFor="sticker-tags">{t("label")}</Label>
            {autoTagging ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="size-4 animate-spin" />
                {t("autoTagging")}
              </div>
            ) : (
              <Input
                id="sticker-tags"
                value={tags}
                onChange={(e) => setTags(e.target.value)}
                required
                maxLength={1000}
                placeholder={t("labelPlaceholder")}
              />
            )}
          </div>
          <DialogFooter>
            <Button type="submit" disabled={saving || !mediaAssetId || !tags.trim() || autoTagging}>
              {saving ? t("adding") : t("add")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
