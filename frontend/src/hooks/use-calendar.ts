"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, api } from "@/lib/api";

export interface CalendarItem {
  type: "festival" | "anniversary";
  code: string;
  title: string;
  date: string;
  note?: string | null;
  is_lunar?: boolean | null;
  memory_sync_status?: string | null;
  memory_operation_id?: string | null;
  memory_sync_error?: string | null;
}

export interface Anniversary {
  id: string;
  title: string;
  date: string | null;
  note?: string | null;
  created_at: string;
  updated_at: string;
  memory_sync_status: string;
  memory_operation_id?: string | null;
  memory_sync_error?: string | null;
}

interface CalendarMonthResponse {
  year: number;
  month: number;
  items: CalendarItem[];
}

interface AnniversaryMutationInput {
  title: string;
  date: string;
  note?: string;
}

function resolveCalendarErrorMessage(error: unknown, fallback: string) {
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

export function useCalendar(characterId: string | null) {
  const [items, setItems] = useState<CalendarItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestVersionRef = useRef(0);

  useEffect(() => {
    requestVersionRef.current += 1;
    setItems([]);
    setError(null);
    setLoading(false);
  }, [characterId]);

  const anniversaries = useMemo(
    () => items.filter((item) => item.type === "anniversary"),
    [items],
  );

  const festivals = useMemo(
    () => items.filter((item) => item.type === "festival"),
    [items],
  );

  const refreshMonth = useCallback(
    async (year: number, month: number) => {
      if (!characterId) {
        setItems([]);
        return;
      }

      const requestVersion = requestVersionRef.current + 1;
      requestVersionRef.current = requestVersion;
      try {
        setLoading(true);
        setError(null);
        const query = new URLSearchParams({
          year: String(year),
          month: String(month),
        });
        const data = await api<CalendarMonthResponse>(
          `/v1/calendar/${characterId}?${query.toString()}`,
        );
        if (requestVersion !== requestVersionRef.current) return;
        setItems(data.items);
      } catch (error) {
        if (requestVersion !== requestVersionRef.current) return;
        setError(resolveCalendarErrorMessage(error, "Failed to load calendar"));
      } finally {
        if (requestVersion === requestVersionRef.current) {
          setLoading(false);
        }
      }
    },
    [characterId],
  );

  const createAnniversary = useCallback(
    async (input: AnniversaryMutationInput): Promise<Anniversary> => {
      if (!characterId) throw new Error("character_id missing");
      return api<Anniversary>(`/v1/calendar/${characterId}/anniversaries`, {
        method: "POST",
        body: JSON.stringify(input),
      });
    },
    [characterId],
  );

  const updateAnniversary = useCallback(
    async (
      anniversaryId: string,
      input: Partial<AnniversaryMutationInput>,
    ): Promise<Anniversary> => {
      if (!characterId) throw new Error("character_id missing");
      return api<Anniversary>(
        `/v1/calendar/${characterId}/anniversaries/${anniversaryId}`,
        {
          method: "PATCH",
          body: JSON.stringify(input),
        },
      );
    },
    [characterId],
  );

  const deleteAnniversary = useCallback(
    async (anniversaryId: string): Promise<void> => {
      if (!characterId) return;
      await api(`/v1/calendar/${characterId}/anniversaries/${anniversaryId}`, {
        method: "DELETE",
      });
    },
    [characterId],
  );

  const retryAnniversaryMemorySync = useCallback(
    async (anniversaryId: string): Promise<Anniversary> => {
      if (!characterId) throw new Error("character_id missing");
      return api<Anniversary>(
        `/v1/calendar/${characterId}/anniversaries/${anniversaryId}/memory-sync/retry`,
        { method: "POST" },
      );
    },
    [characterId],
  );

  return {
    items,
    anniversaries,
    festivals,
    loading,
    error,
    refreshMonth,
    createAnniversary,
    updateAnniversary,
    deleteAnniversary,
    retryAnniversaryMemorySync,
  };
}
