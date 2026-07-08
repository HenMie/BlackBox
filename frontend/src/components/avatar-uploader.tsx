"use client";

import { useId, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { Camera, Loader2 } from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { fileMatchesAccept } from "@/lib/file-accept";
import { useMediaUpload, getMediaUrl } from "@/hooks/use-media";

interface AvatarUploaderProps {
  currentAvatarUrl: string | null;
  name: string;
  onAvatarChange: (url: string) => void;
}

export function AvatarUploader({
  currentAvatarUrl,
  name,
  onAvatarChange,
}: AvatarUploaderProps) {
  const t = useTranslations("upload");
  const fileInputRef = useRef<HTMLInputElement>(null);
  const { upload, uploading, error } = useMediaUpload();
  const [localError, setLocalError] = useState<string | null>(null);
  const uploadStatusId = useId();
  const errorTitleId = useId();
  const errorDetailId = useId();
  const displayError = localError ?? error;
  const uploadLabel = t("avatarUpload");
  const uploadingLabel = t("uploadingAvatar");
  const buttonLabel = uploading ? uploadingLabel : uploadLabel;

  const handleClick = () => {
    fileInputRef.current?.click();
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLocalError(null);

    try {
      if (!fileMatchesAccept(file, "image/*")) {
        setLocalError(t("avatarUnsupportedType"));
        return;
      }

      if (file.size > 5 * 1024 * 1024) {
        setLocalError(t("tooLarge", { size: 5 }));
        return;
      }

      const asset = await upload(file);
      if (asset) {
        onAvatarChange(getMediaUrl(asset.id));
      }
    } finally {
      // Reset input so the same file can be selected again.
      e.target.value = "";
    }
  };

  return (
    <div className="flex flex-col items-center gap-2">
      <button
        type="button"
        onClick={handleClick}
        aria-label={buttonLabel}
        title={buttonLabel}
        aria-busy={uploading}
        aria-describedby={uploading ? uploadStatusId : undefined}
        className="group relative cursor-pointer rounded-full focus:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
        disabled={uploading}
      >
        <Avatar className="h-24 w-24">
          <AvatarImage src={currentAvatarUrl ?? undefined} />
          <AvatarFallback className="bg-primary/10 text-primary text-2xl font-semibold">
            {name?.[0]?.toUpperCase() || "?"}
          </AvatarFallback>
        </Avatar>

        {/* Overlay */}
        <div className="absolute inset-0 flex items-center justify-center rounded-full bg-black/0 transition-colors group-hover:bg-black/40">
          {uploading ? (
            <Loader2 aria-hidden="true" className="size-6 text-white animate-spin" />
          ) : (
            <Camera
              aria-hidden="true"
              className="size-6 text-white md:opacity-0 transition-opacity md:group-hover:opacity-100"
            />
          )}
        </div>
      </button>
      {uploading ? (
        <span
          id={uploadStatusId}
          role="status"
          aria-busy="true"
          aria-live="polite"
          aria-atomic="true"
          className="sr-only"
        >
          {t("uploadingAvatarStatus")}
        </span>
      ) : null}

      <input
        ref={fileInputRef}
        type="file"
        accept="image/*"
        className="hidden"
        onChange={handleFileChange}
      />
      {displayError ? (
        <div
          role="alert"
          aria-live="assertive"
          aria-labelledby={errorTitleId}
          aria-describedby={errorDetailId}
          className="text-xs text-destructive"
        >
          <span id={errorTitleId} className="sr-only">{t("avatarUploadFailed")}</span>
          <p id={errorDetailId}>{displayError}</p>
        </div>
      ) : null}
    </div>
  );
}
