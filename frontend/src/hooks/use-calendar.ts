"use client";

import { useCallback, useMemo, useState } from "react";
import { api, ApiError } from "@/lib/api";

export interface CalendarItem {
  type: "festival" | "anniversary";
  code: string;
  title: string;
  date: string;
  note?: string | null;
}

export interface FestivalPreference {
  id?: string | null;
  festival_code: string;
  enabled: boolean;
  title_override?: string | null;
  note?: string | null;
}

export interface Anniversary {
  id: string;
  title: string;
  date: string | null;
  note?: string | null;
  created_at: string;
  updated_at: string;
}

interface CalendarMonthResponse {
  year: number;
  month: number;
  items: CalendarItem[];
}

interface FestivalPreferenceListResponse {
  items: FestivalPreference[];
}

interface AnniversaryMutationInput {
  title: string;
  date: string;
  note?: string;
}

export function useCalendar(characterId: string | null) {
  const [items, setItems] = useState<CalendarItem[]>([]);
  const [preferences, setPreferences] = useState<FestivalPreference[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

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
        setItems(data.items);
      } catch (err) {
        if (err instanceof ApiError) {
          setError(err.message);
        } else {
          setError("load calendar failed");
        }
      } finally {
        setLoading(false);
      }
    },
    [characterId],
  );

  const loadFestivalPreferences = useCallback(async () => {
    if (!characterId) {
      setPreferences([]);
      return;
    }

    try {
      const data = await api<FestivalPreferenceListResponse>(
        `/v1/calendar/${characterId}/festivals/preferences`,
      );
      setPreferences(data.items);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      }
    }
  }, [characterId]);

  const setFestivalEnabled = useCallback(
    async (festivalCode: string, enabled: boolean) => {
      if (!characterId) return;
      setError(null);
      const updated = await api<FestivalPreference>(
        `/v1/calendar/${characterId}/festivals/preferences/${festivalCode}`,
        {
          method: "PATCH",
          body: JSON.stringify({ enabled }),
        },
      );

      setPreferences((prev) => {
        const index = prev.findIndex(
          (item) => item.festival_code === festivalCode,
        );
        if (index < 0) {
          return [...prev, updated];
        }
        const next = [...prev];
        next[index] = updated;
        return next;
      });

      return updated;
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

  return {
    items,
    anniversaries,
    festivals,
    preferences,
    loading,
    error,
    refreshMonth,
    loadFestivalPreferences,
    setFestivalEnabled,
    createAnniversary,
    updateAnniversary,
    deleteAnniversary,
  };
}
