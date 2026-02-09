"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Upload, X, FileIcon, ImageIcon, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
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
  const { upload, uploading, error } = useMediaUpload();
  const [dragOver, setDragOver] = useState(false);
  const [preview, setPreview] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    return () => {
      if (preview) URL.revokeObjectURL(preview);
    };
  }, [preview]);

  const handleFiles = useCallback(
    async (files: FileList | null) => {
      if (!files?.length) return;
      const file = files[0];

      if (file.size > maxSizeMB * 1024 * 1024) {
        return;
      }

      if (file.type.startsWith("image/")) {
        if (preview) URL.revokeObjectURL(preview);
        setPreview(URL.createObjectURL(file));
      }

      const asset = await upload(file);
      if (asset) {
        onUploaded?.(asset);
        if (preview) URL.revokeObjectURL(preview);
        setPreview(null);
      }
    },
    [upload, onUploaded, maxSizeMB]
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
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
        className={cn(
          "flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed p-6 transition-colors",
          dragOver
            ? "border-primary bg-primary/5"
            : "border-muted-foreground/25 hover:border-muted-foreground/50"
        )}
      >
        {uploading ? (
          <Loader2 className="size-8 animate-spin text-muted-foreground" />
        ) : preview ? (
          <div className="relative">
            <img
              src={preview}
              alt="Preview"
              className="max-h-32 rounded-md object-contain"
            />
          </div>
        ) : (
          <>
            <Upload className="size-8 text-muted-foreground" />
            <p className="text-sm text-muted-foreground">
              Drop file here or click to browse
            </p>
            <p className="text-xs text-muted-foreground/70">
              Max {maxSizeMB}MB
            </p>
          </>
        )}
      </div>

      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="hidden"
        onChange={(e) => handleFiles(e.target.files)}
      />

      {error && (
        <p className="text-sm text-destructive">{error}</p>
      )}
    </div>
  );
}

interface FilePreviewCardProps {
  asset: MediaAsset;
  onRemove?: () => void;
}

export function FilePreviewCard({ asset, onRemove }: FilePreviewCardProps) {
  const isImage = asset.mime_type.startsWith("image/");

  return (
    <div className="group relative inline-flex items-center gap-2 rounded-md border bg-muted/30 p-2">
      {isImage ? (
        <ImageIcon className="size-4 shrink-0 text-muted-foreground" />
      ) : (
        <FileIcon className="size-4 shrink-0 text-muted-foreground" />
      )}
      <span className="max-w-[150px] truncate text-sm">{asset.filename}</span>
      {onRemove && (
        <Button
          variant="ghost"
          size="icon-xs"
          onClick={onRemove}
          className="opacity-0 group-hover:opacity-100"
        >
          <X className="size-3" />
        </Button>
      )}
    </div>
  );
}
