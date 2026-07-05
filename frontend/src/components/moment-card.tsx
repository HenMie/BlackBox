"use client";

import { useState, useCallback, useId, useRef, useEffect } from "react";
import { useTranslations } from "next-intl";
import { Heart, MessageCircle, X } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { LikeBounce, CardReveal } from "@/components/motion";
import { getMediaUrl } from "@/hooks/use-media";
import { useRelativeTime } from "@/hooks/use-relative-time";
import type { MomentWithCharacter, MomentInteraction } from "@/hooks/use-moments";

interface MomentCardProps {
  moment: MomentWithCharacter;
  onLike: (momentId: string) => Promise<boolean>;
  onComment: (momentId: string, content: string) => Promise<MomentInteraction>;
  onInteractionsRefresh?: (momentId: string) => Promise<MomentInteraction[]>;
  className?: string;
}

interface MomentActionErrorState {
  readonly title: string;
  readonly message: string;
}

function resolveInteractionErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }

  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }

  return fallback;
}

export function MomentCard({
  moment,
  onLike,
  onComment,
  onInteractionsRefresh,
  className,
}: MomentCardProps) {
  const t = useTranslations("moments");
  const tc = useTranslations("common");
  const actionErrorTitleId = useId();
  const actionErrorDetailId = useId();
  const displayName = moment.character_name || t("defaultCharacterName");
  const liked = moment.user_liked;
  const likeCount = moment.like_count;
  const comments = moment.interactions.filter((i) => i.interaction_type === "comment");
  const likeLabel = t("likes", { count: likeCount });
  const commentToggleLabel = t("viewAllComments", { count: comments.length });
  const closePreviewLabel = tc("close");
  const commentSummary = comments.length > 0
    ? t("commentsSummary", { count: comments.length })
    : t("addComment");
  const [commentText, setCommentText] = useState("");
  const [showComments, setShowComments] = useState(false);
  const [liking, setLiking] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState<MomentActionErrorState | null>(null);
  const [showHeart, setShowHeart] = useState(false);
  const [lightboxImg, setLightboxImg] = useState<string | null>(null);

  const images = moment.media;

  const lastTapRef = useRef(0);
  const heartTimerRef = useRef<ReturnType<typeof setTimeout>>(undefined);
  const refreshTimerRef = useRef<ReturnType<typeof setTimeout>>(undefined);
  const momentIdRef = useRef(moment.id);
  const likeRequestSeqRef = useRef(0);
  const commentRequestSeqRef = useRef(0);
  const refreshRequestSeqRef = useRef(0);
  const likingRef = useRef(false);
  const submittingRef = useRef(false);

  useEffect(() => {
    momentIdRef.current = moment.id;
    likeRequestSeqRef.current += 1;
    commentRequestSeqRef.current += 1;
    refreshRequestSeqRef.current += 1;
    likingRef.current = false;
    submittingRef.current = false;
    clearTimeout(heartTimerRef.current);
    clearTimeout(refreshTimerRef.current);
    setCommentText("");
    setShowComments(false);
    setLiking(false);
    setSubmitting(false);
    setActionError(null);
    setShowHeart(false);
    setLightboxImg(null);
    return () => {
      likeRequestSeqRef.current += 1;
      commentRequestSeqRef.current += 1;
      refreshRequestSeqRef.current += 1;
      likingRef.current = false;
      submittingRef.current = false;
      clearTimeout(heartTimerRef.current);
      clearTimeout(refreshTimerRef.current);
    };
  }, [moment.id]);

  const isCurrentMomentRequest = useCallback((requestSeq: number, requestMomentId: string, seqRef: { current: number }) => {
    return seqRef.current === requestSeq && momentIdRef.current === requestMomentId;
  }, []);

  const handleLike = useCallback(async () => {
    if (likingRef.current) return;

    const requestMomentId = moment.id;
    const requestSeq = likeRequestSeqRef.current + 1;
    likeRequestSeqRef.current = requestSeq;
    likingRef.current = true;
    setActionError(null);
    setLiking(true);
    try {
      await onLike(requestMomentId);
    } catch (error) {
      if (!isCurrentMomentRequest(requestSeq, requestMomentId, likeRequestSeqRef)) return;
      setActionError({
        title: t("likeFailed"),
        message: resolveInteractionErrorMessage(error, t("interactionFailed")),
      });
    } finally {
      if (isCurrentMomentRequest(requestSeq, requestMomentId, likeRequestSeqRef)) {
        likingRef.current = false;
        setLiking(false);
      }
    }
  }, [isCurrentMomentRequest, moment.id, onLike, t]);

  const handleDoubleTap = useCallback(() => {
    if (!liked) {
      handleLike();
    }
    setShowHeart(true);
    heartTimerRef.current = setTimeout(() => setShowHeart(false), 800);
  }, [liked, handleLike]);

  const handleTouchEnd = useCallback(
    (e: React.TouchEvent) => {
      const now = Date.now();
      if (now - lastTapRef.current < 300) {
        e.preventDefault();
        handleDoubleTap();
      }
      lastTapRef.current = now;
    },
    [handleDoubleTap],
  );

  const handleComment = useCallback(async () => {
    if (!commentText.trim() || submittingRef.current) return;

    const requestMomentId = moment.id;
    const requestSeq = commentRequestSeqRef.current + 1;
    const nextCommentText = commentText.trim();
    commentRequestSeqRef.current = requestSeq;
    submittingRef.current = true;
    setActionError(null);
    setSubmitting(true);
    try {
      await onComment(requestMomentId, nextCommentText);
      if (!isCurrentMomentRequest(requestSeq, requestMomentId, commentRequestSeqRef)) return;
      setCommentText("");

      if (onInteractionsRefresh) {
        clearTimeout(refreshTimerRef.current);
        const refreshSeq = refreshRequestSeqRef.current + 1;
        refreshRequestSeqRef.current = refreshSeq;
        refreshTimerRef.current = setTimeout(async () => {
          try {
            await onInteractionsRefresh(requestMomentId);
          } catch (error) {
            if (!isCurrentMomentRequest(refreshSeq, requestMomentId, refreshRequestSeqRef)) return;
            setActionError({
              title: t("commentsRefreshFailed"),
              message: resolveInteractionErrorMessage(error, t("interactionFailed")),
            });
          }
        }, 5000);
      }
    } catch (error) {
      if (!isCurrentMomentRequest(requestSeq, requestMomentId, commentRequestSeqRef)) return;
      setActionError({
        title: t("commentFailed"),
        message: resolveInteractionErrorMessage(error, t("interactionFailed")),
      });
    } finally {
      if (isCurrentMomentRequest(requestSeq, requestMomentId, commentRequestSeqRef)) {
        submittingRef.current = false;
        setSubmitting(false);
      }
    }
  }, [commentText, isCurrentMomentRequest, moment.id, onComment, onInteractionsRefresh, t]);

  const timeStr = useRelativeTime(moment.published_at);

  return (
    <CardReveal>
      <article
        className={cn(
          "overflow-hidden rounded-[1.6rem] bg-background/92 text-foreground backdrop-blur-sm",
          className,
        )}
      >
        <div className="border-b border-border/50 px-4 pb-3 pt-3.5 sm:px-5">
          <div className="flex items-center gap-3">
            <Avatar className="h-9 w-9 border border-border/55 bg-background/90 ring-1 ring-border/40 ring-offset-2 ring-offset-background">
              <AvatarImage src={moment.character_avatar_url ?? undefined} />
              <AvatarFallback className="border border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)] text-[color:var(--theme-shell-accent)] text-xs font-semibold">
                {displayName[0]?.toUpperCase()}
              </AvatarFallback>
            </Avatar>
            <div className="min-w-0">
              <p className="truncate text-[15px] font-semibold text-foreground/92">{displayName}</p>
              <div className="flex items-center gap-1.5 text-[11px] text-muted-foreground/80">
                <span className="font-light">{timeStr}</span>
                {comments.length > 0 ? (
                  <>
                    <span aria-hidden="true" className="text-paper-border/90">·</span>
                    <span>{commentSummary}</span>
                  </>
                ) : null}
              </div>
            </div>
          </div>
        </div>

        {images.length > 0 && (
          <div className="px-4 pt-3 sm:px-5">
            <div
              onDoubleClick={handleDoubleTap}
              onTouchEnd={handleTouchEnd}
              className={cn(
                "relative w-full cursor-pointer select-none overflow-hidden rounded-[1.4rem] bg-muted/36",
                images.length === 1
                  ? ""
                  : images.length <= 4
                    ? "grid grid-cols-2 gap-0.5"
                    : "grid grid-cols-3 gap-0.5",
              )}
            >
              {images.map((img) => (
                <button
                  key={img.id}
                  type="button"
                  onClick={() => setLightboxImg(getMediaUrl(img.media_asset_id))}
                  className="block overflow-hidden bg-muted/20"
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={getMediaUrl(img.media_asset_id)}
                    alt={moment.content.slice(0, 100)}
                    className="h-auto w-full object-cover transition-transform duration-300 hover:scale-[1.01]"
                    loading="lazy"
                  />
                </button>
              ))}

              {showHeart && (
                <motion.div
                  initial={{ scale: 0, opacity: 1 }}
                  animate={{ scale: 1.2, opacity: 0 }}
                  transition={{ duration: 0.8 }}
                  className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center"
                >
                  <Heart className="size-24 fill-white text-white drop-shadow-lg" />
                </motion.div>
              )}
            </div>
          </div>
        )}

        <div className="px-4 pb-4 pt-3 sm:px-5">
          <div className="ml-1 border-l border-border/45 pl-4">
            <p className="text-[15px] leading-7 text-foreground/92">{moment.content}</p>
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleLike}
              disabled={liking}
              aria-busy={liking}
              aria-label={likeLabel}
              title={likeLabel}
              aria-pressed={liked}
              className={cn(
                "inline-flex h-9 items-center gap-2 rounded-full border px-3.5 text-[13px] transition-colors cursor-pointer disabled:cursor-not-allowed disabled:opacity-60",
                liked
                  ? "border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)] text-[color:var(--theme-shell-accent)]"
                  : "border-border/55 bg-background/84 text-muted-foreground hover:bg-muted/55 hover:text-foreground",
              )}
            >
              <LikeBounce active={liked}>
                <Heart
                  className={cn(
                    "size-[16px] transition-colors",
                    liked ? "fill-current text-current" : "text-muted-foreground",
                  )}
                />
              </LikeBounce>
              <span className="font-medium">{likeLabel}</span>
            </button>
            <button
              type="button"
              onClick={() => setShowComments(!showComments)}
              aria-label={commentToggleLabel}
              title={commentToggleLabel}
              aria-expanded={showComments}
              className="inline-flex h-9 items-center gap-2 rounded-full border border-border/55 bg-background/84 px-3.5 text-[13px] text-muted-foreground transition-colors cursor-pointer hover:bg-muted/55 hover:text-foreground"
            >
              <MessageCircle className="size-[16px]" />
              <span className="font-medium">{commentSummary}</span>
            </button>
          </div>

          {actionError ? (
            <div
              role="alert"
              aria-labelledby={actionErrorTitleId}
              aria-describedby={actionErrorDetailId}
              className="mt-3 rounded-2xl border border-destructive/20 bg-destructive/10 px-3 py-2 text-sm leading-6 text-destructive"
            >
              <span id={actionErrorTitleId} className="sr-only">{actionError.title}</span>
              <p id={actionErrorDetailId}>{actionError.message}</p>
            </div>
          ) : null}

          <AnimatePresence>
            {showComments && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: "auto", opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                transition={{ duration: 0.25, ease: [0.4, 0, 0.2, 1] }}
                className="overflow-hidden"
              >
                <div className="mt-3 ml-1 space-y-3 rounded-[1.15rem] border border-border/45 bg-muted/24 px-4 py-3">
                  {comments.map((c) => (
                    <div key={c.id} className="text-[13px] leading-6 text-foreground/88">
                      <span className="mr-1.5 text-[11px] text-muted-foreground">
                        {c.actor_type === "ai" ? displayName : t("actorYou")}
                      </span>
                      <span>{c.content}</span>
                    </div>
                  ))}

                  <div className="flex items-center gap-2 pt-1">
                    <Input
                      aria-label={t("addComment")}
                      value={commentText}
                      onChange={(e) => {
                        setCommentText(e.target.value);
                        if (actionError) setActionError(null);
                      }}
                      placeholder={t("addComment")}
                      maxLength={2000}
                      className="ui-paper-input h-9 rounded-full border border-transparent bg-background/82 px-3 text-sm shadow-none focus-visible:border-border/55 focus-visible:ring-0"
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && !e.shiftKey) {
                          e.preventDefault();
                          handleComment();
                        }
                      }}
                    />
                    {commentText.trim() && (
                      <Button
                        size="sm"
                        variant="ghost"
                        className="h-8 shrink-0 rounded-full px-3 text-[13px] font-medium text-primary hover:bg-muted/55"
                        onClick={handleComment}
                        disabled={submitting}
                        aria-busy={submitting}
                      >
                        {t("post")}
                      </Button>
                    )}
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        <AnimatePresence>
          {lightboxImg && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
              role="dialog"
              aria-modal="true"
              aria-label={t("imagePreview")}
              tabIndex={-1}
              className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm focus:outline-none"
              onClick={() => setLightboxImg(null)}
              onKeyDown={(e) => {
                if (e.key === "Escape") setLightboxImg(null);
              }}
              ref={(el) => el?.focus()}
            >
              <button
                type="button"
                aria-label={closePreviewLabel}
                title={closePreviewLabel}
                onClick={() => setLightboxImg(null)}
                className="absolute right-4 top-4 inline-flex h-10 w-10 items-center justify-center rounded-full border border-white/20 bg-black/45 text-white shadow-lg outline-none transition-colors hover:bg-black/62 focus-visible:ring-2 focus-visible:ring-white/75 focus-visible:ring-offset-2 focus-visible:ring-offset-black"
              >
                <X className="size-5" />
              </button>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={lightboxImg}
                alt=""
                className="max-h-[90vh] max-w-[90vw] object-contain"
                onClick={(e) => e.stopPropagation()}
              />
            </motion.div>
          )}
        </AnimatePresence>
      </article>
    </CardReveal>
  );
}
