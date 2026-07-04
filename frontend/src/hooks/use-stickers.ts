"use client";

import { useState, useCallback, useEffect } from "react";
import { ApiError, api } from "@/lib/api";

// Request dedup cache – not a data source. Call invalidateStickerCache() after writes.
let _cache: StickerPack[] | null = null;
let _cacheTime = 0;
const STALE_MS = process.env.NODE_ENV === "development" ? 5_000 : 30_000;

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

  const refresh = useCallback(async () => {
    try {
      setLoading(true);
      invalidateStickerCache();
      const data = await api<StickerPack[]>("/v1/stickers/packs");
      if (data.length > 0) {
        _cache = data;
        _cacheTime = Date.now();
      }
      setPacks(data);
      setError(null);
    } catch (error) {
      setError(resolveStickerHookError(error, "Failed to load sticker packs"));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (_cache && Date.now() - _cacheTime < STALE_MS) {
      setPacks(_cache);
      setLoading(false);
      return;
    }
    refresh();
  }, [refresh]);

  const createPack = useCallback(async (name: string) => {
    const pack = await api<StickerPack>("/v1/stickers/packs", {
      method: "POST",
      body: JSON.stringify({ name }),
    });
    invalidateStickerCache();
    setPacks((prev) => [...prev, pack]);
    return pack;
  }, []);

  const updatePack = useCallback(async (id: string, name: string) => {
    const pack = await api<StickerPack>(`/v1/stickers/packs/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ name }),
    });
    invalidateStickerCache();
    setPacks((prev) => prev.map((p) => (p.id === id ? pack : p)));
    return pack;
  }, []);

  const deletePack = useCallback(async (id: string) => {
    await api(`/v1/stickers/packs/${id}`, { method: "DELETE" });
    invalidateStickerCache();
    setPacks((prev) => prev.filter((p) => p.id !== id));
  }, []);

  return { packs, loading, error, refresh, createPack, updatePack, deletePack };
}

export function useStickerPackDetail(packId: string | null) {
  const [pack, setPack] = useState<StickerPackWithStickers | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (!packId) {
      setPack(null);
      setError(null);
      return;
    }
    try {
      setLoading(true);
      const data = await api<StickerPackWithStickers>(`/v1/stickers/packs/${packId}`);
      setPack(data);
      setError(null);
    } catch (error) {
      setError(resolveStickerHookError(error, "Failed to load sticker pack"));
    } finally {
      setLoading(false);
    }
  }, [packId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const addStickerToPack = useCallback(
    async (targetPackId: string, mediaAssetId: string, tags: string) => {
      const sticker = await api<Sticker>(`/v1/stickers/packs/${targetPackId}/stickers`, {
        method: "POST",
        body: JSON.stringify({
          media_asset_id: mediaAssetId,
          tags,
        }),
      });
      if (targetPackId === packId) {
        setPack((prev) =>
          prev ? { ...prev, stickers: [...prev.stickers, sticker] } : prev
        );
      }
      return sticker;
    },
    [packId]
  );

  const addSticker = useCallback(
    async (mediaAssetId: string, tags: string) => {
      if (!packId) return null;
      return addStickerToPack(packId, mediaAssetId, tags);
    },
    [addStickerToPack, packId]
  );

  const deleteSticker = useCallback(async (stickerId: string) => {
    await api(`/v1/stickers/stickers/${stickerId}`, { method: "DELETE" });
    setPack((prev) =>
      prev
        ? { ...prev, stickers: prev.stickers.filter((s) => s.id !== stickerId) }
        : prev
    );
  }, []);

  return { pack, loading, error, refresh, addSticker, addStickerToPack, deleteSticker };
}

export function useStickerSearch(errorFallback = "Failed to search stickers") {
  const [results, setResults] = useState<Sticker[]>([]);
  const [resultsQuery, setResultsQuery] = useState<string | null>(null);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const search = useCallback(async (query: string) => {
    const normalizedQuery = query.trim();
    if (!normalizedQuery) {
      setResults([]);
      setResultsQuery(null);
      setError(null);
      return;
    }
    try {
      setSearching(true);
      setError(null);
      const data = await api<Sticker[]>(`/v1/stickers/search?q=${encodeURIComponent(normalizedQuery)}`);
      setResults(data);
      setResultsQuery(normalizedQuery);
    } catch (error) {
      if (resultsQuery !== normalizedQuery) {
        setResults([]);
        setResultsQuery(null);
      }
      setError(resolveStickerHookError(error, errorFallback));
    } finally {
      setSearching(false);
    }
  }, [errorFallback, resultsQuery]);

  return { results, searching, error, search };
}
