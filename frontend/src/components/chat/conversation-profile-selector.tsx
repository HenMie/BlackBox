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
          className="flex items-center gap-1.5 rounded-full px-2 py-1 text-xs transition-colors hover:bg-accent/50 cursor-pointer text-muted-foreground"
          title={t("changeProfile")}
        >
          <Avatar className="h-4 w-4">
            <AvatarImage src={currentProfile?.avatar_url ?? undefined} />
            <AvatarFallback className="bg-muted text-[8px]">
              {currentProfile
                ? currentProfile.name[0]?.toUpperCase()
                : <User className="size-2.5" />}
            </AvatarFallback>
          </Avatar>
          <span className="max-w-[72px] truncate">
            {currentProfileName || t("noProfileBound")}
          </span>
        </button>
      </PopoverTrigger>
      <PopoverContent
        className="w-52 p-1"
        align="end"
        sideOffset={8}
      >
        <p className="px-2 pt-1.5 pb-1 text-[11px] font-medium text-muted-foreground uppercase tracking-wider">
          {t("changeProfile")}
        </p>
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
                  "flex w-full items-center gap-2.5 rounded-md px-2 py-1.5 text-left transition-colors cursor-pointer",
                  "hover:bg-accent/50",
                  isSelected && "bg-accent",
                )}
              >
                <Avatar className="h-7 w-7 shrink-0">
                  <AvatarImage src={p.avatar_url ?? undefined} />
                  <AvatarFallback className="bg-primary/10 text-primary text-[10px] font-medium">
                    {p.name[0]?.toUpperCase()}
                  </AvatarFallback>
                </Avatar>
                <div className="flex-1 min-w-0">
                  <span className="text-sm truncate block">{p.name}</span>
                  <span className="text-[11px] text-muted-foreground truncate block">
                    {p.username}
                  </span>
                </div>
                {isSelected && (
                  <Check className="size-3.5 shrink-0 text-primary" />
                )}
              </button>
            );
          })}
        </ScrollArea>

        <div className="border-t border-border mt-1 pt-1">
          <Link
            href="/settings?panel=profile"
            onClick={() => setOpen(false)}
            className="flex items-center gap-2 rounded-md px-2 py-1.5 text-sm text-primary transition-colors hover:bg-accent/50"
          >
            <Plus className="size-3.5" />
            {t("createProfile")}
          </Link>
        </div>
      </PopoverContent>
    </Popover>
  );
}
