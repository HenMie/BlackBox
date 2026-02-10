"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { Plus, Trash2, Package } from "lucide-react";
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

export function StickerGrid() {
  const t = useTranslations("stickers");
  const { packs, createPack, deletePack } = useStickerPacks();
  const [selectedPackId, setSelectedPackId] = useState<string | null>(null);
  const [newPackName, setNewPackName] = useState("");
  const [addStickerOpen, setAddStickerOpen] = useState(false);

  const { pack: activePack, addSticker, deleteSticker } =
    useStickerPackDetail(selectedPackId);

  async function handleCreatePack() {
    if (!newPackName.trim()) return;
    const pack = await createPack(newPackName.trim());
    setNewPackName("");
    setSelectedPackId(pack.id);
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
              <button
                key={pack.id}
                onClick={() => setSelectedPackId(pack.id)}
                className={`group flex items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm transition-colors ${
                  selectedPackId === pack.id
                    ? "bg-primary text-primary-foreground"
                    : "hover:bg-muted"
                }`}
              >
                <Package className="size-4 shrink-0" />
                <span className="flex-1 truncate">{pack.name}</span>
                <Button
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
              </button>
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
              <Button size="sm" onClick={() => setAddStickerOpen(true)}>
                <Plus className="size-4" />
                {t("addSticker")}
              </Button>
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
                      alt={sticker.label}
                      className="aspect-square w-full object-contain"
                      loading="lazy"
                    />
                    <p className="truncate text-center text-xs text-muted-foreground">
                      {sticker.label}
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
    label: string,
    triggerKeywords?: string,
    emotionTags?: string
  ) => Promise<unknown>;
}

export function AddStickerDialog({ open, onOpenChange, onAdd }: AddStickerDialogProps) {
  const t = useTranslations("stickers");
  const [mediaAssetId, setMediaAssetId] = useState<string | null>(null);
  const [label, setLabel] = useState("");
  const [keywords, setKeywords] = useState("");
  const [emotions, setEmotions] = useState("");
  const [saving, setSaving] = useState(false);

  function reset() {
    setMediaAssetId(null);
    setLabel("");
    setKeywords("");
    setEmotions("");
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!mediaAssetId || !label.trim()) return;
    setSaving(true);
    try {
      await onAdd(mediaAssetId, label.trim(), keywords || undefined, emotions || undefined);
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
            onUploaded={(asset: MediaAsset) => setMediaAssetId(asset.id)}
          />
          {mediaAssetId && (
            <p className="text-xs text-muted-foreground">{t("imageUploaded")}</p>
          )}
          <div className="space-y-2">
            <Label htmlFor="sticker-label">{t("label")}</Label>
            <Input
              id="sticker-label"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              required
              maxLength={100}
              placeholder={t("labelPlaceholder")}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="sticker-keywords">{t("triggerKeywords")}</Label>
            <Input
              id="sticker-keywords"
              value={keywords}
              onChange={(e) => setKeywords(e.target.value)}
              maxLength={500}
              placeholder={t("triggerKeywordsPlaceholder")}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="sticker-emotions">{t("emotionTags")}</Label>
            <Input
              id="sticker-emotions"
              value={emotions}
              onChange={(e) => setEmotions(e.target.value)}
              maxLength={500}
              placeholder={t("emotionTagsPlaceholder")}
            />
          </div>
          <DialogFooter>
            <Button type="submit" disabled={saving || !mediaAssetId || !label.trim()}>
              {saving ? t("adding") : t("add")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
