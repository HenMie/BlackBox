"use client";

import { useState, useCallback, useEffect, useId, useMemo, useRef } from "react";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { AppLayout } from "@/components/app-layout";
import { StoriesBar } from "@/components/social/stories-bar";
import { DiscoverySubnav } from "@/components/social/discovery-subnav";
import { AnniversaryCalendar } from "@/components/anniversary-calendar";
import { useCharacters } from "@/hooks/use-characters";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";

export default function CalendarPage() {
  const authed = useAuthGuard();
  const t = useTranslations("social");
  const tc = useTranslations("common");
  const router = useRouter();
  const { characters, refresh: refreshCharacters } = useCharacters();

  const [preferredCharacterId, setPreferredCharacterId] = useState<string | null>(null);
  const selectedCharacterId = useMemo(() => {
    if (characters.length === 0) return null;
    const hasPreferredCharacter = characters.some((character) => {
      return character.id === preferredCharacterId;
    });
    return hasPreferredCharacter ? preferredCharacterId : characters[0].id;
  }, [characters, preferredCharacterId]);

  const activeCharacter = useMemo(
    () => characters.find((c) => c.id === selectedCharacterId) ?? null,
    [characters, selectedCharacterId],
  );
  const festivalsEnabled = activeCharacter?.festivals_enabled ?? true;
  const [saveError, setSaveError] = useState<{ characterId: string; text: string } | null>(null);
  const selectedCharacterIdRef = useRef(selectedCharacterId);
  const festivalSaveSeqRef = useRef(0);
  const visibleSaveError = saveError?.characterId === selectedCharacterId ? saveError.text : null;
  const saveErrorTitleId = useId();
  const saveErrorDetailId = useId();

  useEffect(() => {
    selectedCharacterIdRef.current = selectedCharacterId;
    festivalSaveSeqRef.current += 1;
  }, [selectedCharacterId]);

  const isCurrentFestivalSave = useCallback((requestSeq: number, requestCharacterId: string) => (
    festivalSaveSeqRef.current === requestSeq &&
    selectedCharacterIdRef.current === requestCharacterId
  ), []);

  const handleCharacterSelect = useCallback((id: string | null) => {
    setSaveError(null);
    setPreferredCharacterId(id);
  }, []);

  const handleFestivalsEnabledChange = useCallback(
    async (enabled: boolean) => {
      if (!selectedCharacterId) return;
      const requestCharacterId = selectedCharacterId;
      const requestSeq = festivalSaveSeqRef.current + 1;
      festivalSaveSeqRef.current = requestSeq;
      setSaveError(null);
      try {
        await api("/v1/characters/" + requestCharacterId, {
          method: "PATCH",
          body: JSON.stringify({ festivals_enabled: enabled }),
        });
        if (!isCurrentFestivalSave(requestSeq, requestCharacterId)) return;
        setSaveError(null);
        await refreshCharacters();
      } catch (error) {
        if (!isCurrentFestivalSave(requestSeq, requestCharacterId)) return;
        setSaveError({
          characterId: requestCharacterId,
          text: error instanceof Error ? error.message : tc("saveFailed"),
        });
      }
    },
    [isCurrentFestivalSave, selectedCharacterId, refreshCharacters, tc],
  );

  if (!authed) return null;

  return (
    <AppLayout
      leftPanel={<DiscoverySubnav activeMode={null} />}
      leftPanelVariant="discovery"
      mobileShowChat
      mobileHideTitleBar
    >
      <div className="social-discovery-page flex h-full flex-col" data-module="social-calendar">
        <header className="discovery-header sticky top-0 z-20 shrink-0 border-b shadow-none">
          <div className="mx-auto flex w-full max-w-5xl flex-col gap-4 px-4 py-4 md:px-6">
            <div className="flex items-start gap-3">
              <div className="flex min-w-0 items-start gap-3">
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-10 w-10 rounded-full"
                  onClick={() => router.push("/social")}
                  aria-label={t("backToFeed")}
                  title={t("backToFeed")}
                >
                  <ArrowLeft className="size-4" />
                </Button>
                <div className="min-w-0 space-y-2">
                  <div>
                    <h1 className="text-xl font-semibold tracking-[0.01em] text-foreground md:text-2xl">
                      {t("calendar")}
                    </h1>
                    <p className="text-sm leading-6 text-muted-foreground">
                      {activeCharacter?.name ?? t("calendar")}
                    </p>
                  </div>
                </div>
              </div>
            </div>
            <StoriesBar
              characters={characters}
              selectedCharacterId={selectedCharacterId}
              onSelect={handleCharacterSelect}
              showAllOption={false}
            />
          </div>
        </header>

        <div className="flex-1 overflow-y-auto bg-background">
          <div className="mx-auto max-w-5xl px-4 py-5 md:px-6 md:py-6">
            {visibleSaveError ? (
              <div
                className="paper-note mb-4 rounded-[1.5rem] px-4 py-3 text-sm leading-6 text-destructive"
                role="alert"
                aria-labelledby={saveErrorTitleId}
                aria-describedby={saveErrorDetailId}
              >
                <p id={saveErrorTitleId} className="sr-only">{t("festivalPreferenceSaveFailed")}</p>
                <p id={saveErrorDetailId}>{visibleSaveError}</p>
              </div>
            ) : null}
            <AnniversaryCalendar
              characterId={selectedCharacterId}
              festivalsEnabled={festivalsEnabled}
              onFestivalsEnabledChange={(enabled) => void handleFestivalsEnabledChange(enabled)}
            />
          </div>
        </div>
      </div>
    </AppLayout>
  );
}
