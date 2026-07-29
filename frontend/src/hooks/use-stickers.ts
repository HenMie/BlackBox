"use client";

import { useState, useCallback, useEffect, useRef } from "react";
import { ApiError, api } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import { registerSessionReset } from "@/lib/session-reset";

// Request dedup cache – not a data source. Call invalidateStickerCache() after writes.
let _cache: StickerPack[] | null = null;
let _cacheTime = 0;
const STALE_MS = process.env.NODE_ENV === "development" ? 5_000 : 30_000;
const stickerSessionListeners = new Set<(hasSession: boolean) => void>();

function resolveStickerHookError(error: unknown, fallback: string) {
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

export function invalidateStickerCache() {
  _cache = null;
  _cacheTime = 0;
}

export function resetStickerSession() {
  invalidateStickerCache();
  const hasSession = Boolean(getAccessToken());
  stickerSessionListeners.forEach((listener) => listener(hasSession));
}

registerSessionReset(resetStickerSession);

function useStickerSessionReset(listener: (hasSession: boolean) => void) {
  useEffect(() => {
    stickerSessionListeners.add(listener);
    return () => {
      stickerSessionListeners.delete(listener);
    };
  }, [listener]);
}

export interface Sticker {
  id: string;
  pack_id: string;
  media_asset_id: string;
  tags: string;
  created_at: string;
}

export interface StickerPack {
  id: string;
  name: string;
  cover_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface StickerPackWithStickers extends StickerPack {
  stickers: Sticker[];
}

export function useStickerPacks() {
  const [packs, setPacks] = useState<StickerPack[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);
  const sessionSeqRef = useRef(0);
  const loadedRef = useRef(false);

  const refresh = useCallback(async () => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    try {
      setLoading(true);
      invalidateStickerCache();
      const data = await api<StickerPack[]>("/v1/stickers/packs");
      if (requestSeqRef.current !== requestSeq) return;
      if (data.length > 0) {
        _cache = data;
        _cacheTime = Date.now();
      }
      setPacks(data);
      loadedRef.current = true;
      setError(null);
    } catch (error) {
      if (requestSeqRef.current !== requestSeq) return;
      setError(resolveStickerHookError(error, "Failed to load sticker packs"));
    } finally {
      if (requestSeqRef.current !== requestSeq) return;
      setLoading(false);
    }
  }, []);

  const resetSession = useCallback((hasSession: boolean) => {
    requestSeqRef.current += 1;
    sessionSeqRef.current += 1;
    loadedRef.current = false;
    setPacks([]);
    setError(null);
    if (hasSession) {
      void refresh();
    } else {
      setLoading(false);
    }
  }, [refresh]);

  useStickerSessionReset(resetSession);

  useEffect(() => {
    if (_cache && Date.now() - _cacheTime < STALE_MS) {
      setPacks(_cache);
      loadedRef.current = true;
      setLoading(false);
      return;
    }
    refresh();
  }, [refresh]);

  const createPack = useCallback(async (name: string) => {
    const sessionSeq = sessionSeqRef.current;
    const pack = await api<StickerPack>("/v1/stickers/packs", {
      method: "POST",
      body: JSON.stringify({ name }),
    });
    if (sessionSeqRef.current !== sessionSeq) return pack;
    if (!loadedRef.current) {
      await refresh();
      return pack;
    }
    requestSeqRef.current += 1;
    invalidateStickerCache();
    setLoading(false);
    setPacks((prev) => [...prev, pack]);
    return pack;
  }, [refresh]);

  const updatePack = useCallback(async (id: string, name: string) => {
    const sessionSeq = sessionSeqRef.current;
    const pack = await api<StickerPack>(`/v1/stickers/packs/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ name }),
    });
    if (sessionSeqRef.current !== sessionSeq) return pack;
    if (!loadedRef.current) {
      await refresh();
      return pack;
    }
    requestSeqRef.current += 1;
    invalidateStickerCache();
    setLoading(false);
    setPacks((prev) => prev.map((p) => (p.id === id ? pack : p)));
    return pack;
  }, [refresh]);

  const deletePack = useCallback(async (id: string) => {
    const sessionSeq = sessionSeqRef.current;
    await api(`/v1/stickers/packs/${id}`, { method: "DELETE" });
    if (sessionSeqRef.current !== sessionSeq) return;
    if (!loadedRef.current) {
      await refresh();
      return;
    }
    requestSeqRef.current += 1;
    invalidateStickerCache();
    setLoading(false);
    setPacks((prev) => prev.filter((p) => p.id !== id));
  }, [refresh]);

  return { packs, loading, error, refresh, createPack, updatePack, deletePack };
}

export function useStickerPackDetail(packId: string | null) {
  const [pack, setPack] = useState<StickerPackWithStickers | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const packKey = packId ?? "none";
  const requestSeqRef = useRef(0);
  const latestPackKeyRef = useRef(packKey);
  const loadedPackKeyRef = useRef<string | null>(null);
  const sessionSeqRef = useRef(0);

  useEffect(() => {
    latestPackKeyRef.current = packKey;
    requestSeqRef.current += 1;
  }, [packKey]);

  const refresh = useCallback(async () => {
    const requestPackKey = packKey;
    if (latestPackKeyRef.current !== requestPackKey) return;

    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    if (!packId) {
      setPack(null);
      setError(null);
      setLoading(false);
      loadedPackKeyRef.current = requestPackKey;
      return;
    }
    try {
      setLoading(true);
      setError(null);
      if (loadedPackKeyRef.current !== requestPackKey) {
        setPack(null);
      }
      const data = await api<StickerPackWithStickers>(`/v1/stickers/packs/${packId}`);
      if (latestPackKeyRef.current !== requestPackKey || requestSeqRef.current !== requestSeq) return;

      setPack(data);
      loadedPackKeyRef.current = requestPackKey;
      setError(null);
    } catch (error) {
      if (latestPackKeyRef.current !== requestPackKey || requestSeqRef.current !== requestSeq) return;

      setError(resolveStickerHookError(error, "Failed to load sticker pack"));
    } finally {
      if (latestPackKeyRef.current !== requestPackKey || requestSeqRef.current !== requestSeq) return;

      setLoading(false);
    }
  }, [packId, packKey]);

  const resetSession = useCallback(() => {
    requestSeqRef.current += 1;
    sessionSeqRef.current += 1;
    loadedPackKeyRef.current = null;
    setPack(null);
    setError(null);
    setLoading(false);
  }, []);

  useStickerSessionReset(resetSession);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const addStickerToPack = useCallback(
    async (targetPackId: string, mediaAssetId: string, tags: string) => {
      const sessionSeq = sessionSeqRef.current;
      const sticker = await api<Sticker>(`/v1/stickers/packs/${targetPackId}/stickers`, {
        method: "POST",
        body: JSON.stringify({
          media_asset_id: mediaAssetId,
          tags,
        }),
      });
      if (
        sessionSeqRef.current === sessionSeq &&
        latestPackKeyRef.current === targetPackId
      ) {
        if (loadedPackKeyRef.current !== targetPackId) {
          await refresh();
          return sticker;
        }
        requestSeqRef.current += 1;
        setLoading(false);
        setPack((prev) =>
          prev ? { ...prev, stickers: [...prev.stickers, sticker] } : prev
        );
      }
      return sticker;
    },
    [refresh]
  );

  const addSticker = useCallback(
    async (mediaAssetId: string, tags: string) => {
      if (!packId) return null;
      return addStickerToPack(packId, mediaAssetId, tags);
    },
    [addStickerToPack, packId]
  );

  const deleteSticker = useCallback(async (stickerId: string) => {
    const requestPackKey = latestPackKeyRef.current;
    const sessionSeq = sessionSeqRef.current;
    await api(`/v1/stickers/stickers/${stickerId}`, { method: "DELETE" });
    if (
      sessionSeqRef.current !== sessionSeq ||
      latestPackKeyRef.current !== requestPackKey
    ) return;

    if (loadedPackKeyRef.current !== requestPackKey) {
      await refresh();
      return;
    }
    requestSeqRef.current += 1;
    setLoading(false);
    setPack((prev) =>
      prev
        ? { ...prev, stickers: prev.stickers.filter((s) => s.id !== stickerId) }
        : prev
    );
  }, [refresh]);

  return { pack, loading, error, refresh, addSticker, addStickerToPack, deleteSticker };
}

export function useStickerSearch(errorFallback = "Failed to search stickers") {
  const [results, setResults] = useState<Sticker[]>([]);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);
  const resultsQueryRef = useRef<string | null>(null);

  const search = useCallback(async (query: string) => {
    const normalizedQuery = query.trim();
    if (!normalizedQuery) {
      requestSeqRef.current += 1;
      setResults([]);
      resultsQueryRef.current = null;
      setError(null);
      setSearching(false);
      return;
    }
    const previousResultsQuery = resultsQueryRef.current;
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    try {
      setSearching(true);
      setError(null);
      const data = await api<Sticker[]>(`/v1/stickers/search?q=${encodeURIComponent(normalizedQuery)}`);
      if (requestSeqRef.current !== requestSeq) return;

      setResults(data);
      resultsQueryRef.current = normalizedQuery;
    } catch (error) {
      if (requestSeqRef.current !== requestSeq) return;

      if (previousResultsQuery !== normalizedQuery) {
        setResults([]);
        resultsQueryRef.current = null;
      }
      setError(resolveStickerHookError(error, errorFallback));
    } finally {
      if (requestSeqRef.current !== requestSeq) return;

      setSearching(false);
    }
  }, [errorFallback]);

  const resetSession = useCallback(() => {
    requestSeqRef.current += 1;
    resultsQueryRef.current = null;
    setResults([]);
    setError(null);
    setSearching(false);
  }, []);

  useStickerSessionReset(resetSession);

  return { results, searching, error, search };
}
