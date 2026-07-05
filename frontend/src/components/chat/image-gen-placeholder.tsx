"use client";

import { useState } from "react";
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
  const [imageLoaded, setImageLoaded] = useState(false);

  if (status === "completed" && url) {
    return (
      <div className="my-2 overflow-hidden rounded-lg">
        {!imageLoaded && (
          <div className="flex h-48 items-center justify-center bg-muted/50 rounded-lg">
            <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
          </div>
        )}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={`${API_BASE}${url}`}
          alt={t("generatedImageAlt")}
          width={width}
          height={height}
          className={cn(
            "max-w-full rounded-lg transition-opacity",
            imageLoaded ? "opacity-100" : "opacity-0 h-0",
          )}
          onLoad={() => setImageLoaded(true)}
        />
      </div>
    );
  }

  if (status === "failed") {
    return (
      <div
        role="alert"
        className="my-2 flex items-center gap-2 rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive"
      >
        <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span>{error || t("imageGenerationFailed")}</span>
      </div>
    );
  }

  // pending / running
  return (
    <div
      role="status"
      aria-busy="true"
      className="my-2 flex items-center gap-2 rounded-lg bg-muted/50 px-4 py-3 text-sm text-muted-foreground"
    >
      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
      <ImageIcon className="h-4 w-4" aria-hidden="true" />
      <span>{t("generatingImage")}</span>
    </div>
  );
}
