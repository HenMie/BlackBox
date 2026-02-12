"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { CalendarDays, ChevronLeft, ChevronRight, Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import {
  type CalendarItem,
  type FestivalPreference,
  useCalendar,
} from "@/hooks/use-calendar";
import { cn } from "@/lib/utils";

interface AnniversaryCalendarProps {
  characterId: string | null;
}

interface AnniversaryFormState {
  id?: string;
  title: string;
  date: string;
  note: string;
}

export function AnniversaryCalendar({ characterId }: AnniversaryCalendarProps) {
  const t = useTranslations("calendar");
  const tc = useTranslations("common");
  const {
    items,
    preferences,
    loading,
    error,
    refreshMonth,
    loadFestivalPreferences,
    setFestivalEnabled,
    createAnniversary,
    updateAnniversary,
    deleteAnniversary,
  } = useCalendar(characterId);

  const today = useMemo(() => new Date(), []);
  const [year, setYear] = useState(today.getFullYear());
  const [month, setMonth] = useState(today.getMonth() + 1);
  const [selectedDate, setSelectedDate] = useState(
    toDateString(today.getFullYear(), today.getMonth() + 1, today.getDate()),
  );
  const [dialogOpen, setDialogOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState<AnniversaryFormState>({
    title: "",
    date: toDateString(today.getFullYear(), today.getMonth() + 1, today.getDate()),
    note: "",
  });

  useEffect(() => {
    if (!characterId) return;
    void refreshMonth(year, month);
  }, [characterId, month, refreshMonth, year]);

  useEffect(() => {
    if (!characterId) return;
    void loadFestivalPreferences();
  }, [characterId, loadFestivalPreferences]);

  const itemsByDay = useMemo(() => {
    const map = new Map<string, CalendarItem[]>();
    for (const item of items) {
      const key = item.date;
      const list = map.get(key) ?? [];
      list.push(item);
      map.set(key, list);
    }
    return map;
  }, [items]);

  const selectedItems = useMemo(
    () => itemsByDay.get(selectedDate) ?? [],
    [itemsByDay, selectedDate],
  );

  const festivalPreferences = useMemo(() => {
    const map = new Map<string, FestivalPreference>();
    for (const pref of preferences) {
      map.set(pref.festival_code, pref);
    }
    return map;
  }, [preferences]);

  const monthDays = getDaysInMonth(year, month);
  const firstWeekday = getFirstDayOfWeek(year, month);
  const weekdays = t.raw("weekdays") as string[];

  const openCreateDialog = useCallback(() => {
    setForm({
      title: "",
      date: selectedDate,
      note: "",
    });
    setDialogOpen(true);
  }, [selectedDate]);

  const openEditDialog = useCallback((item: CalendarItem) => {
    if (!item.code.startsWith("anniversary:")) return;
    setForm({
      id: item.code.replace("anniversary:", ""),
      title: item.title,
      date: item.date,
      note: item.note ?? "",
    });
    setDialogOpen(true);
  }, []);

  const handleSave = useCallback(async () => {
    if (!characterId || !form.title.trim()) return;
    setSaving(true);
    try {
      if (form.id) {
        await updateAnniversary(form.id, {
          title: form.title,
          date: form.date,
          note: form.note,
        });
      } else {
        await createAnniversary({
          title: form.title,
          date: form.date,
          note: form.note,
        });
      }
      await refreshMonth(year, month);
      setDialogOpen(false);
    } finally {
      setSaving(false);
    }
  }, [characterId, createAnniversary, form, month, refreshMonth, updateAnniversary, year]);

  const handleDelete = useCallback(async () => {
    if (!form.id) return;
    setSaving(true);
    try {
      await deleteAnniversary(form.id);
      await refreshMonth(year, month);
      setDialogOpen(false);
    } finally {
      setSaving(false);
    }
  }, [deleteAnniversary, form.id, month, refreshMonth, year]);

  const prevMonth = useCallback(() => {
    if (month === 1) {
      setYear((value) => value - 1);
      setMonth(12);
      return;
    }
    setMonth((value) => value - 1);
  }, [month]);

  const nextMonth = useCallback(() => {
    if (month === 12) {
      setYear((value) => value + 1);
      setMonth(1);
      return;
    }
    setMonth((value) => value + 1);
  }, [month]);

  if (!characterId) {
    return <div className="text-sm text-muted-foreground">{t("noCharacter")}</div>;
  }

  return (
    <div className="space-y-5">
      <div className="rounded-2xl border bg-card p-4">
        <div className="mb-4 flex items-center justify-between">
          <div className="inline-flex items-center gap-2 text-sm font-semibold">
            <CalendarDays className="size-4" />
            <span>{t("title")}</span>
          </div>
          <Button onClick={openCreateDialog} size="sm" className="gap-1">
            <Plus className="size-3.5" />
            {t("addAnniversary")}
          </Button>
        </div>

        <div className="mb-4 flex items-center justify-between">
          <Button variant="ghost" size="icon" onClick={prevMonth}>
            <ChevronLeft className="size-4" />
          </Button>
          <h3 className="text-sm font-semibold">{t("yearMonth", { year, month })}</h3>
          <Button variant="ghost" size="icon" onClick={nextMonth}>
            <ChevronRight className="size-4" />
          </Button>
        </div>

        <div className="mb-2 grid grid-cols-7 gap-1 text-center text-[11px] text-muted-foreground">
          {weekdays.map((label) => (
            <div key={label} className="py-1">
              {label}
            </div>
          ))}
        </div>

        <div className="grid grid-cols-7 gap-1">
          {Array.from({ length: firstWeekday }).map((_, index) => (
            <div key={`empty-${index}`} className="h-10" />
          ))}
          {Array.from({ length: monthDays }).map((_, index) => {
            const day = index + 1;
            const date = toDateString(year, month, day);
            const dayItems = itemsByDay.get(date) ?? [];
            const hasFestival = dayItems.some((item) => item.type === "festival");
            const hasAnniversary = dayItems.some((item) => item.type === "anniversary");
            const selected = selectedDate === date;

            return (
              <button
                key={date}
                type="button"
                onClick={() => setSelectedDate(date)}
                className={cn(
                  "relative h-10 rounded-md text-sm transition-colors",
                  selected
                    ? "bg-primary text-primary-foreground"
                    : "hover:bg-muted",
                )}
              >
                {day}
                <span className="absolute bottom-1 left-1/2 flex -translate-x-1/2 items-center gap-1">
                  {hasFestival && <span className="size-1.5 rounded-full bg-amber-500" />}
                  {hasAnniversary && <span className="size-1.5 rounded-full bg-rose-500" />}
                </span>
              </button>
            );
          })}
        </div>

        {loading && <p className="mt-3 text-xs text-muted-foreground">{tc("loading")}</p>}
        {error && <p className="mt-3 text-xs text-destructive">{t("loadFailed")}</p>}
      </div>

      <div className="rounded-2xl border bg-card p-4">
        <h4 className="mb-2 text-sm font-semibold">{t("dayItems")}</h4>
        {selectedItems.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("noItems")}</p>
        ) : (
          <div className="space-y-2">
            {selectedItems.map((item) => {
              const isAnniversary = item.type === "anniversary";
              return (
                <button
                  key={item.code}
                  type="button"
                  className="w-full rounded-lg border p-3 text-left hover:bg-muted/40"
                  onClick={() => {
                    if (isAnniversary) {
                      openEditDialog(item);
                    }
                  }}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium">{item.title}</span>
                    <span className="text-[11px] text-muted-foreground">
                      {isAnniversary ? t("anniversary") : t("festival")}
                    </span>
                  </div>
                  {item.note && (
                    <p className="mt-1 text-xs text-muted-foreground">{item.note}</p>
                  )}
                </button>
              );
            })}
          </div>
        )}
      </div>

      <div className="rounded-2xl border bg-card p-4">
        <h4 className="mb-2 text-sm font-semibold">{t("festivalPreferences")}</h4>
        <div className="space-y-2">
          {preferences.map((pref) => (
            <div
              key={pref.festival_code}
              className="flex items-center justify-between rounded-lg border px-3 py-2"
            >
              <span className="text-sm">{t(`festivalNames.${pref.festival_code}`)}</span>
              <Switch
                checked={festivalPreferences.get(pref.festival_code)?.enabled ?? true}
                onCheckedChange={(checked) => {
                  void (async () => {
                    try {
                      await setFestivalEnabled(pref.festival_code, checked);
                      await refreshMonth(year, month);
                    } catch {
                      return;
                    }
                  })();
                }}
              />
            </div>
          ))}
        </div>
      </div>

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{form.id ? t("editAnniversary") : t("addAnniversary")}</DialogTitle>
          </DialogHeader>

          <div className="space-y-3">
            <div className="space-y-2">
              <Label>{t("anniversaryTitle")}</Label>
              <Input
                value={form.title}
                onChange={(event) =>
                  setForm((prev) => ({ ...prev, title: event.target.value }))
                }
              />
            </div>
            <div className="space-y-2">
              <Label>{t("anniversaryDate")}</Label>
              <Input
                type="date"
                value={form.date}
                onChange={(event) =>
                  setForm((prev) => ({ ...prev, date: event.target.value }))
                }
              />
            </div>
            <div className="space-y-2">
              <Label>{t("anniversaryNote")}</Label>
              <Input
                value={form.note}
                onChange={(event) =>
                  setForm((prev) => ({ ...prev, note: event.target.value }))
                }
              />
            </div>
          </div>

          <DialogFooter className="gap-2 sm:justify-between">
            {form.id ? (
              <Button
                variant="destructive"
                onClick={() => void handleDelete()}
                disabled={saving}
                className="gap-1"
              >
                <Trash2 className="size-3.5" />
                {t("deleteAnniversary")}
              </Button>
            ) : (
              <div />
            )}
            <div className="flex gap-2">
              <Button variant="outline" onClick={() => setDialogOpen(false)}>
                {tc("cancel")}
              </Button>
              <Button onClick={() => void handleSave()} disabled={saving || !form.title.trim()}>
                {saving ? tc("saving") : tc("save")}
              </Button>
            </div>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function getDaysInMonth(year: number, month: number): number {
  return new Date(year, month, 0).getDate();
}

function getFirstDayOfWeek(year: number, month: number): number {
  return new Date(year, month - 1, 1).getDay();
}

function toDateString(year: number, month: number, day: number): string {
  const m = String(month).padStart(2, "0");
  const d = String(day).padStart(2, "0");
  return `${year}-${m}-${d}`;
}

