"use client";

import { useState, useEffect, useCallback, useId } from "react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { Smile, Search, Settings } from "lucide-react";
import { api } from "@/lib/api";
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

function resolveStickerPickerErrorMessage(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

export function StickerPicker({ onSelect, className }: StickerPickerProps) {
  const t = useTranslations("stickers");
  const loadPackFailedText = t("loadPackFailed");
  const searchFailedText = t("searchFailed");
  const searchErrorTitleId = useId();
  const searchErrorDetailId = useId();
  const packErrorTitleId = useId();
  const packErrorDetailId = useId();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const { packs, loading: packsLoading, createPack } = useStickerPacks();
  const { results: searchResults, searching, error: searchError, search } =
    useStickerSearch(searchFailedText);
  const [activePack, setActivePack] = useState<string | null>(null);
  const [packStickers, setPackStickers] = useState<Sticker[]>([]);
  const [packStickersLoading, setPackStickersLoading] = useState(false);
  const [packLoadError, setPackLoadError] = useState<string | null>(null);
  const [packLoadAttempt, setPackLoadAttempt] = useState(0);
  const { addStickerToPack } = useStickerPackDetail(activePack);
  const [addDialogOpen, setAddDialogOpen] = useState(false);

  // Load stickers for the selected pack
  useEffect(() => {
    if (!activePack) {
      setPackStickers([]);
      setPackLoadError(null);
      setPackStickersLoading(false);
      return;
    }
    let cancelled = false;
    setPackStickersLoading(true);
    setPackLoadError(null);
    void (async () => {
      try {
        const data = await api<{ stickers: Sticker[] }>(`/v1/stickers/packs/${activePack}`);
        if (!cancelled) {
          setPackStickers(data.stickers);
        }
      } catch (error) {
        if (!cancelled) {
          setPackStickers([]);
          setPackLoadError(
            resolveStickerPickerErrorMessage(error, loadPackFailedText),
          );
        }
      } finally {
        if (!cancelled) {
          setPackStickersLoading(false);
        }
      }
    })();
    return () => { cancelled = true; };
  }, [activePack, loadPackFailedText, packLoadAttempt]);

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
    let packId = activePack ?? packs[0]?.id ?? null;
    if (!packId) {
      const newPack = await createPack(t("defaultPackName"));
      packId = newPack.id;
    }
    setActivePack(packId);
    const sticker = await addStickerToPack(packId, mediaAssetId, tags);
    setPackLoadError(null);
    setPackStickers((prev) => (packId === activePack ? [...prev, sticker] : [sticker]));
  }

  const renderStickerButtons = (stickers: Sticker[]) => (
    <div className="grid grid-cols-4 gap-1 p-2">
      {stickers.map((sticker) => (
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
  );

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
              {packs.map((pack) => {
                const isActivePack = activePack === pack.id;
                return (
                  <button
                    key={pack.id}
                    type="button"
                    title={pack.name}
                    aria-pressed={isActivePack}
                    onClick={() => setActivePack(pack.id)}
                    className={cn(
                      "shrink-0 rounded-md px-2 py-1 text-xs transition-colors",
                      isActivePack
                        ? "bg-primary text-primary-foreground"
                        : "text-muted-foreground hover:bg-muted"
                    )}
                  >
                    {pack.name}
                  </button>
                );
              })}
            </div>
          )}

          {/* Sticker grid */}
          <ScrollArea className="h-60">
            {query.trim() && searchError ? (
              <div className={cn("p-4", searchResults.length === 0 && "flex h-full items-center justify-center")}>
                <div
                  role="alert"
                  aria-labelledby={searchErrorTitleId}
                  aria-describedby={searchErrorDetailId}
                  className="space-y-2 rounded-md border border-destructive/30 bg-destructive/10 p-3 text-center text-xs text-destructive"
                >
                  <span id={searchErrorTitleId} className="sr-only">{searchFailedText}</span>
                  <p id={searchErrorDetailId}>{searchError}</p>
                  <Button
                    type="button"
                    title={t("retryLoad")}
                    variant="outline"
                    size="sm"
                    className="h-7 px-2 text-xs"
                    disabled={searching}
                    aria-busy={searching}
                    onClick={() => search(query)}
                  >
                    {t("retryLoad")}
                  </Button>
                </div>
                {searchResults.length > 0 ? (
                  <div className="mt-2">
                    {renderStickerButtons(searchResults)}
                  </div>
                ) : null}
              </div>
            ) : !query.trim() && packLoadError ? (
              <div className="flex h-full items-center justify-center p-4">
                <div
                  role="alert"
                  aria-labelledby={packErrorTitleId}
                  aria-describedby={packErrorDetailId}
                  className="space-y-2 rounded-md border border-destructive/30 bg-destructive/10 p-3 text-center text-xs text-destructive"
                >
                  <span id={packErrorTitleId} className="sr-only">{loadPackFailedText}</span>
                  <p id={packErrorDetailId}>{packLoadError}</p>
                  <Button
                    type="button"
                    title={t("retryLoad")}
                    variant="outline"
                    size="sm"
                    className="h-7 px-2 text-xs"
                    disabled={packStickersLoading}
                    aria-busy={packStickersLoading}
                    onClick={() => setPackLoadAttempt((value) => value + 1)}
                  >
                    {t("retryLoad")}
                  </Button>
                </div>
              </div>
            ) : stickersToShow.length === 0 ? (
              <div className="flex h-full items-center justify-center p-4">
                <p
                  role={packsLoading || packStickersLoading || searching ? "status" : undefined}
                  aria-busy={packsLoading || packStickersLoading || searching ? "true" : undefined}
                  className="text-sm text-muted-foreground"
                >
                  {packsLoading || packStickersLoading || searching
                    ? t("loading")
                    : query.trim()
                      ? t("noFound")
                      : t("noStickers")}
                </p>
              </div>
            ) : (
              renderStickerButtons(stickersToShow)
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
