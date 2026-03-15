"use client";

import { useState, useCallback, useMemo } from "react";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { AppLayout } from "@/components/app-layout";
import { StoriesBar } from "@/components/social/stories-bar";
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
  const [saveError, setSaveError] = useState<string | null>(null);

  const handleFestivalsEnabledChange = useCallback(
    async (enabled: boolean) => {
      if (!selectedCharacterId) return;
      try {
        await api("/v1/characters/" + selectedCharacterId, {
          method: "PATCH",
          body: JSON.stringify({ festivals_enabled: enabled }),
        });
        setSaveError(null);
        await refreshCharacters();
      } catch (error) {
        setSaveError(error instanceof Error ? error.message : tc("saveFailed"));
      }
    },
    [selectedCharacterId, refreshCharacters, tc],
  );

  if (!authed) return null;

  return (
    <AppLayout>
      <div className="flex h-full flex-col" data-module="social">
        <header className="shrink-0 sticky top-0 z-20 border-b border-border/40 bg-surface-header glass-sm">
          <div className="flex items-center gap-3 px-4 py-3">
            <Button
              variant="ghost"
              size="icon"
              className="h-9 w-9"
              onClick={() => router.push("/social")}
              aria-label={t("backToFeed")}
            >
              <ArrowLeft className="size-4" />
            </Button>
            <h1 className="text-lg font-semibold text-foreground">
              {t("calendar")}
            </h1>
          </div>
          <StoriesBar
            characters={characters}
            selectedCharacterId={selectedCharacterId}
            onSelect={setPreferredCharacterId}
            showAllOption={false}
          />
        </header>

        <div className="flex-1 overflow-y-auto">
          <div className="mx-auto max-w-3xl px-4 py-4">
            {saveError ? (
              <p role="alert" className="mb-4 text-sm text-destructive">
                {saveError}
              </p>
            ) : null}
            <AnniversaryCalendar
              characterId={selectedCharacterId}
              festivalsEnabled={festivalsEnabled}
              onFestivalsEnabledChange={(enabled) =>
                void handleFestivalsEnabledChange(enabled)
              }
            />
          </div>
        </div>
      </div>
    </AppLayout>
  );
}
