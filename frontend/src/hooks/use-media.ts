"use client";

import { useState, useCallback, useEffect, useRef } from "react";
import { ApiError, api } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import {
  assertSessionEpoch,
  AuthSessionChangedError,
  getSessionEpoch,
  registerSessionReset,
} from "@/lib/session-reset";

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
  const mountedRef = useRef(true);
  const uploadSeqRef = useRef(0);

  useEffect(() => {
    mountedRef.current = true;
    const reset = () => {
      uploadSeqRef.current += 1;
      setUploading(false);
      setProgress(0);
      setError(null);
    };
    const unregister = registerSessionReset(reset);

    return () => {
      mountedRef.current = false;
      uploadSeqRef.current += 1;
      unregister();
    };
  }, []);

  const uploadWithResult = useCallback(async (file: File): Promise<MediaUploadResult> => {
    const uploadSeq = uploadSeqRef.current + 1;
    uploadSeqRef.current = uploadSeq;
    const sessionEpoch = getSessionEpoch();
    const canWriteState = () => (
      mountedRef.current
      && uploadSeqRef.current === uploadSeq
      && sessionEpoch === getSessionEpoch()
    );

    if (canWriteState()) {
      setUploading(true);
      setProgress(0);
      setError(null);
    }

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
      assertSessionEpoch(sessionEpoch);

      if (canWriteState()) {
        setProgress(100);
      }
      return { ok: true, asset };
    } catch (error) {
      const requestError = sessionEpoch === getSessionEpoch()
        ? error
        : new AuthSessionChangedError();
      const message = resolveMediaErrorMessage(requestError, "Failed to upload file");
      if (canWriteState()) {
        setError(message);
      }
      return { ok: false, error: message };
    } finally {
      if (canWriteState()) {
        setUploading(false);
      }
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
  const mountedRef = useRef(true);
  const requestSeqRef = useRef(0);
  const sessionSeqRef = useRef(0);

  const refresh = useCallback(async () => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    const sessionEpoch = getSessionEpoch();
    const canWriteState = () => (
      mountedRef.current
      && requestSeqRef.current === requestSeq
      && sessionEpoch === getSessionEpoch()
    );

    try {
      if (canWriteState()) {
        setLoading(true);
      }
      const data = await api<MediaAsset[]>("/v1/media");
      if (canWriteState()) {
        setAssets(data);
        setError(null);
      }
    } catch (error) {
      if (canWriteState()) {
        setError(resolveMediaErrorMessage(error, "Failed to load media assets"));
      }
    } finally {
      if (canWriteState()) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    const reset = () => {
      requestSeqRef.current += 1;
      sessionSeqRef.current += 1;
      setAssets([]);
      setError(null);

      if (getAccessToken()) {
        void refresh();
      } else {
        setLoading(false);
      }
    };
    const unregister = registerSessionReset(reset);

    return () => {
      mountedRef.current = false;
      requestSeqRef.current += 1;
      sessionSeqRef.current += 1;
      unregister();
    };
  }, [refresh]);

  const deleteAsset = useCallback(async (id: string) => {
    requestSeqRef.current += 1;
    const sessionSeq = sessionSeqRef.current;
    const sessionEpoch = getSessionEpoch();
    if (mountedRef.current) {
      setLoading(false);
    }
    try {
      await api(`/v1/media/${id}`, { method: "DELETE" });
    } catch (error) {
      assertSessionEpoch(sessionEpoch);
      throw error;
    }
    assertSessionEpoch(sessionEpoch);
    if (!mountedRef.current || sessionSeqRef.current !== sessionSeq) return;

    setAssets((prev) => prev.filter((a) => a.id !== id));
  }, []);

  return { assets, loading, error, refresh, deleteAsset };
}

export function getMediaUrl(id: string): string {
  return `${API_BASE}/v1/media/${id}`;
}
