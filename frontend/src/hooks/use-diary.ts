"use client";

import { useState, useCallback, useEffect, useRef } from "react";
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

function resolveDiaryErrorMessage(error: unknown, fallback: string) {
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

export function useDiaryEntry(characterId: string | null) {
  const [entry, setEntry] = useState<DiaryEntry | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestVersionRef = useRef(0);

  useEffect(() => {
    requestVersionRef.current += 1;
    setEntry(null);
    setError(null);
    setLoading(false);
  }, [characterId]);

  const fetchEntry = useCallback(
    async (date: string) => {
      if (!characterId) return;
      const requestVersion = requestVersionRef.current + 1;
      requestVersionRef.current = requestVersion;
      try {
        setLoading(true);
        setError(null);
        const data = await api<DiaryEntry>(
          `/v1/diary?character_id=${characterId}&date=${date}`
        );
        if (requestVersion !== requestVersionRef.current) return;
        setEntry(data);
      } catch (error) {
        if (requestVersion !== requestVersionRef.current) return;
        if (error instanceof ApiError && error.status === 404) {
          setEntry(null);
          setError(null); // no entry for this date is not an error
        } else {
          setError(resolveDiaryErrorMessage(error, "Failed to load diary entry"));
        }
      } finally {
        if (requestVersion === requestVersionRef.current) {
          setLoading(false);
        }
      }
    },
    [characterId]
  );

  return { entry, loading, error, fetchEntry };
}

export function useDiaryDates(characterId: string | null) {
  const [dates, setDates] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestVersionRef = useRef(0);

  useEffect(() => {
    requestVersionRef.current += 1;
    setDates([]);
    setError(null);
    setLoading(false);
  }, [characterId]);

  const fetchDates = useCallback(
    async (year: number, month: number) => {
      if (!characterId) return;
      const requestVersion = requestVersionRef.current + 1;
      requestVersionRef.current = requestVersion;
      try {
        setLoading(true);
        setError(null);
        const data = await api<{ dates: string[] }>(
          `/v1/diary/dates?character_id=${characterId}&year=${year}&month=${month}`
        );
        if (requestVersion !== requestVersionRef.current) return;
        setDates(data.dates);
      } catch (error) {
        if (requestVersion !== requestVersionRef.current) return;
        setError(resolveDiaryErrorMessage(error, "Failed to load diary dates"));
      } finally {
        if (requestVersion === requestVersionRef.current) {
          setLoading(false);
        }
      }
    },
    [characterId]
  );

  return { dates, loading, error, fetchDates };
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
