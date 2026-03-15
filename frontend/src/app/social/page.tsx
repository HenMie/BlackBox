"use client";

import { useState, useCallback, useMemo } from "react";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { BookOpen, Calendar } from "lucide-react";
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
        <header className="shrink-0 sticky top-0 z-20 border-b border-border/40 bg-surface-header glass-sm">
          <div className="flex items-center justify-between px-4 pt-3 pb-1">
            <h1 className="text-lg font-semibold text-foreground">
              {t("title")}
            </h1>
            <TooltipProvider>
              <div className="flex items-center gap-0.5">
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-9 w-9"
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
                      className="h-9 w-9"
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

          <StoriesBar
            characters={characters}
            selectedCharacterId={selectedCharacterId}
            onSelect={handleCharacterSelect}
          />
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
