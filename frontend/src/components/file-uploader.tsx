"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { Upload, X, FileIcon, ImageIcon, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { fileMatchesAccept } from "@/lib/file-accept";
import { useMediaUpload, type MediaAsset } from "@/hooks/use-media";

interface FileUploaderProps {
  onUploaded?: (asset: MediaAsset) => void;
  accept?: string;
  maxSizeMB?: number;
  className?: string;
}

export function FileUploader({
  onUploaded,
  accept,
  maxSizeMB = 50,
  className,
}: FileUploaderProps) {
  const t = useTranslations("upload");
  const { upload, uploading, error } = useMediaUpload();
  const [dragOver, setDragOver] = useState(false);
  const [preview, setPreview] = useState<string | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const helperId = useId();
  const uploadStatusId = useId();
  const errorTitleId = useId();
  const errorDetailId = useId();
  const displayError = localError ?? error;
  const uploadLabel = t("dropOrClick");
  const uploadingLabel = t("uploadingFile");
  const uploadStatus = t("uploadingFileStatus");
  const buttonLabel = uploading ? uploadingLabel : uploadLabel;

  useEffect(() => {
    return () => {
      if (preview) URL.revokeObjectURL(preview);
    };
  }, [preview]);

  const handleFiles = useCallback(
    async (files: FileList | null) => {
      if (!files?.length) return;
      const file = files[0];
      setLocalError(null);
      setPreview(null);

      if (!fileMatchesAccept(file, accept)) {
        setLocalError(t("unsupportedType"));
        return;
      }

      if (file.size > maxSizeMB * 1024 * 1024) {
        setLocalError(t("tooLarge", { size: maxSizeMB }));
        return;
      }

      if (file.type.startsWith("image/")) {
        setPreview(URL.createObjectURL(file));
      }

      try {
        const asset = await upload(file);
        if (asset) {
          onUploaded?.(asset);
        }
      } finally {
        setPreview(null);
      }
    },
    [accept, upload, onUploaded, maxSizeMB, t]
  );

  const handleInputChange = useCallback(
    async (e: React.ChangeEvent<HTMLInputElement>) => {
      try {
        await handleFiles(e.target.files);
      } finally {
        e.target.value = "";
      }
    },
    [handleFiles],
  );

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragOver(false);
      handleFiles(e.dataTransfer.files);
    },
    [handleFiles]
  );

  return (
    <div className={cn("space-y-2", className)}>
      <button
        type="button"
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
        disabled={uploading}
        aria-label={buttonLabel}
        title={buttonLabel}
        aria-describedby={uploading ? `${helperId} ${uploadStatusId}` : helperId}
        aria-busy={uploading}
        className={cn(
          "flex w-full cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed p-6 text-center transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-70",
          dragOver
            ? "border-primary bg-primary/5"
            : "border-muted-foreground/25 hover:border-muted-foreground/50"
        )}
      >
        {uploading ? (
          <>
            <Loader2 aria-hidden="true" className="size-8 animate-spin text-muted-foreground" />
            <p
              id={uploadStatusId}
              role="status"
              aria-busy="true"
              aria-live="polite"
              aria-atomic="true"
              className="text-sm text-muted-foreground"
            >
              {uploadStatus}
            </p>
          </>
        ) : preview ? (
          <div className="relative">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={preview}
              alt={t("previewAlt")}
              className="max-h-32 rounded-md object-contain"
            />
          </div>
        ) : (
          <>
            <Upload aria-hidden="true" className="size-8 text-muted-foreground" />
            <p className="text-sm text-muted-foreground">
              {uploadLabel}
            </p>
            <p className="text-xs text-muted-foreground/70">
              {t("maxSize", { size: maxSizeMB })}
            </p>
          </>
        )}
      </button>
      <span id={helperId} className="sr-only">
        {t("maxSize", { size: maxSizeMB })}
      </span>

      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="hidden"
        onChange={handleInputChange}
      />

      {displayError && (
        <div
          role="alert"
          aria-live="assertive"
          aria-labelledby={errorTitleId}
          aria-describedby={errorDetailId}
          className="text-sm text-destructive"
        >
          <span id={errorTitleId} className="sr-only">{t("uploadFailed")}</span>
          <p id={errorDetailId}>{displayError}</p>
        </div>
      )}
    </div>
  );
}

interface FilePreviewCardProps {
  asset: MediaAsset;
  onRemove?: () => void;
}

export function FilePreviewCard({ asset, onRemove }: FilePreviewCardProps) {
  const t = useTranslations("upload");
  const isImage = asset.mime_type.startsWith("image/");

  return (
    <div className="group relative inline-flex items-center gap-2 rounded-md border bg-muted/30 p-2">
      {isImage ? (
        <ImageIcon aria-hidden="true" className="size-4 shrink-0 text-muted-foreground" />
      ) : (
        <FileIcon aria-hidden="true" className="size-4 shrink-0 text-muted-foreground" />
      )}
      <span className="max-w-[150px] truncate text-sm" title={asset.filename}>
        {asset.filename}
      </span>
      {onRemove && (
        <Button
          variant="ghost"
          size="icon-xs"
          onClick={onRemove}
          aria-label={t("removeFileFor", { name: asset.filename })}
          title={t("removeFileFor", { name: asset.filename })}
          className="md:opacity-0 md:group-hover:opacity-100"
        >
          <X aria-hidden="true" className="size-3" />
        </Button>
      )}
    </div>
  );
}
