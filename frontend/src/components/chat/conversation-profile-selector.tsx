"use client";

import { useEffect, useId, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { ApiError } from "@/lib/api";
import { useChatStore } from "@/stores/chat-store";
import { useUserProfiles } from "@/hooks/use-user-profiles";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { cn } from "@/lib/utils";
import { User, Check, Plus, ChevronDown, Pencil } from "lucide-react";

interface ConversationProfileSelectorProps {
  conversationId: string;
  currentProfileId: string | null;
  currentProfileName: string | null;
  onEditProfile?: (profileId: string) => void;
}

function resolveProfileSelectorErrorMessage(error: unknown, fallback: string) {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message;
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

export function ConversationProfileSelector({
  conversationId,
  currentProfileId,
  currentProfileName,
  onEditProfile,
}: ConversationProfileSelectorProps) {
  const t = useTranslations("conversations.switcher");
  const { profiles } = useUserProfiles();
  const updateConversation = useChatStore((s) => s.updateConversation);

  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const errorMessageId = useId();
  const conversationIdRef = useRef(conversationId);
  const saveRequestSeqRef = useRef(0);

  useEffect(() => {
    conversationIdRef.current = conversationId;
    saveRequestSeqRef.current += 1;
    setSaving(false);
    setErrorMessage("");
  }, [conversationId, currentProfileId]);

  const currentProfile = currentProfileId
    ? profiles.find((p) => p.id === currentProfileId)
    : undefined;
  const hasProfile = Boolean(currentProfileId || currentProfileName);
  const profileLabel = currentProfile?.username ?? currentProfileName ?? t("noProfileBound");
  const changeProfileLabel = `${t("changeProfile")}: ${profileLabel}`;
  const triggerLabel = saving ? t("changingProfile") : changeProfileLabel;

  const handleSelect = async (profileId: string) => {
    if (profileId === currentProfileId || saving) return;
    const requestConversationId = conversationId;
    const requestSeq = saveRequestSeqRef.current + 1;
    saveRequestSeqRef.current = requestSeq;
    setErrorMessage("");
    setSaving(true);
    try {
      await updateConversation(requestConversationId, { user_profile_id: profileId });
      if (
        saveRequestSeqRef.current !== requestSeq ||
        conversationIdRef.current !== requestConversationId
      ) return;
      setOpen(false);
    } catch (error) {
      if (
        saveRequestSeqRef.current !== requestSeq ||
        conversationIdRef.current !== requestConversationId
      ) return;
      setErrorMessage(resolveProfileSelectorErrorMessage(error, t("profileChangeFailed")));
    } finally {
      if (
        saveRequestSeqRef.current === requestSeq &&
        conversationIdRef.current === requestConversationId
      ) {
        setSaving(false);
      }
    }
  };

  const handleEditProfile = () => {
    if (!currentProfileId || saving) return;
    setOpen(false);
    onEditProfile?.(currentProfileId);
  };

  return (
    <Popover
      open={open}
      onOpenChange={(nextOpen) => {
        if (!nextOpen && saving) return;
        setOpen(nextOpen);
        if (!nextOpen) {
          setErrorMessage("");
        }
      }}
    >
      <PopoverTrigger asChild>
        <button
          type="button"
          disabled={saving}
          aria-busy={saving}
          aria-label={triggerLabel}
          className="group inline-flex h-8 max-w-[7.5rem] items-center gap-1.5 rounded-full border border-transparent bg-background/28 pl-1 pr-1.5 text-left text-foreground/82 backdrop-blur-xl transition-[border-color,background-color,color] duration-200 hover:border-white/8 hover:bg-background/40 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/25 disabled:cursor-wait disabled:opacity-80 sm:max-w-[8.5rem] md:max-w-[10rem]"
          title={triggerLabel}
        >
          <Avatar className="h-6 w-6 shrink-0 border border-white/8 bg-background/32">
            <AvatarImage src={currentProfile?.avatar_url ?? undefined} alt="" />
            <AvatarFallback className="bg-background/58 text-[11px] font-semibold text-primary">
              {hasProfile
                ? profileLabel[0]?.toUpperCase()
                : <User aria-hidden="true" className="size-3.5 text-muted-foreground/78" />}
            </AvatarFallback>
          </Avatar>
          <span className="min-w-0 flex-1 truncate text-[13px] font-medium tracking-[0.01em] text-foreground/84">
            {profileLabel}
          </span>
          <ChevronDown
            aria-hidden="true"
            className="size-3.5 shrink-0 text-muted-foreground/56 transition-transform duration-200 group-data-[state=open]:rotate-180 group-hover:text-foreground/74"
          />
        </button>
      </PopoverTrigger>
      <PopoverContent
        aria-label={t("selectProfile")}
        className="ui-paper-dialog w-[min(17rem,calc(100vw-1rem))] overflow-hidden rounded-[1.1rem] border-white/10 bg-background/88 p-1.5 backdrop-blur-2xl"
        align="end"
        sideOffset={8}
      >
        {saving ? (
          <p
            role="status"
            aria-busy="true"
            aria-label={t("changingProfile")}
            className="px-2.5 py-2 text-xs text-muted-foreground"
          >
            {t("changingProfile")}
          </p>
        ) : null}
        {errorMessage ? (
          <div
            role="alert"
            aria-label={t("profileChangeFailed")}
            aria-describedby={errorMessageId}
            className="mb-1 rounded-[0.8rem] border border-destructive/30 bg-destructive/10 px-2.5 py-2 text-xs text-destructive"
          >
            <p id={errorMessageId}>{errorMessage}</p>
          </div>
        ) : null}
        <div className="max-h-56 overflow-y-auto overflow-x-hidden">
          {profiles.map((p) => {
            const isSelected = p.id === currentProfileId;
            return (
              <button
                key={p.id}
                type="button"
                title={p.username}
                disabled={saving}
                aria-busy={saving}
                aria-pressed={isSelected}
                onClick={() => handleSelect(p.id)}
                className={cn(
                  "box-border flex w-full items-center gap-2.5 rounded-[0.95rem] border border-transparent px-2.5 py-2.5 text-left transition-[border-color,background-color,color] cursor-pointer",
                  "hover:border-white/8 hover:bg-background/42",
                  isSelected && "border-white/10 bg-[color:color-mix(in_oklab,var(--theme-shell-accent-soft)_70%,white_30%)]",
                )}
              >
                <Avatar className="h-8 w-8 shrink-0 border border-white/10">
                  <AvatarImage src={p.avatar_url ?? undefined} alt="" />
                  <AvatarFallback className="bg-background/58 text-[10px] font-medium text-primary">
                    {p.username[0]?.toUpperCase()}
                  </AvatarFallback>
                </Avatar>
                <div className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium text-foreground/88">{p.username}</span>
                </div>
                {isSelected && (
                  <Check aria-hidden="true" className="size-3.5 shrink-0 text-[color:var(--ink-blue)]/80" />
                )}
              </button>
            );
          })}
        </div>

        <div className="mt-1 border-t border-white/8 pt-1">
          {currentProfileId ? (
            <button
              type="button"
              onClick={handleEditProfile}
              disabled={saving}
              aria-busy={saving}
              aria-label={t("editCurrentProfile")}
              title={t("editCurrentProfile")}
              className="flex w-full items-center gap-2 rounded-[0.95rem] px-2.5 py-2 text-sm font-medium text-foreground/86 transition-colors hover:bg-background/42 disabled:cursor-wait disabled:opacity-55"
            >
              <Pencil aria-hidden="true" className="size-3.5" />
              {t("editCurrentProfile")}
            </button>
          ) : null}
          <Link
            href="/settings?panel=profile"
            onClick={(event) => {
              if (saving) {
                event.preventDefault();
                return;
              }
              setOpen(false);
            }}
            aria-disabled={saving ? true : undefined}
            aria-label={t("createProfile")}
            title={t("createProfile")}
            tabIndex={saving ? -1 : undefined}
            className={cn(
              "flex items-center gap-2 rounded-[0.95rem] px-2.5 py-2 text-sm font-medium text-primary transition-colors hover:bg-background/42",
              saving && "cursor-wait opacity-55",
            )}
          >
            <Plus aria-hidden="true" className="size-3.5" />
            {t("createProfile")}
          </Link>
        </div>
      </PopoverContent>
    </Popover>
  );
}
