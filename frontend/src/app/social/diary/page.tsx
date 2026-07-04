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
  const td = useTranslations("diary");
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

  const selectedCharacter = useMemo(
    () => characters.find((character) => character.id === selectedCharacterId) ?? null,
    [characters, selectedCharacterId],
  );

  const { entry, loading: entryLoading, error: entryError, fetchEntry } = useDiaryEntry(selectedCharacterId);
  const { dates, loading: datesLoading, error: datesError, fetchDates } = useDiaryDates(selectedCharacterId);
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
        <header className="paper-divider sticky top-0 z-20 shrink-0 border-b border-paper-border/70 bg-surface-header/88 backdrop-blur-xl">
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
                  <div className="space-y-1">
                    <p className="text-[11px] font-medium tracking-[0.12em] text-muted-foreground/85">
                      {selectedCharacter ? selectedCharacter.name : t("diary")}
                    </p>
                    <h1 className="text-xl font-semibold tracking-[0.01em] text-foreground md:text-2xl">
                      {t("diary")}
                    </h1>
                    <p className="max-w-2xl text-sm leading-6 text-muted-foreground">
                      {selectedDate ?? entry?.entry_date ?? td("selectDate")}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
                    <span className="paper-chip rounded-full px-3 py-1">{dates.length}</span>
                    <span className="paper-chip rounded-full px-3 py-1">{selectedDate ?? "—"}</span>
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
          <div className="mx-auto flex max-w-5xl flex-col gap-5 px-4 py-5 md:px-6 md:py-6 lg:flex-row lg:items-start">
            <div className="w-full shrink-0 lg:w-[19rem]">
              <DiaryCalendar
                diaryDates={dates}
                loading={datesLoading}
                error={datesError}
                selectedDate={selectedDate}
                onSelectDate={handleSelectDate}
                onMonthChange={handleMonthChange}
                onRetryMonth={handleMonthChange}
              />
            </div>
            <DiaryEntryView
              entry={entry}
              loading={entryLoading}
              error={entryError}
              selectedDate={selectedDate}
            />
          </div>
        </div>
      </div>
    </AppLayout>
  );
}
