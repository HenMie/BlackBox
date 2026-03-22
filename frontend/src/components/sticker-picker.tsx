"use client";

import { useState, useEffect, useCallback } from "react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { Smile, Search, Settings } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { cn } from "@/lib/utils";
import { useStickerPacks, useStickerPackDetail, useStickerSearch, type Sticker } from "@/hooks/use-stickers";
import { AddStickerDialog } from "@/components/sticker-grid";
import { getMediaUrl } from "@/hooks/use-media";

interface StickerPickerProps {
  onSelect: (sticker: Sticker) => void;
  className?: string;
}

export function StickerPicker({ onSelect, className }: StickerPickerProps) {
  const t = useTranslations("stickers");
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const { packs, loading: packsLoading, createPack } = useStickerPacks();
  const { results: searchResults, searching, search } = useStickerSearch();
  const [activePack, setActivePack] = useState<string | null>(null);
  const [packStickers, setPackStickers] = useState<Sticker[]>([]);
  const { addSticker } = useStickerPackDetail(activePack);
  const [addDialogOpen, setAddDialogOpen] = useState(false);

  // Load stickers for the selected pack
  useEffect(() => {
    if (!activePack) {
      setPackStickers([]);
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const { api } = await import("@/lib/api");
        const data = await api<{ stickers: Sticker[] }>(`/v1/stickers/packs/${activePack}`);
        if (!cancelled) setPackStickers(data.stickers);
      } catch {
        if (!cancelled) setPackStickers([]);
      }
    })();
    return () => { cancelled = true; };
  }, [activePack]);

  // Auto-select first pack
  useEffect(() => {
    if (packs.length > 0 && !activePack) {
      setActivePack(packs[0].id);
    }
  }, [packs, activePack]);

  const handleSearch = useCallback(
    (value: string) => {
      setQuery(value);
      search(value);
    },
    [search]
  );

  const handleSelect = useCallback(
    (sticker: Sticker) => {
      onSelect(sticker);
      setOpen(false);
    },
    [onSelect]
  );

  const stickersToShow = query.trim() ? searchResults : packStickers;

  async function handleQuickUpload(
    mediaAssetId: string,
    tags: string
  ) {
    let packId = activePack;
    if (!packId && packs.length === 0) {
      const newPack = await createPack(t("defaultPackName"));
      packId = newPack.id;
      setActivePack(packId);
    }
    if (packId) {
      await addSticker(mediaAssetId, tags);
    }
  }

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label={t("manageStickers")}
          title={t("manageStickers")}
          className={className}
        >
          <Smile className="size-5" />
        </Button>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-80 p-0">
        <div className="flex flex-col">
          {/* Search bar */}
          <div className="flex items-center gap-2 border-b p-2">
            <Search className="size-4 shrink-0 text-muted-foreground" />
            <Input
              id="sticker-search"
              name="sticker-search"
              aria-label={t("searchPlaceholder")}
              placeholder={t("searchPlaceholder")}
              value={query}
              onChange={(e) => handleSearch(e.target.value)}
              className="h-7 border-0 bg-transparent p-0 text-sm shadow-none focus-visible:ring-0"
            />
          </div>

          {/* Pack tabs */}
          {!query.trim() && packs.length > 1 && (
            <div className="flex gap-1 overflow-x-auto border-b px-2 py-1">
              {packs.map((pack) => (
                <button
                  key={pack.id}
                  type="button"
                  onClick={() => setActivePack(pack.id)}
                  className={cn(
                    "shrink-0 rounded-md px-2 py-1 text-xs transition-colors",
                    activePack === pack.id
                      ? "bg-primary text-primary-foreground"
                      : "text-muted-foreground hover:bg-muted"
                  )}
                >
                  {pack.name}
                </button>
              ))}
            </div>
          )}

          {/* Sticker grid */}
          <ScrollArea className="h-60">
            {stickersToShow.length === 0 ? (
              <div className="flex h-full items-center justify-center p-4">
                <p className="text-sm text-muted-foreground">
                  {packsLoading || searching
                    ? t("loading")
                    : query.trim()
                      ? t("noFound")
                      : t("noStickers")}
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-4 gap-1 p-2">
                {stickersToShow.map((sticker) => (
                  <button
                    key={sticker.id}
                    type="button"
                    onClick={() => handleSelect(sticker)}
                    title={sticker.tags}
                    className="group relative aspect-square overflow-hidden rounded-md transition-colors hover:bg-muted"
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={getMediaUrl(sticker.media_asset_id)}
                      alt={sticker.tags}
                      className="size-full object-contain p-1"
                      loading="lazy"
                    />
                  </button>
                ))}
              </div>
            )}
          </ScrollArea>

          {/* Bottom toolbar */}
          <div className="flex items-center justify-between border-t p-2">
            <Button variant="ghost" size="sm" asChild>
              <Link href="/settings/stickers">
                <Settings className="size-4 mr-1" />
                {t("manage")}
              </Link>
            </Button>
            <Button variant="secondary" size="sm" onClick={() => setAddDialogOpen(true)}>
              {t("quickUpload")}
            </Button>
          </div>

          <AddStickerDialog
            open={addDialogOpen}
            onOpenChange={setAddDialogOpen}
            onAdd={handleQuickUpload}
          />
        </div>
      </PopoverContent>
    </Popover>
  );
}
