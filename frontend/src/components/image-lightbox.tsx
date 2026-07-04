"use client";

import { useCallback, useEffect } from "react";
import { XIcon, ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface ImageLightboxProps {
  images: { src: string; alt?: string }[];
  index: number;
  open: boolean;
  onClose: () => void;
  onIndexChange?: (index: number) => void;
  labels?: Partial<ImageLightboxLabels>;
}

const DEFAULT_LIGHTBOX_LABELS = {
  close: "Close image preview",
  dialog: "Image preview",
  next: "Next image",
  previous: "Previous image",
} as const;

type ImageLightboxLabels = typeof DEFAULT_LIGHTBOX_LABELS;

export function ImageLightbox({
  images,
  index,
  open,
  onClose,
  onIndexChange,
  labels: labelOverrides,
}: ImageLightboxProps) {
  const labels: ImageLightboxLabels = { ...DEFAULT_LIGHTBOX_LABELS, ...labelOverrides };
  const hasPrev = index > 0;
  const hasNext = index < images.length - 1;

  const goPrev = useCallback(() => {
    if (hasPrev) onIndexChange?.(index - 1);
  }, [hasPrev, index, onIndexChange]);

  const goNext = useCallback(() => {
    if (hasNext) onIndexChange?.(index + 1);
  }, [hasNext, index, onIndexChange]);

  useEffect(() => {
    if (!open) return;

    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
      if (e.key === "ArrowLeft") goPrev();
      if (e.key === "ArrowRight") goNext();
    }

    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose, goPrev, goNext]);

  if (!open || !images.length) return null;

  const current = images[index];

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/80"
      role="dialog"
      aria-modal="true"
      aria-label={labels.dialog}
      onClick={onClose}
    >
      <Button
        variant="ghost"
        size="icon"
        className="absolute top-4 right-4 text-white hover:bg-white/10"
        aria-label={labels.close}
        title={labels.close}
        onClick={(e) => {
          e.stopPropagation();
          onClose();
        }}
      >
        <XIcon />
      </Button>

      {images.length > 1 && (
        <>
          <Button
            variant="ghost"
            size="icon"
            disabled={!hasPrev}
            aria-label={labels.previous}
            title={labels.previous}
            className={cn(
              "absolute left-4 text-white hover:bg-white/10",
              !hasPrev && "invisible"
            )}
            onClick={(e) => {
              e.stopPropagation();
              goPrev();
            }}
          >
            <ChevronLeft />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            disabled={!hasNext}
            aria-label={labels.next}
            title={labels.next}
            className={cn(
              "absolute right-4 text-white hover:bg-white/10",
              !hasNext && "invisible"
            )}
            onClick={(e) => {
              e.stopPropagation();
              goNext();
            }}
          >
            <ChevronRight />
          </Button>
        </>
      )}

      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={current.src}
        alt={current.alt || ""}
        className="max-h-[90vh] max-w-[90vw] rounded-lg object-contain"
        onClick={(e) => e.stopPropagation()}
      />

      {images.length > 1 && (
        <div className="absolute bottom-4 text-sm text-white/70">
          {index + 1} / {images.length}
        </div>
      )}
    </div>
  );
}
