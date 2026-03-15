"use client";

import { useState, useCallback, useMemo } from "react";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { AppLayout } from "@/components/app-layout";
import { StoriesBar } from "@/components/social/stories-bar";
import { DiaryCalendar, DiaryEntryView } from "@/components/diary";
import { useCharacters } from "@/hooks/use-characters";
import { useDiaryEntry, useDiaryDates } from "@/hooks/use-diary";
import { Button } from "@/components/ui/button";

export default function DiaryPage() {
  const authed = useAuthGuard();
  const t = useTranslations("social");
  const router = useRouter();
  const { characters } = useCharacters();

  const [preferredCharacterId, setPreferredCharacterId] = useState<string | null>(null);
  const selectedCharacterId = useMemo(() => {
    if (characters.length === 0) return null;
    const hasPreferredCharacter = characters.some((character) => {
      return character.id === preferredCharacterId;
    });
    return hasPreferredCharacter ? preferredCharacterId : characters[0].id;
  }, [characters, preferredCharacterId]);

  const { entry, loading: entryLoading, fetchEntry } = useDiaryEntry(selectedCharacterId);
  const { dates, fetchDates } = useDiaryDates(selectedCharacterId);
  const [selectedDate, setSelectedDate] = useState<string | null>(null);

  const handleSelectDate = useCallback(
    (date: string) => {
      if (!selectedCharacterId) return;
      setSelectedDate(date);
      fetchEntry(date);
    },
    [selectedCharacterId, fetchEntry],
  );

  const handleMonthChange = useCallback(
    (year: number, month: number) => {
      fetchDates(year, month);
    },
    [fetchDates],
  );

  const handleCharacterSelect = useCallback((id: string | null) => {
    setPreferredCharacterId(id);
    setSelectedDate(null);
  }, []);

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
              {t("diary")}
            </h1>
          </div>
          <StoriesBar
            characters={characters}
            selectedCharacterId={selectedCharacterId}
            onSelect={handleCharacterSelect}
            showAllOption={false}
          />
        </header>

        <div className="flex-1 overflow-y-auto">
          <div className="mx-auto max-w-2xl px-4 py-4">
            <div className="flex flex-col lg:flex-row gap-6">
              <div className="w-full lg:w-72 shrink-0">
                <DiaryCalendar
                  diaryDates={dates}
                  selectedDate={selectedDate}
                  onSelectDate={handleSelectDate}
                  onMonthChange={handleMonthChange}
                />
              </div>
              <DiaryEntryView
                entry={entry}
                loading={entryLoading}
                selectedDate={selectedDate}
              />
            </div>
          </div>
        </div>
      </div>
    </AppLayout>
  );
}
