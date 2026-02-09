"use client";

import { useState, useCallback } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Heart, MessageCircle, MoreHorizontal } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { LikeBounce, CardReveal } from "@/components/motion";
import { getMediaUrl } from "@/hooks/use-media";
import type { Moment, MomentInteraction } from "@/hooks/use-moments";

interface MomentCardProps {
  moment: Moment;
  onLike: (momentId: string) => Promise<boolean>;
  onComment: (momentId: string, content: string) => Promise<MomentInteraction>;
  onInteractionsRefresh?: (momentId: string) => Promise<MomentInteraction[]>;
}

export function MomentCard({
  moment,
  onLike,
  onComment,
  onInteractionsRefresh,
}: MomentCardProps) {
  const t = useTranslations("moments");
  const locale = useLocale();
  const [liked, setLiked] = useState(moment.user_liked);
  const [likeCount, setLikeCount] = useState(moment.like_count);
  const [comments, setComments] = useState<MomentInteraction[]>(
    moment.interactions.filter((i) => i.interaction_type === "comment"),
  );
  const [commentText, setCommentText] = useState("");
  const [showComments, setShowComments] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const images = moment.media;

  const handleLike = useCallback(async () => {
    const result = await onLike(moment.id);
    setLiked(result);
    setLikeCount((prev) => (result ? prev + 1 : prev - 1));
  }, [moment.id, onLike]);

  const handleComment = useCallback(async () => {
    if (!commentText.trim() || submitting) return;
    setSubmitting(true);
    try {
      const newComment = await onComment(moment.id, commentText.trim());
      setComments((prev) => [...prev, newComment]);
      setCommentText("");

      // Refresh interactions after a delay to pick up AI reply
      if (onInteractionsRefresh) {
        setTimeout(async () => {
          try {
            const updated = await onInteractionsRefresh(moment.id);
            setComments(updated.filter((i) => i.interaction_type === "comment"));
          } catch { /* ignore */ }
        }, 5000);
      }
    } finally {
      setSubmitting(false);
    }
  }, [moment.id, commentText, submitting, onComment, onInteractionsRefresh]);

  const publishedDate = new Date(moment.published_at);
  const now = new Date();
  const diff = now.getTime() - publishedDate.getTime();
  const minutes = Math.floor(diff / 60000);
  const hours = Math.floor(diff / 3600000);
  const days = Math.floor(diff / 86400000);
  let timeStr = "";
  if (minutes < 1) timeStr = t("timeJustNow");
  else if (minutes < 60) timeStr = t("timeMinutes", { count: minutes });
  else if (hours < 24) timeStr = t("timeHours", { count: hours });
  else if (days < 7) timeStr = t("timeDays", { count: days });
  else {
    timeStr = publishedDate.toLocaleDateString(locale, { month: "short", day: "numeric" });
  }

  return (
    <CardReveal>
    <article className="border-b border-border/50 pb-1">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3">
        <div className="flex items-center gap-3">
          <Avatar className="h-9 w-9">
            <AvatarFallback className="bg-gradient-to-br from-primary/20 to-primary/5 text-primary text-xs font-semibold">
              AI
            </AvatarFallback>
          </Avatar>
          <div className="flex flex-col">
            <span className="text-sm font-semibold">AI</span>
            <span className="text-[11px] text-muted-foreground">{timeStr}</span>
          </div>
        </div>
        <Button variant="ghost" size="icon" className="h-8 w-8 text-muted-foreground">
          <MoreHorizontal className="size-4" />
        </Button>
      </div>

      {/* Images */}
      {images.length > 0 && (
        <div
          className={cn(
            "w-full",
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
                alt=""
                className="h-auto w-full object-cover"
                loading="lazy"
              />
            </a>
          ))}
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-4 px-4 py-2.5">
        <button
          onClick={handleLike}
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
          <span className="font-semibold mr-1.5">AI</span>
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
      {showComments && (
        <div className="px-4 pb-3 space-y-2">
          {comments.map((c) => (
            <div key={c.id} className="text-sm">
              <span className="font-semibold mr-1.5">
                {c.actor_type === "ai" ? "AI" : t("actorYou")}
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
              className="h-8 text-sm border-none bg-transparent px-0 focus-visible:ring-0 placeholder:text-muted-foreground/60"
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
      )}
    </article>
    </CardReveal>
  );
}
