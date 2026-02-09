"use client";

import { useState, useCallback } from "react";
import { Heart, MessageCircle, Send } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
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
  const timeStr = publishedDate.toLocaleDateString("zh-CN", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

  return (
    <CardReveal>
    <div className="border-b px-4 py-4">
      {/* Header */}
      <div className="mb-2 flex items-center gap-2">
        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-muted text-xs font-medium text-muted-foreground">
          AI
        </div>
        <div className="flex flex-col">
          <span className="text-sm font-medium">AI</span>
          <span className="text-xs text-muted-foreground">{timeStr}</span>
        </div>
      </div>

      {/* Content */}
      <p className="mb-3 whitespace-pre-wrap text-sm leading-relaxed">
        {moment.content}
      </p>

      {/* Images */}
      {images.length > 0 && (
        <div
          className={cn(
            "mb-3",
            images.length === 1
              ? "grid grid-cols-1"
              : images.length <= 4
                ? "grid grid-cols-2 gap-1"
                : "grid grid-cols-3 gap-1",
          )}
        >
          {images.map((img) => (
            <a
              key={img.id}
              href={getMediaUrl(img.media_asset_id)}
              target="_blank"
              rel="noopener noreferrer"
              className="block overflow-hidden rounded-md"
            >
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
      <div className="flex items-center gap-4">
        <button
          onClick={handleLike}
          className="flex items-center gap-1 text-sm text-muted-foreground transition-colors hover:text-primary"
        >
          <LikeBounce active={liked}>
          <Heart
            className={cn(
              "size-4",
              liked && "fill-red-500 text-red-500",
            )}
          />
          </LikeBounce>
          <span>{likeCount > 0 ? likeCount : ""}</span>
        </button>
        <button
          onClick={() => setShowComments(!showComments)}
          className="flex items-center gap-1 text-sm text-muted-foreground transition-colors hover:text-primary"
        >
          <MessageCircle className="size-4" />
          <span>{comments.length > 0 ? comments.length : ""}</span>
        </button>
      </div>

      {/* Comments */}
      {showComments && (
        <div className="mt-3 space-y-2">
          {comments.map((c) => (
            <div key={c.id} className="rounded-md bg-muted/50 px-3 py-2 text-sm">
              <span className="font-medium">
                {c.actor_type === "ai" ? "AI" : "You"}:
              </span>{" "}
              {c.content}
            </div>
          ))}

          {/* Comment input */}
          <div className="flex gap-2">
            <Input
              value={commentText}
              onChange={(e) => setCommentText(e.target.value)}
              placeholder="Write a comment..."
              className="h-8 text-sm"
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  handleComment();
                }
              }}
            />
            <Button
              size="icon"
              variant="ghost"
              className="h-8 w-8 shrink-0"
              onClick={handleComment}
              disabled={!commentText.trim() || submitting}
            >
              <Send className="size-4" />
            </Button>
          </div>
        </div>
      )}
    </div>
    </CardReveal>
  );
}
