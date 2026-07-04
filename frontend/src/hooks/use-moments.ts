"use client";

import { useState, useCallback, useRef } from "react";
import { api } from "@/lib/api";

export interface MomentInteraction {
  id: string;
  moment_id: string;
  user_id: string;
  interaction_type: "like" | "comment";
  content: string | null;
  actor_type: "user" | "ai";
  created_at: string;
}

export interface MomentMedia {
  id: string;
  media_asset_id: string;
  display_order: number;
}

export interface Moment {
  id: string;
  user_id: string;
  character_id: string;
  content: string;
  trigger_type: string;
  published_at: string;
  created_at: string;
  media: MomentMedia[];
  interactions: MomentInteraction[];
  like_count: number;
  comment_count: number;
  user_liked: boolean;
}

export interface MomentWithCharacter extends Moment {
  character_name: string;
  character_avatar_url: string | null;
}

interface FeedResponse {
  moments: Moment[];
  next_cursor: string | null;
}

const MOMENTS_FEED_ERROR = "Failed to load moments feed";

function resolveMomentErrorMessage(error: unknown): string {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }

  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }

  return MOMENTS_FEED_ERROR;
}

export function useMomentsFeed(characterId?: string | null) {
  const [moments, setMoments] = useState<Moment[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const cursorRef = useRef<string | null>(null);
  const hasMoreRef = useRef(true);

  const loadMore = useCallback(async () => {
    if (loading || !hasMoreRef.current) return;
    setLoading(true);
    setError(null);

    try {
      const params = new URLSearchParams();
      if (characterId) params.set("character_id", characterId);
      if (cursorRef.current) params.set("cursor", cursorRef.current);
      params.set("limit", "20");

      const data = await api<FeedResponse>(`/v1/moments/feed?${params}`);
      setMoments((prev) => [...prev, ...data.moments]);
      cursorRef.current = data.next_cursor;
      hasMoreRef.current = data.next_cursor !== null;
    } catch (error) {
      setError(resolveMomentErrorMessage(error));
    } finally {
      setLoading(false);
    }
  }, [characterId, loading]);

  const refresh = useCallback(async () => {
    cursorRef.current = null;
    hasMoreRef.current = true;
    setMoments([]);
    setLoading(true);
    setError(null);

    try {
      const params = new URLSearchParams();
      if (characterId) params.set("character_id", characterId);
      params.set("limit", "20");

      const data = await api<FeedResponse>(`/v1/moments/feed?${params}`);
      setMoments(data.moments);
      cursorRef.current = data.next_cursor;
      hasMoreRef.current = data.next_cursor !== null;
    } catch (error) {
      setError(resolveMomentErrorMessage(error));
    } finally {
      setLoading(false);
    }
  }, [characterId]);

  const hasMore = hasMoreRef.current;

  return { moments, setMoments, loading, error, hasMore, loadMore, refresh };
}

export function useMomentActions() {
  const [acting, setActing] = useState(false);

  const toggleLike = useCallback(async (momentId: string) => {
    setActing(true);
    try {
      const result = await api<{ liked: boolean }>(
        `/v1/moments/${momentId}/like`,
        { method: "POST" },
      );
      return result.liked;
    } finally {
      setActing(false);
    }
  }, []);

  const addComment = useCallback(async (momentId: string, content: string) => {
    setActing(true);
    try {
      return await api<MomentInteraction>(
        `/v1/moments/${momentId}/comment`,
        {
          method: "POST",
          body: JSON.stringify({ content }),
        },
      );
    } finally {
      setActing(false);
    }
  }, []);

  const loadInteractions = useCallback(async (momentId: string) => {
    return api<MomentInteraction[]>(`/v1/moments/${momentId}/interactions`);
  }, []);

  return { acting, toggleLike, addComment, loadInteractions };
}

export function enrichMoments(
  moments: Moment[],
  characterMap: Map<string, { name: string; avatar_url: string | null }>
): MomentWithCharacter[] {
  return moments.map((m) => {
    const char = characterMap.get(m.character_id);
    return {
      ...m,
      character_name: char?.name ?? "AI",
      character_avatar_url: char?.avatar_url ?? null,
    };
  });
}
