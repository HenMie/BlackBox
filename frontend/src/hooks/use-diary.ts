"use client";

import { useState, useCallback } from "react";
import { api, ApiError } from "@/lib/api";

export interface DiaryEntry {
  id: string;
  user_id: string;
  character_id: string;
  entry_date: string;
  content: string;
  scope: string;
  created_at: string;
}

export function useDiaryEntry(characterId: string | null) {
  const [entry, setEntry] = useState<DiaryEntry | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchEntry = useCallback(
    async (date: string) => {
      if (!characterId) return;
      try {
        setLoading(true);
        setError(null);
        const data = await api<DiaryEntry>(
          `/v1/diary?character_id=${characterId}&date=${date}`
        );
        setEntry(data);
      } catch (err) {
        setEntry(null);
        if (err instanceof ApiError) {
          if (err.status === 404) {
            setError(null); // no entry for this date is not an error
          } else {
            setError("Failed to load diary entry");
          }
        }
      } finally {
        setLoading(false);
      }
    },
    [characterId]
  );

  return { entry, loading, error, fetchEntry };
}

export function useDiaryDates(characterId: string | null) {
  const [dates, setDates] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);

  const fetchDates = useCallback(
    async (year: number, month: number) => {
      if (!characterId) return;
      try {
        setLoading(true);
        const data = await api<{ dates: string[] }>(
          `/v1/diary/dates?character_id=${characterId}&year=${year}&month=${month}`
        );
        setDates(data.dates);
      } catch {
        setDates([]);
      } finally {
        setLoading(false);
      }
    },
    [characterId]
  );

  return { dates, loading, fetchDates };
}

export async function generateDiary(
  characterId: string,
  targetDate: string
): Promise<DiaryEntry> {
  return api<DiaryEntry>("/v1/diary/generate", {
    method: "POST",
    body: JSON.stringify({
      character_id: characterId,
      target_date: targetDate,
    }),
  });
}
