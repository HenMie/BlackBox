"use client";

import { useEffect, useState, useMemo, useCallback, useRef } from "react";
import { useTranslations } from "next-intl";
import { ChevronLeft, ChevronRight, BookOpen } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

interface DiaryCalendarProps {
  diaryDates: string[];
  selectedDate: string | null;
  onSelectDate: (date: string) => void;
  onMonthChange: (year: number, month: number) => void;
}

function getDaysInMonth(year: number, month: number): number {
  return new Date(year, month, 0).getDate();
}

function getFirstDayOfWeek(year: number, month: number): number {
  return new Date(year, month - 1, 1).getDay();
}

function formatDate(year: number, month: number, day: number): string {
  return `${year}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

export function DiaryCalendar({
  diaryDates,
  selectedDate,
  onSelectDate,
  onMonthChange,
}: DiaryCalendarProps) {
  const today = useMemo(() => new Date(), []);
  const [year, setYear] = useState(today.getFullYear());
  const [month, setMonth] = useState(today.getMonth() + 1);
  const t = useTranslations("diary");
  const weekdays = t.raw("weekdays") as string[];

  const dateSet = useMemo(() => new Set(diaryDates), [diaryDates]);

  const daysInMonth = getDaysInMonth(year, month);
  const firstDay = getFirstDayOfWeek(year, month);

  const gridRef = useRef<HTMLDivElement>(null);

  // Compute the initial focused day: selected date > today > day 1
  const initialFocusedDay = useMemo(() => {
    if (selectedDate) {
      const [sy, sm, sd] = selectedDate.split("-").map(Number);
      if (sy === year && sm === month && sd >= 1 && sd <= daysInMonth) {
        return sd;
      }
    }
    if (year === today.getFullYear() && month === today.getMonth() + 1) {
      return today.getDate();
    }
    return 1;
  }, [year, month, selectedDate, daysInMonth, today]);

  const [focusedDay, setFocusedDay] = useState(initialFocusedDay);

  // Reset focusedDay when month/year changes or selectedDate changes
  useEffect(() => {
    setFocusedDay(initialFocusedDay);
  }, [initialFocusedDay]);

  const focusDayButton = useCallback(
    (day: number) => {
      const dateStr = formatDate(year, month, day);
      const btn = gridRef.current?.querySelector<HTMLButtonElement>(
        `[data-day="${dateStr}"]`
      );
      btn?.focus();
    },
    [year, month]
  );

  const handleDayKeyDown = useCallback(
    (e: React.KeyboardEvent, day: number) => {
      let nextDay: number | null = null;

      switch (e.key) {
        case "ArrowRight":
          if (day < daysInMonth) nextDay = day + 1;
          break;
        case "ArrowLeft":
          if (day > 1) nextDay = day - 1;
          break;
        case "ArrowDown":
          if (day + 7 <= daysInMonth) nextDay = day + 7;
          break;
        case "ArrowUp":
          if (day - 7 >= 1) nextDay = day - 7;
          break;
        default:
          return;
      }

      if (nextDay !== null) {
        e.preventDefault();
        setFocusedDay(nextDay);
        focusDayButton(nextDay);
      }
    },
    [daysInMonth, focusDayButton]
  );

  useEffect(() => {
    onMonthChange(year, month);
  }, [year, month, onMonthChange]);

  const prevMonth = useCallback(() => {
    if (month === 1) {
      setYear((y) => y - 1);
      setMonth(12);
    } else {
      setMonth((m) => m - 1);
    }
  }, [month]);

  const nextMonth = useCallback(() => {
    if (month === 12) {
      setYear((y) => y + 1);
      setMonth(1);
    } else {
      setMonth((m) => m + 1);
    }
  }, [month]);

  const cells: (number | null)[] = [];
  for (let i = 0; i < firstDay; i++) cells.push(null);
  for (let d = 1; d <= daysInMonth; d++) cells.push(d);

  const todayStr = formatDate(
    today.getFullYear(),
    today.getMonth() + 1,
    today.getDate()
  );

  return (
    <div className="rounded-2xl glass-panel p-4">
      {/* Month navigation */}
      <div className="flex items-center justify-between mb-4">
        <Button
          variant="ghost"
          size="icon"
          onClick={prevMonth}
          aria-label="Previous month"
          className="h-8 w-8 rounded-full"
        >
          <ChevronLeft className="size-4" />
        </Button>
        <h3 className="text-sm font-semibold">
          {t("yearMonth", { year, month })}
        </h3>
        <Button
          variant="ghost"
          size="icon"
          onClick={nextMonth}
          aria-label="Next month"
          className="h-8 w-8 rounded-full"
        >
          <ChevronRight className="size-4" />
        </Button>
      </div>

      {/* Weekday headers */}
      <div className="grid grid-cols-7 gap-1 text-center [font-size:var(--font-size-micro)] font-medium text-muted-foreground mb-2">
        {weekdays.map((w: string) => (
          <div key={w} className="py-1">
            {w}
          </div>
        ))}
      </div>

      {/* Days grid */}
      <div ref={gridRef} role="grid" className="grid grid-cols-7 gap-1">
        {cells.map((day, i) => {
          if (day === null) {
            return <div key={`empty-${i}`} />;
          }
          const dateStr = formatDate(year, month, day);
          const hasDiary = dateSet.has(dateStr);
          const isSelected = selectedDate === dateStr;
          const isToday = dateStr === todayStr;

          return (
            <button
              key={dateStr}
              data-day={dateStr}
              tabIndex={day === focusedDay ? 0 : -1}
              onClick={() => onSelectDate(dateStr)}
              onKeyDown={(e) => handleDayKeyDown(e, day)}
              aria-pressed={isSelected}
              aria-current={isToday ? "date" : undefined}
              aria-label={dateStr}
              className={cn(
                "relative flex h-9 w-full items-center justify-center rounded-full text-sm transition-all cursor-pointer",
                isSelected
                  ? "bg-primary text-primary-foreground shadow-sm"
                  : hasDiary
                    ? "bg-primary/10 text-primary hover:bg-primary/20 font-medium"
                    : "hover:bg-accent text-foreground",
                isToday && !isSelected && "ring-1 ring-primary/30 font-bold"
              )}
            >
              {day}
              {hasDiary && !isSelected && (
                <span className="absolute bottom-1 left-1/2 [transform:translateX(-50%)] size-1 rounded-full bg-primary" />
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}

interface DiaryEntryViewProps {
  entry: {
    entry_date: string;
    content: string;
    created_at: string;
  } | null;
  loading: boolean;
  selectedDate: string | null;
}

export function DiaryEntryView({
  entry,
  loading,
  selectedDate,
}: DiaryEntryViewProps) {
  const t = useTranslations("diary");

  if (loading) {
    return (
      <div className="flex-1 rounded-2xl glass-panel overflow-hidden">
        <div className="border-b border-border px-5 py-4">
          <div className="flex items-center gap-2.5">
            <Skeleton className="h-8 w-8 rounded-lg" />
            <Skeleton className="h-4 w-24" />
          </div>
        </div>
        <div className="p-5 space-y-3">
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-3/4" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-5/6" />
        </div>
      </div>
    );
  }

  if (!selectedDate) {
    return (
      <div className="flex-1 rounded-2xl glass-panel p-6">
        <div className="flex flex-col items-center justify-center py-16 gap-4">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-primary/10">
            <BookOpen className="size-7 text-primary/60" />
          </div>
          <p className="text-sm text-muted-foreground">{t("selectDate")}</p>
        </div>
      </div>
    );
  }

  if (!entry) {
    return (
      <div className="flex-1 rounded-2xl glass-panel p-6">
        <div className="flex flex-col items-center justify-center py-16 gap-4">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-muted">
            <BookOpen className="size-7 text-muted-foreground/50" />
          </div>
          <p className="text-sm text-muted-foreground">
            {t("noEntry", { date: selectedDate })}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 rounded-2xl glass-panel overflow-hidden">
      <div className="border-b border-border px-5 py-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary/10">
            <BookOpen className="size-4 text-primary" />
          </div>
          <h3 className="text-sm font-semibold">{entry.entry_date}</h3>
        </div>
      </div>
      <div className="p-5">
        <div className="whitespace-pre-wrap leading-relaxed text-sm text-foreground/90">
          {entry.content}
        </div>
      </div>
    </div>
  );
}
