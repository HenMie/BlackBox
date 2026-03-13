"use client";

import { useEffect, useRef, useCallback } from "react";
import { useTranslations } from "next-intl";
import { Loader2, Sparkles } from "lucide-react";
import { MomentCard } from "@/components/moment-card";
import { EmptyState } from "@/components/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { useMomentsFeed, useMomentActions } from "@/hooks/use-moments";

interface MomentsFeedProps {
  characterId?: string | null;
  characterName?: string;
}

export function MomentsFeed({ characterId, characterName }: MomentsFeedProps) {
  const { moments, setMoments, loading, error, hasMore, loadMore, refresh } =
    useMomentsFeed(characterId);
  const { toggleLike, addComment, loadInteractions } = useMomentActions();
  const sentinelRef = useRef<HTMLDivElement>(null);
  const t = useTranslations("moments");

  const handleLike = useCallback(async (momentId: string) => {
    const liked = await toggleLike(momentId);
    setMoments(prev => prev.map(m =>
      m.id === momentId
        ? { ...m, user_liked: liked, like_count: m.like_count + (liked ? 1 : -1) }
        : m
    ));
    return liked;
  }, [toggleLike, setMoments]);

  const handleComment = useCallback(async (momentId: string, content: string) => {
    const newComment = await addComment(momentId, content);
    setMoments(prev => prev.map(m =>
      m.id === momentId
        ? { ...m, interactions: [...m.interactions, newComment] }
        : m
    ));
    return newComment;
  }, [addComment, setMoments]);

  const handleInteractionsRefresh = useCallback(async (momentId: string) => {
    const interactions = await loadInteractions(momentId);
    setMoments(prev => prev.map(m =>
      m.id === momentId
        ? { ...m, interactions }
        : m
    ));
    return interactions;
  }, [loadInteractions, setMoments]);

  // Initial load
  useEffect(() => {
    refresh();
  }, [refresh]);

  // Infinite scroll via IntersectionObserver
  useEffect(() => {
    const sentinel = sentinelRef.current;
    if (!sentinel) return;

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0].isIntersecting && hasMore && !loading) {
          loadMore();
        }
      },
      { rootMargin: "200px" },
    );

    observer.observe(sentinel);
    return () => observer.disconnect();
  }, [hasMore, loading, loadMore]);

  if (error) {
    return (
      <div className="flex flex-1 items-center justify-center p-4 text-destructive">
        {t("loadFailed")}
      </div>
    );
  }

  if (!loading && moments.length === 0) {
    return (
      <EmptyState icon={Sparkles} title={t("noMoments")} className="flex-1" />
    );
  }

  return (
    <div className="flex-1 overflow-y-auto px-0 md:px-4">
      <div className="max-w-2xl mx-auto space-y-3 md:space-y-4 py-2">
      {loading && moments.length === 0 ? (
        // Skeleton loading state
        <>
          {[1, 2, 3].map(i => (
            <div key={i} className="rounded-2xl bg-card p-4 shadow-elevation-sm">
              <div className="flex items-center gap-3 mb-3">
                <Skeleton className="h-9 w-9 rounded-full" />
                <div className="space-y-2">
                  <Skeleton className="h-4 w-24" />
                  <Skeleton className="h-3 w-16" />
                </div>
              </div>
              <Skeleton className="h-80 w-full rounded-xl mb-3" />
              <div className="flex gap-4 mb-2">
                <Skeleton className="h-6 w-6" />
                <Skeleton className="h-6 w-6" />
              </div>
              <Skeleton className="h-4 w-32 mb-2" />
              <Skeleton className="h-16 w-full" />
            </div>
          ))}
        </>
      ) : (
        moments.map((moment) => (
        <MomentCard
          key={moment.id}
          moment={moment}
          onLike={handleLike}
          onComment={handleComment}
          onInteractionsRefresh={handleInteractionsRefresh}
          characterName={characterName}
          className="rounded-2xl bg-card shadow-elevation-sm hover:shadow-elevation-md transition-shadow duration-200"
        />
      ))
      )}

      {/* Sentinel for infinite scroll */}
      <div ref={sentinelRef} className="h-1" />

      {loading && (
        <div className="flex items-center justify-center py-4">
          <Loader2 className="size-5 animate-spin text-muted-foreground" />
        </div>
      )}
      </div>
    </div>
  );
}
