"use client";

import { useState, useCallback, useMemo } from "react";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { BookOpen, Calendar, Sparkles } from "lucide-react";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { AppLayout } from "@/components/app-layout";
import { MomentsFeed } from "@/components/moments-feed";
import { StoriesBar } from "@/components/social/stories-bar";
import { FabCompose } from "@/components/social/fab-compose";
import { GenerateMomentButton } from "@/components/social/generate-moment-button";
import { useCharacters } from "@/hooks/use-characters";
import { Button } from "@/components/ui/button";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";

export default function SocialPage() {
  const authed = useAuthGuard();
  const t = useTranslations("social");
  const router = useRouter();
  const { characters } = useCharacters();

  const [selectedCharacterId, setSelectedCharacterId] = useState<string | null>(null);
  const [feedKey, setFeedKey] = useState(0);

  const characterMap = useMemo(() => {
    const map = new Map<string, { name: string; avatar_url: string | null }>();
    characters.forEach((c) =>
      map.set(c.id, { name: c.name, avatar_url: c.avatar_url }),
    );
    return map;
  }, [characters]);

  const selectedCharacter = selectedCharacterId ? characterMap.get(selectedCharacterId) : null;

  const handleCharacterSelect = useCallback(
    (id: string | null) => {
      setSelectedCharacterId(id);
    },
    [],
  );

  const handleGenerated = useCallback(() => {
    setFeedKey((k) => k + 1);
  }, []);

  if (!authed) return null;

  return (
    <AppLayout>
      <div className="flex h-full flex-col" data-module="social">
        <header className="theme-social-header-surface social-page-header shrink-0 sticky top-0 z-20 border-b border-border/50 backdrop-blur-xl">
          <div className="mx-auto flex w-full max-w-2xl flex-col gap-4 px-4 pb-3 pt-4 md:px-6 md:pb-4 md:pt-5">
            <div className="flex items-start justify-between gap-4">
              <div className="space-y-2">
                <div className="inline-flex items-center gap-2 rounded-full border border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)] px-3 py-1 text-[11px] font-medium uppercase tracking-[0.24em] text-[color:var(--theme-shell-accent)] shadow-[0_12px_32px_-26px_var(--theme-shell-accent-glow)]">
                  <Sparkles className="size-3.5" />
                  <span>{selectedCharacter ? t("characterTimeline") : t("moments")}</span>
                </div>
                <div className="space-y-1">
                  <h1 className="text-[28px] font-semibold tracking-[-0.03em] text-foreground md:text-[32px]">
                    {t("title")}
                  </h1>
                  <p className="max-w-lg text-sm leading-6 text-muted-foreground md:text-[15px]">
                    {selectedCharacter
                      ? t("headerDescSelected", { name: selectedCharacter.name })
                      : t("headerDescAll")}
                  </p>
                </div>
              </div>
              <TooltipProvider>
                <div className="flex items-center gap-1.5 rounded-full border border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)]/80 p-1 shadow-[0_16px_40px_-28px_var(--theme-shell-accent-glow)] backdrop-blur-sm">
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-10 w-10 rounded-full text-[color:var(--theme-shell-accent)] hover:bg-[color:var(--theme-shell-hover-surface)] hover:text-[color:var(--theme-shell-accent)]"
                        onClick={() => router.push("/social/diary")}
                        aria-label={t("diaryEntry")}
                      >
                        <BookOpen className="size-4" />
                      </Button>
                    </TooltipTrigger>
                    <TooltipContent>{t("diaryEntry")}</TooltipContent>
                  </Tooltip>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-10 w-10 rounded-full text-[color:var(--theme-shell-accent)] hover:bg-[color:var(--theme-shell-hover-surface)] hover:text-[color:var(--theme-shell-accent)]"
                        onClick={() => router.push("/social/calendar")}
                        aria-label={t("calendarEntry")}
                      >
                        <Calendar className="size-4" />
                      </Button>
                    </TooltipTrigger>
                    <TooltipContent>{t("calendarEntry")}</TooltipContent>
                  </Tooltip>
                </div>
              </TooltipProvider>
            </div>

            <div className="theme-social-stories-surface social-stories-surface rounded-[28px] border border-border/60 px-1 py-2 shadow-[0_18px_48px_-34px_rgba(15,23,42,0.32)] backdrop-blur-sm">
              <StoriesBar
                characters={characters}
                selectedCharacterId={selectedCharacterId}
                onSelect={handleCharacterSelect}
              />
            </div>
          </div>
        </header>

        <MomentsFeed
          key={feedKey}
          characterId={selectedCharacterId}
          characterMap={characterMap}
        />

        <FabCompose />
        <GenerateMomentButton
          characterId={selectedCharacterId}
          onGenerated={handleGenerated}
        />
      </div>
    </AppLayout>
  );
}
