"use client";

import { useAui } from "@assistant-ui/react";
import { useTranslations } from "next-intl";
import { useCallback } from "react";
import { toast } from "sonner";

import { StickerPicker } from "@/components/sticker-picker";
import type { Sticker } from "@/hooks/use-stickers";

export function StickerComposerButton() {
  const aui = useAui();
  const t = useTranslations("chat");
  const handleSelect = useCallback(
    (sticker: Sticker) => {
      void aui.composer.addAttachment({
        id: `sticker:${sticker.id}`,
        type: "sticker",
        name: sticker.tags || "sticker",
        contentType: "image/png",
        content: [
          {
            type: "data",
            name: "sticker",
            data: {
              sticker_id: sticker.id,
              media_asset_id: sticker.media_asset_id,
              tags: sticker.tags,
            },
          },
        ],
      }).catch((error: unknown) => {
        toast.error(error instanceof Error ? error.message : t("attachmentUploadFailed"));
      });
    },
    [aui, t],
  );

  return (
    <StickerPicker
      onSelect={handleSelect}
      className="size-7 rounded-full p-1 text-muted-foreground hover:bg-muted-foreground/15 hover:text-foreground"
    />
  );
}
