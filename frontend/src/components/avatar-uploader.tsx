"use client";

import { useRef } from "react";
import { Camera, Loader2 } from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { useMediaUpload, getMediaUrl } from "@/hooks/use-media";

interface AvatarUploaderProps {
  currentAvatarUrl: string | null;
  characterName: string;
  onAvatarChange: (url: string) => void;
}

export function AvatarUploader({
  currentAvatarUrl,
  characterName,
  onAvatarChange,
}: AvatarUploaderProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const { upload, uploading } = useMediaUpload();

  const handleClick = () => {
    fileInputRef.current?.click();
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    // Basic size check (5MB)
    if (file.size > 5 * 1024 * 1024) {
      return;
    }

    const asset = await upload(file);
    if (asset) {
      onAvatarChange(getMediaUrl(asset.id));
    }

    // Reset input so the same file can be selected again
    e.target.value = "";
  };

  return (
    <div className="flex flex-col items-center gap-2">
      <button
        type="button"
        onClick={handleClick}
        className="group relative cursor-pointer rounded-full focus:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
        disabled={uploading}
      >
        <Avatar className="h-24 w-24">
          <AvatarImage src={currentAvatarUrl ?? undefined} />
          <AvatarFallback className="bg-primary/10 text-primary text-2xl font-semibold">
            {characterName?.[0]?.toUpperCase() || "?"}
          </AvatarFallback>
        </Avatar>

        {/* Overlay */}
        <div className="absolute inset-0 flex items-center justify-center rounded-full bg-black/0 transition-colors group-hover:bg-black/40">
          {uploading ? (
            <Loader2 className="size-6 text-white animate-spin" />
          ) : (
            <Camera className="size-6 text-white md:opacity-0 transition-opacity md:group-hover:opacity-100" />
          )}
        </div>
      </button>

      <input
        ref={fileInputRef}
        type="file"
        accept="image/*"
        className="hidden"
        onChange={handleFileChange}
      />
    </div>
  );
}
