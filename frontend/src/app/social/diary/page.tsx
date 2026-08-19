"use client";

import { useCallback, useMemo, useState } from "react";
import { useTranslations } from "next-intl";

import { AppLayout } from "@/components/app-layout";
import { DiscoveryActions } from "@/components/social/discovery-actions";
import { DiscoveryHeader } from "@/components/social/discovery-header";
import { DiscoverySubnav } from "@/components/social/discovery-subnav";
import { JournalTimeline } from "@/components/social/journal-timeline";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { useCharacters } from "@/hooks/use-characters";
import { useDiaryEntries } from "@/hooks/use-diary";

export default function DiaryPage() {
  const authed = useAuthGuard();
  const t = useTranslations("social");
  const { characters } = useCharacters();
  const initialMonth = useMemo(() => new Date(), []);
  const [year, setYear] = useState(initialMonth.getFullYear());
  const [month, setMonth] = useState(initialMonth.getMonth() + 1);
  const [preferredCharacterId, setPreferredCharacterId] = useState<string | null>(null);

  const selectedCharacterId = preferredCharacterId && characters.some(
    (character) => character.id === preferredCharacterId,
  )
    ? preferredCharacterId
    : null;
  const selectedCharacter = selectedCharacterId
    ? characters.find((character) => character.id === selectedCharacterId) ?? null
    : null;
  const characterIds = useMemo(
    () => selectedCharacterId
      ? [selectedCharacterId]
      : characters.map((character) => character.id),
    [characters, selectedCharacterId],
  );
  const characterMap = useMemo(() => new Map(
    characters.map((character) => [
      character.id,
      { name: character.name, avatar_url: character.avatar_url },
    ]),
  ), [characters]);
  const { entries, loading, error, refresh } = useDiaryEntries(characterIds, year, month);

  const handleMonthChange = useCallback((nextYear: number, nextMonth: number) => {
    setYear(nextYear);
    setMonth(nextMonth);
  }, []);

  const loadEarlier = useCallback(() => {
    const previous = new Date(year, month - 2, 1);
    setYear(previous.getFullYear());
    setMonth(previous.getMonth() + 1);
  }, [month, year]);

  if (!authed) return null;

  return (
    <AppLayout
      leftPanel={<DiscoverySubnav activeMode="journal" />}
      leftPanelVariant="discovery"
      mobileShowChat
      mobileHideTitleBar
    >
      <div className="social-discovery-page flex h-full min-w-0 flex-col" data-module="social-discovery">
        <DiscoveryHeader
          mode="journal"
          title={t("journalReview")}
          description={selectedCharacter
            ? t("journalDescriptionSelected", { name: selectedCharacter.name })
            : t("journalDescriptionAll")}
          year={year}
          month={month}
          onMonthChange={handleMonthChange}
          actions={(
            <DiscoveryActions
              characters={characters}
              selectedCharacterId={selectedCharacterId}
              onCharacterSelect={setPreferredCharacterId}
            />
          )}
        />

        <JournalTimeline
          entries={entries}
          characterMap={characterMap}
          loading={loading}
          error={error}
          onRetry={() => void refresh()}
          onLoadEarlier={loadEarlier}
        />
      </div>
    </AppLayout>
  );
}
