"use client";

import { useId, useState } from "react";
import { useTranslations } from "next-intl";
import { Loader2, ImageIcon, AlertCircle } from "lucide-react";
import { cn } from "@/lib/utils";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "/api";

interface ImageGenPlaceholderProps {
  jobId: string;
  status: "pending" | "running" | "completed" | "failed";
  url?: string;
  width?: number;
  height?: number;
  error?: string;
}

interface ImageLoadState {
  key: string;
  loaded: boolean;
  failed: boolean;
}

/**
 * Image generation placeholder — shows loading state while generating,
 * then replaces with the actual image when completed.
 */
export function ImageGenPlaceholder({
  status,
  url,
  width,
  height,
  error,
}: ImageGenPlaceholderProps) {
  const t = useTranslations("chat");
  const loadFailureId = useId();
  const generationFailureId = useId();
  const imageKey = `${status}:${url ?? ""}`;
  const [imageLoadState, setImageLoadState] = useState<ImageLoadState>(() => ({
    key: imageKey,
    loaded: false,
    failed: false,
  }));
  const currentImageLoadState =
    imageLoadState.key === imageKey
      ? imageLoadState
      : { key: imageKey, loaded: false, failed: false };

  if (status === "completed" && url) {
    return (
      <div className="my-2 overflow-hidden rounded-lg">
        {!currentImageLoadState.loaded && !currentImageLoadState.failed && (
          <div
            role="status"
            aria-busy="true"
            aria-label={t("loadingGeneratedImage")}
            className="flex h-48 items-center justify-center gap-2 bg-muted/50 rounded-lg text-sm text-muted-foreground"
          >
            <Loader2 aria-hidden="true" className="h-5 w-5 animate-spin" />
            <span>{t("loadingGeneratedImage")}</span>
          </div>
        )}
        {currentImageLoadState.failed ? (
          <div
            role="alert"
            aria-label={t("generatedImageLoadFailed")}
            aria-describedby={loadFailureId}
            className="flex items-center gap-2 rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive"
          >
            <AlertCircle aria-hidden="true" className="h-4 w-4 shrink-0" />
            <span id={loadFailureId}>{t("generatedImageLoadFailed")}</span>
          </div>
        ) : (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={`${API_BASE}${url}`}
            alt={t("generatedImageAlt")}
            width={width}
            height={height}
            className={cn(
              "max-w-full rounded-lg transition-opacity",
              currentImageLoadState.loaded ? "opacity-100" : "opacity-0 h-0",
            )}
            onLoad={() => setImageLoadState({ key: imageKey, loaded: true, failed: false })}
            onError={() => setImageLoadState({ key: imageKey, loaded: false, failed: true })}
          />
        )}
      </div>
    );
  }

  if (status === "failed") {
    const failureMessage = error || t("imageGenerationFailed");

    return (
      <div
        role="alert"
        aria-label={t("imageGenerationFailed")}
        aria-describedby={generationFailureId}
        className="my-2 flex items-center gap-2 rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive"
      >
        <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span id={generationFailureId}>{failureMessage}</span>
      </div>
    );
  }

  // pending / running
  return (
    <div
      role="status"
      aria-busy="true"
      aria-label={t("generatingImage")}
      className="my-2 flex items-center gap-2 rounded-lg bg-muted/50 px-4 py-3 text-sm text-muted-foreground"
    >
      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
      <ImageIcon className="h-4 w-4" aria-hidden="true" />
      <span>{t("generatingImage")}</span>
    </div>
  );
}
