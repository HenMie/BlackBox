"use client";

import { useState, useCallback } from "react";
import { useTranslations } from "next-intl";
import { Heart, MessageCircle } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { LikeBounce, CardReveal } from "@/components/motion";
import { getMediaUrl } from "@/hooks/use-media";
import { useRelativeTime } from "@/hooks/use-relative-time";
import type { Moment, MomentInteraction } from "@/hooks/use-moments";

interface MomentCardProps {
  moment: Moment;
  onLike: (momentId: string) => Promise<boolean>;
  onComment: (momentId: string, content: string) => Promise<MomentInteraction>;
  onInteractionsRefresh?: (momentId: string) => Promise<MomentInteraction[]>;
  characterName?: string;
  className?: string;
}

export function MomentCard({
  moment,
  onLike,
  onComment,
  onInteractionsRefresh,
  characterName,
  className,
}: MomentCardProps) {
  const t = useTranslations("moments");
  const displayName = characterName || t("defaultCharacterName");
  const liked = moment.user_liked;
  const likeCount = moment.like_count;
  const comments = moment.interactions.filter((i) => i.interaction_type === "comment");
  const [commentText, setCommentText] = useState("");
  const [showComments, setShowComments] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [showHeart, setShowHeart] = useState(false);

  const images = moment.media;

  const handleLike = useCallback(async () => {
    await onLike(moment.id);
  }, [moment.id, onLike]);

  const handleDoubleTap = useCallback(() => {
    if (!liked) {
      handleLike();
    }
    setShowHeart(true);
    setTimeout(() => setShowHeart(false), 800);
  }, [liked, handleLike]);

  const handleComment = useCallback(async () => {
    if (!commentText.trim() || submitting) return;
    setSubmitting(true);
    try {
      await onComment(moment.id, commentText.trim());
      setCommentText("");

      // Refresh interactions after a delay to pick up AI reply
      if (onInteractionsRefresh) {
        setTimeout(async () => {
          try {
            await onInteractionsRefresh(moment.id);
          } catch { /* ignore */ }
        }, 5000);
      }
    } finally {
      setSubmitting(false);
    }
  }, [moment.id, commentText, submitting, onComment, onInteractionsRefresh]);

  const timeStr = useRelativeTime(moment.published_at);

  return (
    <CardReveal>
    <article className={cn("overflow-hidden", className)}>
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3">
        <div className="flex items-center gap-3">
          <Avatar className="h-9 w-9">
            <AvatarFallback className="bg-gradient-to-br from-primary/20 to-primary/5 text-primary text-xs font-semibold">
              {displayName[0]?.toUpperCase()}
            </AvatarFallback>
          </Avatar>
          <div className="flex flex-col">
            <span className="[font-size:var(--font-size-body)] font-semibold">{displayName}</span>
            <span className="[font-size:var(--font-size-micro)] text-muted-foreground">{timeStr}</span>
          </div>
        </div>
      </div>

      {/* Images */}
      {images.length > 0 && (
        <div
          onDoubleClick={handleDoubleTap}
          className={cn(
            "w-full relative cursor-pointer select-none",
            images.length === 1
              ? ""
              : images.length <= 4
                ? "grid grid-cols-2 gap-0.5"
                : "grid grid-cols-3 gap-0.5",
          )}
        >
          {images.map((img) => (
            <a
              key={img.id}
              href={getMediaUrl(img.media_asset_id)}
              target="_blank"
              rel="noopener noreferrer"
              className="block overflow-hidden"
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={getMediaUrl(img.media_asset_id)}
                alt={moment.content.slice(0, 100)}
                className="h-auto w-full object-cover"
                loading="lazy"
              />
            </a>
          ))}

          {/* Double tap heart animation */}
          {showHeart && (
            <motion.div
              initial={{ scale: 0, opacity: 1 }}
              animate={{ scale: 1.2, opacity: 0 }}
              transition={{ duration: 0.8 }}
              className="absolute inset-0 flex items-center justify-center pointer-events-none z-10"
            >
              <Heart className="size-24 fill-white text-white drop-shadow-lg" />
            </motion.div>
          )}
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-4 px-4 py-2.5">
        <button
          onClick={handleLike}
          aria-label={liked ? t("likes", { count: likeCount }) : t("likes", { count: 0 })}
          aria-pressed={liked}
          className="flex items-center gap-1.5 text-sm transition-colors cursor-pointer"
        >
          <LikeBounce active={liked}>
          <Heart
            className={cn(
              "size-[22px] transition-colors",
              liked ? "fill-red-500 text-red-500" : "text-foreground hover:text-muted-foreground",
            )}
          />
          </LikeBounce>
        </button>
        <button
          onClick={() => setShowComments(!showComments)}
          aria-label={t("viewAllComments", { count: comments.length })}
          aria-expanded={showComments}
          className="flex items-center gap-1.5 text-sm text-foreground hover:text-muted-foreground transition-colors cursor-pointer"
        >
          <MessageCircle className="size-[22px]" />
        </button>
      </div>

      {/* Like count */}
      {likeCount > 0 && (
        <div className="px-4 pb-1">
          <span className="text-sm font-semibold">{t("likes", { count: likeCount })}</span>
        </div>
      )}

      {/* Content */}
      <div className="px-4 pb-2">
        <p className="text-sm leading-relaxed">
          <span className="font-semibold mr-1.5">{displayName}</span>
          {moment.content}
        </p>
      </div>

      {/* Comment count toggle */}
      {comments.length > 0 && !showComments && (
        <button
          onClick={() => setShowComments(true)}
          className="px-4 pb-2 text-sm text-muted-foreground cursor-pointer hover:text-foreground transition-colors"
        >
          {comments.length === 1
            ? t("viewOneComment")
            : t("viewAllComments", { count: comments.length })}
        </button>
      )}

      {/* Comments */}
      <AnimatePresence>
        {showComments && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.25, ease: [0.4, 0, 0.2, 1] }}
            className="overflow-hidden"
          >
            <div className="px-4 pb-3 space-y-2">
          {comments.map((c) => (
            <div key={c.id} className="text-sm">
              <span className="font-semibold mr-1.5">
                {c.actor_type === "ai" ? displayName : t("actorYou")}
              </span>
              <span className="text-foreground/90">{c.content}</span>
            </div>
          ))}

          {/* Comment input */}
          <div className="flex items-center gap-2 pt-1">
            <Input
              value={commentText}
              onChange={(e) => setCommentText(e.target.value)}
              placeholder={t("addComment")}
              className="h-8 text-sm border-none bg-transparent px-0 focus-visible:ring-0 focus-visible:border-b focus-visible:border-primary/40 rounded-none placeholder:text-muted-foreground/60"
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
                className="h-7 text-primary font-semibold text-sm px-2 shrink-0"
                onClick={handleComment}
                disabled={submitting}
              >
                {t("post")}
              </Button>
            )}
          </div>
        </div>
          </motion.div>
        )}
      </AnimatePresence>
    </article>
    </CardReveal>
  );
}
