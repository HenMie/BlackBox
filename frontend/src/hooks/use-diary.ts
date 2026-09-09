"use client";

import { useState, useCallback, useEffect, useRef } from "react";
import { api, ApiError } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import { registerSessionReset } from "@/lib/session-reset";

export interface DiaryEntry {
  id: string;
  user_id: string;
  character_id: string;
  entry_date: string;
  content: string;
  scope: string;
  created_at: string;
}

interface DiaryListResponse {
  entries: DiaryEntry[];
  total: number;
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

function diaryMonthRange(year: number, month: number) {
  const monthValue = String(month).padStart(2, "0");
  const lastDay = new Date(Date.UTC(year, month, 0)).getUTCDate();

  return {
    from: `${year}-${monthValue}-01`,
    to: `${year}-${monthValue}-${String(lastDay).padStart(2, "0")}`,
  };
}

function mergeDiaryEntries(responses: readonly DiaryListResponse[]) {
  const entriesById = new Map<string, DiaryEntry>();

  for (const response of responses) {
    for (const entry of response.entries) {
      if (!entriesById.has(entry.id)) {
        entriesById.set(entry.id, entry);
      }
    }
  }

  return Array.from(entriesById.values()).toSorted(
    (left, right) =>
      right.entry_date.localeCompare(left.entry_date) ||
      right.created_at.localeCompare(left.created_at),
  );
}

export function useDiaryEntries(
  characterIds: readonly string[],
  year: number,
  month: number,
) {
  const [entries, setEntries] = useState<DiaryEntry[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);
  const characterIdsKey = JSON.stringify(characterIds);

  const reset = useCallback(() => {
    requestSeqRef.current += 1;
    setEntries([]);
    setLoading(false);
    setError(null);
  }, []);

  const refresh = useCallback(async () => {
    const requestSeq = requestSeqRef.current + 1;
    const requestedCharacterIds = JSON.parse(characterIdsKey) as string[];
    requestSeqRef.current = requestSeq;
    setEntries([]);
    setLoading(requestedCharacterIds.length > 0);
    setError(null);

    if (requestedCharacterIds.length === 0) {
      return;
    }

    const { from, to } = diaryMonthRange(year, month);
    const results = await Promise.allSettled(
      requestedCharacterIds.map((characterId) => {
        const params = new URLSearchParams({
          character_id: characterId,
          from,
          to,
        });
        return api<DiaryListResponse>(`/v1/diary/list?${params}`);
      }),
    );

    if (requestSeqRef.current !== requestSeq) return;

    const successfulResponses: DiaryListResponse[] = [];
    const failureMessages = new Set<string>();
    for (const result of results) {
      if (result.status === "fulfilled") {
        successfulResponses.push(result.value);
      } else {
        failureMessages.add(
          resolveDiaryErrorMessage(result.reason, "Failed to load diary entries"),
        );
      }
    }

    setEntries(mergeDiaryEntries(successfulResponses));
    setError(
      failureMessages.size > 0
        ? Array.from(failureMessages).join("; ")
        : null,
    );
    setLoading(false);
  }, [characterIdsKey, month, year]);

  useEffect(() => {
    let cancelled = false;
    queueMicrotask(() => {
      if (!cancelled) {
        void refresh();
      }
    });

    return () => {
      cancelled = true;
      requestSeqRef.current += 1;
    };
  }, [refresh]);

  useEffect(
    () =>
      registerSessionReset(() => {
        reset();
        if (getAccessToken()) {
          void refresh();
        }
      }),
    [refresh, reset],
  );

  return { entries, loading, error, refresh };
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
  const { submitSocialGeneration } = await import("@/lib/social-tasks");
  await submitSocialGeneration("diary", { character_id: characterId, target_date: targetDate }, crypto.randomUUID());
  return api<DiaryEntry>(`/v1/diary?character_id=${encodeURIComponent(characterId)}&date=${encodeURIComponent(targetDate)}`);
}
