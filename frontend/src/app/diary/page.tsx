"use client";

import { useEffect, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { isAuthenticated } from "@/lib/auth";
import { AppLayout } from "@/components/app-layout";
import { PageTransition } from "@/components/motion";
import { useCharacters } from "@/hooks/use-characters";
import { useDiaryEntry, useDiaryDates } from "@/hooks/use-diary";
import { DiaryCalendar, DiaryEntryView } from "@/components/diary";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

export default function DiaryPage() {
  const router = useRouter();
  const { characters, loading: charsLoading } = useCharacters();
  const [selectedCharacterId, setSelectedCharacterId] = useState<string | null>(
    null
  );
  const [selectedDate, setSelectedDate] = useState<string | null>(null);

  const { entry, loading: entryLoading, fetchEntry } = useDiaryEntry(selectedCharacterId);
  const { dates, fetchDates } = useDiaryDates(selectedCharacterId);

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/auth/login");
    }
  }, [router]);

  useEffect(() => {
    if (characters.length > 0 && !selectedCharacterId) {
      setSelectedCharacterId(characters[0].id);
    }
  }, [characters, selectedCharacterId]);

  useEffect(() => {
    if (selectedCharacterId) {
      setSelectedDate(null);
    }
  }, [selectedCharacterId]);

  const handleSelectDate = useCallback(
    (date: string) => {
      setSelectedDate(date);
      fetchEntry(date);
    },
    [fetchEntry]
  );

  const handleMonthChange = useCallback(
    (year: number, month: number) => {
      fetchDates(year, month);
    },
    [fetchDates]
  );

  if (!isAuthenticated()) return null;

  return (
    <AppLayout>
      <PageTransition>
      <div className="flex h-full flex-col">
        {/* Header */}
        <div className="flex items-center gap-4 border-b px-4 py-3 shrink-0">
          <h1 className="text-lg font-semibold">Diary</h1>
          {!charsLoading && characters.length > 1 && (
            <Select
              value={selectedCharacterId || undefined}
              onValueChange={setSelectedCharacterId}
            >
              <SelectTrigger className="w-[180px]">
                <SelectValue placeholder="Select character" />
              </SelectTrigger>
              <SelectContent>
                {characters.map((c) => (
                  <SelectItem key={c.id} value={c.id}>
                    {c.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto">
          <div className="mx-auto max-w-4xl px-4 py-6">
            <div className="flex flex-col md:flex-row gap-6">
              <div className="w-full md:w-72 shrink-0">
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
      </PageTransition>
    </AppLayout>
  );
}
