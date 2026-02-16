"use client";

import { useState, useCallback, useEffect } from "react";
import { api } from "@/lib/api";

// Request dedup cache – not a data source. Call invalidateStickerCache() after writes.
let _cache: StickerPack[] | null = null;
let _cacheTime = 0;
const STALE_MS = process.env.NODE_ENV === "development" ? 5_000 : 30_000;

export function invalidateStickerCache() {
  _cache = null;
  _cacheTime = 0;
}

export interface Sticker {
  id: string;
  pack_id: string;
  media_asset_id: string;
  label: string;
  trigger_keywords: string | null;
  emotion_tags: string | null;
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
    } catch {
      setError("Failed to load sticker packs");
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

  const refresh = useCallback(async () => {
    if (!packId) return;
    try {
      setLoading(true);
      const data = await api<StickerPackWithStickers>(`/v1/stickers/packs/${packId}`);
      setPack(data);
    } catch {
      setPack(null);
    } finally {
      setLoading(false);
    }
  }, [packId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const addSticker = useCallback(
    async (mediaAssetId: string, label: string, triggerKeywords?: string, emotionTags?: string) => {
      if (!packId) return null;
      const sticker = await api<Sticker>(`/v1/stickers/packs/${packId}/stickers`, {
        method: "POST",
        body: JSON.stringify({
          media_asset_id: mediaAssetId,
          label,
          trigger_keywords: triggerKeywords || null,
          emotion_tags: emotionTags || null,
        }),
      });
      setPack((prev) =>
        prev ? { ...prev, stickers: [...prev.stickers, sticker] } : prev
      );
      return sticker;
    },
    [packId]
  );

  const deleteSticker = useCallback(async (stickerId: string) => {
    await api(`/v1/stickers/stickers/${stickerId}`, { method: "DELETE" });
    setPack((prev) =>
      prev
        ? { ...prev, stickers: prev.stickers.filter((s) => s.id !== stickerId) }
        : prev
    );
  }, []);

  return { pack, loading, refresh, addSticker, deleteSticker };
}

export function useStickerSearch() {
  const [results, setResults] = useState<Sticker[]>([]);
  const [searching, setSearching] = useState(false);

  const search = useCallback(async (query: string) => {
    if (!query.trim()) {
      setResults([]);
      return;
    }
    try {
      setSearching(true);
      const data = await api<Sticker[]>(`/v1/stickers/search?q=${encodeURIComponent(query)}`);
      setResults(data);
    } catch {
      setResults([]);
    } finally {
      setSearching(false);
    }
  }, []);

  return { results, searching, search };
}
