"use client";

import { useState, useCallback } from "react";
import { ApiError, api } from "@/lib/api";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "/api";

export interface MediaAsset {
  id: string;
  filename: string;
  mime_type: string;
  file_size: number;
  checksum: string;
  width: number | null;
  height: number | null;
  created_at: string;
}

export type MediaUploadResult =
  | { readonly ok: true; readonly asset: MediaAsset }
  | { readonly ok: false; readonly error: string };

function resolveMediaErrorMessage(error: unknown, fallback: string) {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message;
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

export function useMediaUpload() {
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const uploadWithResult = useCallback(async (file: File): Promise<MediaUploadResult> => {
    setUploading(true);
    setProgress(0);
    setError(null);

    try {
      const formData = new FormData();
      formData.append("file", file);

      // Use api() wrapper to get automatic 401 retry / token refresh.
      // api() auto-sets Content-Type only for string bodies, so FormData
      // passes through correctly with the browser-generated boundary.
      const asset = await api<MediaAsset>("/v1/media/upload", {
        method: "POST",
        body: formData,
      });

      setProgress(100);
      return { ok: true, asset };
    } catch (error) {
      const message = resolveMediaErrorMessage(error, "Failed to upload file");
      setError(message);
      return { ok: false, error: message };
    } finally {
      setUploading(false);
    }
  }, []);

  const upload = useCallback(async (file: File): Promise<MediaAsset | null> => {
    const result = await uploadWithResult(file);
    return result.ok ? result.asset : null;
  }, [uploadWithResult]);

  return { upload, uploadWithResult, uploading, progress, error };
}

export function useMediaList() {
  const [assets, setAssets] = useState<MediaAsset[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setLoading(true);
      const data = await api<MediaAsset[]>("/v1/media");
      setAssets(data);
      setError(null);
    } catch (error) {
      setError(resolveMediaErrorMessage(error, "Failed to load media assets"));
    } finally {
      setLoading(false);
    }
  }, []);

  const deleteAsset = useCallback(async (id: string) => {
    await api(`/v1/media/${id}`, { method: "DELETE" });
    setAssets((prev) => prev.filter((a) => a.id !== id));
  }, []);

  return { assets, loading, error, refresh, deleteAsset };
}

export function getMediaUrl(id: string): string {
  return `${API_BASE}/v1/media/${id}`;
}
