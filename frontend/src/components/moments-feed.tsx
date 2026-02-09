"use client";

import { useEffect, useRef, useCallback } from "react";
import { useTranslations } from "next-intl";
import { Loader2 } from "lucide-react";
import { MomentCard } from "@/components/moment-card";
import { useMomentsFeed, useMomentActions } from "@/hooks/use-moments";

interface MomentsFeedProps {
  characterId?: string | null;
}

export function MomentsFeed({ characterId }: MomentsFeedProps) {
  const { moments, loading, error, hasMore, loadMore, refresh } =
    useMomentsFeed(characterId);
  const { toggleLike, addComment, loadInteractions } = useMomentActions();
  const sentinelRef = useRef<HTMLDivElement>(null);
  const t = useTranslations("moments");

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
        {error}
      </div>
    );
  }

  if (!loading && moments.length === 0) {
    return (
      <div className="flex flex-1 items-center justify-center p-4 text-muted-foreground">
        {t("noMoments")}
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto">
      {moments.map((moment) => (
        <MomentCard
          key={moment.id}
          moment={moment}
          onLike={toggleLike}
          onComment={addComment}
          onInteractionsRefresh={loadInteractions}
        />
      ))}

      {/* Sentinel for infinite scroll */}
      <div ref={sentinelRef} className="h-1" />

      {loading && (
        <div className="flex items-center justify-center py-4">
          <Loader2 className="size-5 animate-spin text-muted-foreground" />
        </div>
      )}
    </div>
  );
}
