"use client";

import { useEffect, useRef, useCallback, useId, useMemo } from "react";
import { useTranslations } from "next-intl";
import { Loader2, RefreshCw, Sparkles } from "lucide-react";
import { MomentCard } from "@/components/moment-card";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { MomentCommentIntent } from "@/lib/moment-comment-drafts";
import { useMomentsFeed, useMomentActions, enrichMoments } from "@/hooks/use-moments";

interface MomentsFeedProps {
  characterId?: string | null;
  characterMap: Map<string, { name: string; avatar_url: string | null }>;
  showContextHeader?: boolean;
}

export function MomentsFeed({
  characterId,
  characterMap,
  showContextHeader = true,
}: MomentsFeedProps) {
  const { moments, setMoments, loading, error, hasMore, loadMore, refresh } =
    useMomentsFeed(characterId);
  const { setLike, addComment, loadInteractions } = useMomentActions();
  const sentinelRef = useRef<HTMLDivElement>(null);
  const errorTitleId = useId();
  const errorDetailId = useId();
  const t = useTranslations("moments");
  const ts = useTranslations("social");

  const enrichedMoments = useMemo(
    () => enrichMoments(moments, characterMap),
    [moments, characterMap],
  );

  const selectedCharacter = characterId ? characterMap.get(characterId) : null;
  const contextTitle = selectedCharacter
    ? t("emptyTitle", { name: selectedCharacter.name })
    : t("emptyTitleAll");
  const contextDescription = selectedCharacter
    ? ts("feedContextSelected", { name: selectedCharacter.name })
    : ts("feedContextAll");
  const errorMessage = error?.trim() ?? "";

  const handleLike = useCallback(async (momentId: string) => {
    const current = moments.find((moment) => moment.id === momentId);
    if (!current) throw new Error("Moment no longer available");
    const liked = await setLike(momentId, !current.user_liked);
    setMoments((prev) =>
      prev.map((m) =>
        m.id === momentId
          ? { ...m, user_liked: liked, like_count: m.like_count + Number(liked) - Number(m.user_liked) }
          : m,
      ),
    );
    return liked;
  }, [setLike, setMoments, moments]);

  const handleComment = useCallback(async (momentId: string, intent: MomentCommentIntent) => {
    const newComment = await addComment(momentId, intent);
    setMoments((prev) =>
      prev.map((m) =>
        m.id === momentId && !m.interactions.some((interaction) => interaction.id === newComment.id)
          ? { ...m, interactions: [...m.interactions, newComment], comment_count: m.comment_count + 1 }
          : m,
      ),
    );
    return newComment;
  }, [addComment, setMoments]);

  const handleInteractionsRefresh = useCallback(async (momentId: string) => {
    const interactions = await loadInteractions(momentId);
    setMoments((prev) =>
      prev.map((m) =>
        m.id === momentId
          ? { ...m, interactions }
          : m,
      ),
    );
    return interactions;
  }, [loadInteractions, setMoments]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  useEffect(() => {
    const sentinel = sentinelRef.current;
    if (!sentinel || error) return;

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
  }, [error, hasMore, loading, loadMore]);

  const renderContextHeader = () => (
    <section className="social-feed-context mx-auto w-full max-w-2xl px-4 pt-4 md:px-6 md:pt-5">
      <div className="social-feed-context-card overflow-hidden rounded-[28px] bg-card/95 p-5 backdrop-blur-sm md:p-6">
        <div className="flex items-start justify-between gap-4">
          <div className="space-y-2">
            <span className="social-feed-context-kicker inline-flex items-center rounded-full border border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)] px-3 py-1 text-[11px] font-medium uppercase tracking-[0.24em] text-[color:var(--theme-shell-accent)]">
              {characterId ? ts("characterTimeline") : ts("moments")}
            </span>
            <div className="space-y-1">
              <h2 className="text-xl font-semibold tracking-tight text-foreground md:text-2xl">
                {contextTitle}
              </h2>
              <p className="max-w-xl text-sm leading-6 text-muted-foreground md:text-[15px]">
                {contextDescription}
              </p>
            </div>
          </div>
          <div className="hidden rounded-full border border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)]/70 px-3 py-1.5 text-[11px] uppercase tracking-[0.22em] text-[color:var(--theme-shell-accent)] md:block">
            {characterId ? ts("generateMoment") : ts("allCharacters")}
          </div>
        </div>
      </div>
    </section>
  );

  if (error && moments.length === 0) {
    return (
      <div className="flex flex-1 flex-col overflow-y-auto">
        {showContextHeader ? renderContextHeader() : null}
        <div className="flex flex-1 items-center justify-center px-4 py-8 md:px-6">
          <div
            role="alert"
            aria-labelledby={errorTitleId}
            aria-describedby={errorMessage ? errorDetailId : undefined}
            className="social-feed-state-card w-full max-w-lg rounded-[28px] bg-card/95 p-8 text-center backdrop-blur-sm"
          >
            <div className="mx-auto mb-4 inline-flex size-16 items-center justify-center rounded-full border border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)] text-[color:var(--theme-shell-accent)]">
              <Sparkles className="size-8" />
            </div>
            <h3 id={errorTitleId} className="text-lg font-semibold text-foreground">
              {t("loadFailed")}
            </h3>
            {errorMessage ? (
              <p
                id={errorDetailId}
                className="mt-2 rounded-2xl border border-destructive/20 bg-destructive/10 px-3 py-2 text-sm leading-6 text-destructive"
              >
                {t("errorDetail", { message: errorMessage })}
              </p>
            ) : null}
            <p className="mt-2 text-sm leading-6 text-muted-foreground">
              {characterId
                ? ts("emptyStateHintSelected", { name: selectedCharacter?.name ?? ts("moments") })
                : ts("emptyStateHintAll")}
            </p>
            <Button
              type="button"
              title={ts("retry")}
              className="mt-5 rounded-full px-5"
              variant="outline"
              size="sm"
              onClick={refresh}
            >
              {ts("retry")}
            </Button>
          </div>
        </div>
      </div>
    );
  }

  if (!loading && moments.length === 0) {
    const charName = characterId ? characterMap.get(characterId)?.name : undefined;
    return (
      <div className="flex flex-1 flex-col overflow-y-auto">
        {showContextHeader ? renderContextHeader() : null}
        <div className="flex flex-1 items-center justify-center px-4 py-8 md:px-6">
          <div className="social-feed-state-card w-full max-w-lg rounded-[28px] bg-card/95 p-8 text-center backdrop-blur-sm">
            <div className="mx-auto mb-4 inline-flex size-16 items-center justify-center rounded-full border border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)] text-[color:var(--theme-shell-accent)]">
              <Sparkles className="size-8" />
            </div>
            <h3 className="text-lg font-semibold text-foreground">
              {charName ? t("emptyTitle", { name: charName }) : t("emptyTitleAll")}
            </h3>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">
              {characterId
                ? ts("emptyStateHintSelected", { name: charName ?? ts("moments") })
                : ts("emptyStateHintAll")}
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-col overflow-y-auto">
      {showContextHeader ? renderContextHeader() : null}
      <div className="flex-1 px-0 pb-6 md:px-4 md:pb-8">
        <div className="mx-auto max-w-[680px] space-y-4 px-4 pt-5 md:space-y-5 md:px-2 md:pt-7">
          {loading && moments.length === 0 ? (
            <>
              {[1, 2, 3].map((i) => (
                <div
                  key={i}
                  className="journal-entry-surface rounded-lg p-5 shadow-none"
                >
                  <div className="mb-4 flex items-center gap-3">
                    <Skeleton className="h-10 w-10 rounded-full" />
                    <div className="space-y-2">
                      <Skeleton className="h-4 w-28" />
                      <Skeleton className="h-3 w-20" />
                    </div>
                  </div>
                  <Skeleton className="mb-3 h-64 w-full rounded-lg" />
                  <div className="mb-3 flex gap-3">
                    <Skeleton className="h-10 w-28 rounded-full" />
                    <Skeleton className="h-10 w-32 rounded-full" />
                  </div>
                  <Skeleton className="h-4 w-36" />
                </div>
              ))}
            </>
          ) : (
            enrichedMoments.map((moment) => (
              <MomentCard
                key={moment.id}
                moment={moment}
                onLike={handleLike}
                onComment={handleComment}
                onInteractionsRefresh={handleInteractionsRefresh}
              />
            ))
          )}

          <div ref={sentinelRef} className="h-1" />

          {loading && moments.length > 0 ? (
            <div className="py-4 text-center text-sm text-muted-foreground">
              <div className="inline-flex items-center gap-2 rounded-full border border-[color:var(--theme-shell-accent-border)] bg-card/95 px-4 py-2">
                <Loader2 className="size-4 animate-spin text-[color:var(--theme-shell-accent)]" />
                <span>{t("loadingMore")}</span>
              </div>
            </div>
          ) : null}

          {error && moments.length > 0 ? (
            <div
              role="alert"
              aria-labelledby={errorTitleId}
              aria-describedby={errorMessage ? errorDetailId : undefined}
              className="flex flex-col gap-3 rounded-2xl border border-destructive/20 bg-destructive/8 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="min-w-0">
                <p id={errorTitleId} className="text-sm font-medium text-foreground">
                  {t("loadFailed")}
                </p>
                {errorMessage ? (
                  <p id={errorDetailId} className="mt-1 text-sm leading-5 text-destructive">
                    {t("errorDetail", { message: errorMessage })}
                  </p>
                ) : null}
              </div>
              <Button
                type="button"
                title={ts("retry")}
                className="shrink-0 rounded-full"
                variant="outline"
                size="sm"
                onClick={() => void loadMore()}
              >
                <RefreshCw aria-hidden="true" className="size-3.5" />
                {ts("retry")}
              </Button>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}
