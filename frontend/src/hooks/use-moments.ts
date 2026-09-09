"use client";

import { useState, useCallback, useEffect, useRef } from "react";
import { api } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import { registerSessionReset } from "@/lib/session-reset";
import type { MomentCommentIntent } from "@/lib/moment-comment-drafts";

export interface MomentInteraction {
  id: string;
  moment_id: string;
  user_id: string;
  interaction_type: "like" | "comment";
  content: string | null;
  actor_type: "user" | "ai";
  created_at: string;
  user_profile_id?: string | null;
  user_profile_username?: string | null;
  reply_task_id?: string | null;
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
  const requestVersionRef = useRef(0);
  const inFlightRequestVersionRef = useRef<number | null>(null);

  const resetFeedState = useCallback(() => {
    requestVersionRef.current += 1;
    inFlightRequestVersionRef.current = null;
    cursorRef.current = null;
    hasMoreRef.current = true;
    setMoments([]);
    setError(null);
    setLoading(false);
  }, []);

  useEffect(() => {
    resetFeedState();
  }, [characterId, resetFeedState]);

  const loadMore = useCallback(async () => {
    if (inFlightRequestVersionRef.current !== null || !hasMoreRef.current) return;
    const requestVersion = requestVersionRef.current + 1;
    requestVersionRef.current = requestVersion;
    inFlightRequestVersionRef.current = requestVersion;
    setLoading(true);
    setError(null);

    try {
      const params = new URLSearchParams();
      if (characterId) params.set("character_id", characterId);
      if (cursorRef.current) params.set("cursor", cursorRef.current);
      params.set("limit", "20");

      const data = await api<FeedResponse>(`/v1/moments/feed?${params}`);
      if (requestVersion !== requestVersionRef.current) return;
      setMoments((prev) => [...prev, ...data.moments]);
      cursorRef.current = data.next_cursor;
      hasMoreRef.current = data.next_cursor !== null;
    } catch (error) {
      if (requestVersion !== requestVersionRef.current) return;
      setError(resolveMomentErrorMessage(error));
    } finally {
      if (inFlightRequestVersionRef.current === requestVersion) {
        inFlightRequestVersionRef.current = null;
      }
      if (requestVersion === requestVersionRef.current) {
        setLoading(false);
      }
    }
  }, [characterId]);

  const refresh = useCallback(async () => {
    const requestVersion = requestVersionRef.current + 1;
    requestVersionRef.current = requestVersion;
    inFlightRequestVersionRef.current = requestVersion;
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
      if (requestVersion !== requestVersionRef.current) return;
      setMoments(data.moments);
      cursorRef.current = data.next_cursor;
      hasMoreRef.current = data.next_cursor !== null;
    } catch (error) {
      if (requestVersion !== requestVersionRef.current) return;
      setError(resolveMomentErrorMessage(error));
    } finally {
      if (inFlightRequestVersionRef.current === requestVersion) {
        inFlightRequestVersionRef.current = null;
      }
      if (requestVersion === requestVersionRef.current) {
        setLoading(false);
      }
    }
  }, [characterId]);

  useEffect(
    () =>
      registerSessionReset(() => {
        resetFeedState();
        if (getAccessToken()) {
          void refresh();
        }
      }),
    [refresh, resetFeedState],
  );

  const hasMore = hasMoreRef.current;

  return { moments, setMoments, loading, error, hasMore, loadMore, refresh };
}

export function useMomentActions() {
  const [acting, setActing] = useState(false);
  const mountedRef = useRef(true);
  const actionSessionRef = useRef(0);
  const pendingActionsRef = useRef(0);

  useEffect(() => {
    mountedRef.current = true;
    const reset = () => {
      actionSessionRef.current += 1;
      pendingActionsRef.current = 0;
      setActing(false);
    };
    const unregister = registerSessionReset(reset);

    return () => {
      mountedRef.current = false;
      actionSessionRef.current += 1;
      pendingActionsRef.current = 0;
      unregister();
    };
  }, []);

  const runTrackedAction = useCallback(async <T,>(request: () => Promise<T>): Promise<T> => {
    const actionSession = actionSessionRef.current;
    pendingActionsRef.current += 1;
    if (mountedRef.current) {
      setActing(true);
    }

    try {
      return await request();
    } finally {
      if (mountedRef.current && actionSessionRef.current === actionSession) {
        pendingActionsRef.current = Math.max(0, pendingActionsRef.current - 1);
        setActing(pendingActionsRef.current > 0);
      }
    }
  }, []);

  const setLike = useCallback(async (momentId: string, liked: boolean) => {
    const result = await runTrackedAction(() =>
      api<{ liked: boolean }>(
        `/v1/moments/${momentId}/like`,
        { method: "PUT", body: JSON.stringify({ liked }) },
      ),
    );
    return result.liked;
  }, [runTrackedAction]);

  const addComment = useCallback(async (momentId: string, intent: MomentCommentIntent) => {
    return runTrackedAction(async () => {
      return api<MomentInteraction>(
        `/v1/moments/${momentId}/comment`,
        {
          method: "POST",
          headers: { "Idempotency-Key": intent.key },
          body: JSON.stringify({
            content: intent.content,
            user_profile_id: intent.profileId,
          }),
        },
      );
    });
  }, [runTrackedAction]);

  const loadInteractions = useCallback(async (momentId: string) => {
    return api<MomentInteraction[]>(`/v1/moments/${momentId}/interactions`);
  }, []);

  return { acting, setLike, addComment, loadInteractions };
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
