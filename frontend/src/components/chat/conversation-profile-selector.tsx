"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useChatStore } from "@/stores/chat-store";
import { useUserProfiles } from "@/hooks/use-user-profiles";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { cn } from "@/lib/utils";
import { User, Check, Plus, ChevronDown } from "lucide-react";

interface ConversationProfileSelectorProps {
  conversationId: string;
  currentProfileId: string | null;
  currentProfileName: string | null;
}

export function ConversationProfileSelector({
  conversationId,
  currentProfileId,
  currentProfileName,
}: ConversationProfileSelectorProps) {
  const t = useTranslations("conversations.switcher");
  const { profiles } = useUserProfiles();
  const updateConversation = useChatStore((s) => s.updateConversation);

  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const currentProfile = currentProfileId
    ? profiles.find((p) => p.id === currentProfileId)
    : undefined;
  const hasProfile = Boolean(currentProfileId || currentProfileName);
  const profileLabel = currentProfile?.username ?? currentProfileName ?? t("noProfileBound");

  const handleSelect = async (profileId: string) => {
    if (profileId === currentProfileId || saving) return;
    setSaving(true);
    try {
      await updateConversation(conversationId, { user_profile_id: profileId });
    } finally {
      setSaving(false);
      setOpen(false);
    }
  };

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button
          type="button"
          disabled={saving}
          className="group inline-flex h-9 max-w-[7.75rem] items-center gap-1.5 rounded-full border border-white/10 bg-background/46 pl-1.5 pr-2 text-left text-foreground shadow-[0_12px_28px_-24px_rgba(15,23,42,0.18)] backdrop-blur-xl transition-[border-color,background-color,box-shadow,color] duration-200 hover:border-white/16 hover:bg-background/60 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/25 disabled:cursor-wait disabled:opacity-80 sm:max-w-[9.5rem] md:max-w-[11rem]"
          title={t("changeProfile")}
        >
          <Avatar className="h-7 w-7 shrink-0 border border-white/10 bg-background/42">
            <AvatarImage src={currentProfile?.avatar_url ?? undefined} />
            <AvatarFallback className="bg-background/58 text-[11px] font-semibold text-primary">
              {hasProfile
                ? profileLabel[0]?.toUpperCase()
                : <User className="size-3.5 text-muted-foreground/78" />}
            </AvatarFallback>
          </Avatar>
          <span className="min-w-0 flex-1 truncate text-sm font-medium tracking-[0.01em] text-foreground/88">
            {profileLabel}
          </span>
          <ChevronDown className="size-3.5 shrink-0 text-muted-foreground/70 transition-transform duration-200 group-data-[state=open]:rotate-180 group-hover:text-foreground/80" />
        </button>
      </PopoverTrigger>
      <PopoverContent
        className="ui-paper-dialog w-[min(17rem,calc(100vw-1rem))] overflow-hidden rounded-[1.1rem] border-white/10 bg-background/88 p-1.5 shadow-[0_20px_40px_-32px_rgba(15,23,42,0.3)] backdrop-blur-2xl"
        align="end"
        sideOffset={8}
      >
        <div className="max-h-56 overflow-y-auto overflow-x-hidden">
          {profiles.map((p) => {
            const isSelected = p.id === currentProfileId;
            return (
              <button
                key={p.id}
                type="button"
                disabled={saving}
                aria-pressed={isSelected}
                onClick={() => handleSelect(p.id)}
                className={cn(
                  "box-border flex w-full items-center gap-2.5 rounded-[0.95rem] border border-transparent px-2.5 py-2.5 text-left transition-[border-color,background-color,color] cursor-pointer",
                  "hover:border-white/8 hover:bg-background/42",
                  isSelected && "border-white/10 bg-[color:color-mix(in_oklab,var(--theme-shell-accent-soft)_70%,white_30%)]",
                )}
              >
                <Avatar className="h-8 w-8 shrink-0 border border-white/10">
                  <AvatarImage src={p.avatar_url ?? undefined} />
                  <AvatarFallback className="bg-background/58 text-[10px] font-medium text-primary">
                    {p.username[0]?.toUpperCase()}
                  </AvatarFallback>
                </Avatar>
                <div className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium text-foreground/88">{p.username}</span>
                </div>
                {isSelected && (
                  <Check className="size-3.5 shrink-0 text-[color:var(--ink-blue)]/80" />
                )}
              </button>
            );
          })}
        </div>

        <div className="mt-1 border-t border-white/8 pt-1">
          <Link
            href="/settings?panel=profile"
            onClick={() => setOpen(false)}
            className="flex items-center gap-2 rounded-[0.95rem] px-2.5 py-2 text-sm font-medium text-primary transition-colors hover:bg-background/42"
          >
            <Plus className="size-3.5" />
            {t("createProfile")}
          </Link>
        </div>
      </PopoverContent>
    </Popover>
  );
}
