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
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn } from "@/lib/utils";
import { User, Check, Plus } from "lucide-react";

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
          className="inline-flex h-7 w-7 items-center justify-center rounded-full border border-transparent bg-transparent transition-colors hover:bg-paper-muted/10 cursor-pointer text-muted-foreground/72"
          aria-label={currentProfileName || t("noProfileBound")}
          title={t("changeProfile")}
        >
          <Avatar className="h-5 w-5">
            <AvatarImage src={currentProfile?.avatar_url ?? undefined} />
            <AvatarFallback className="bg-muted text-[8px]">
              {currentProfile
                ? currentProfile.username[0]?.toUpperCase()
                : <User className="size-2.5" />}
            </AvatarFallback>
          </Avatar>
          <span className="sr-only">{currentProfileName || t("noProfileBound")}</span>
        </button>
      </PopoverTrigger>
      <PopoverContent
        className="ui-paper-dialog w-56 rounded-[1rem] border-paper-border/28 p-1.5 shadow-[0_2px_10px_-3px_rgba(0,0,0,0.05)]"
        align="end"
        sideOffset={8}
      >
        <ScrollArea className="max-h-48">
          {profiles.map((p) => {
            const isSelected = p.id === currentProfileId;
            return (
              <button
                key={p.id}
                type="button"
                disabled={saving}
                onClick={() => handleSelect(p.id)}
                className={cn(
                  "flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-left transition-colors cursor-pointer",
                  "hover:bg-paper-muted/28",
                  isSelected && "bg-paper-muted/56",
                )}
              >
                <Avatar className="h-7 w-7 shrink-0">
                  <AvatarImage src={p.avatar_url ?? undefined} />
                  <AvatarFallback className="bg-paper-muted/76 text-primary text-[10px] font-medium">
                    {p.username[0]?.toUpperCase()}
                  </AvatarFallback>
                </Avatar>
                <div className="flex-1 min-w-0">
                  <span className="text-sm truncate block">{p.username}</span>
                </div>
                {isSelected && (
                  <Check className="size-3.5 shrink-0 text-primary" />
                )}
              </button>
            );
          })}
        </ScrollArea>

        <div className="mt-1 border-t border-paper-border/24 pt-1">
          <Link
            href="/settings?panel=profile"
            onClick={() => setOpen(false)}
            className="flex items-center gap-2 rounded-xl px-2.5 py-2 text-sm text-primary transition-colors hover:bg-paper-muted/45"
          >
            <Plus className="size-3.5" />
            {t("createProfile")}
          </Link>
        </div>
      </PopoverContent>
    </Popover>
  );
}
