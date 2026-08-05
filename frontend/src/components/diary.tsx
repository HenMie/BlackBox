"use client";

import { useEffect, useState, useMemo, useCallback, useId, useRef } from "react";
import { useTranslations } from "next-intl";
import { ChevronLeft, ChevronRight, BookOpen, Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

interface DiaryCalendarProps {
  diaryDates: string[];
  loading?: boolean;
  error?: string | null;
  selectedDate: string | null;
  onSelectDate: (date: string) => void;
  onMonthChange: (year: number, month: number) => void;
  onRetryMonth?: (year: number, month: number) => void;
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
  loading = false,
  error = null,
  selectedDate,
  onSelectDate,
  onMonthChange,
  onRetryMonth,
}: DiaryCalendarProps) {
  const today = useMemo(() => new Date(), []);
  const [year, setYear] = useState(today.getFullYear());
  const [month, setMonth] = useState(today.getMonth() + 1);
  const datesErrorTitleId = useId();
  const datesErrorDetailId = useId();
  const t = useTranslations("diary");
  const weekdays = t.raw("weekdays") as string[];

  const dateSet = useMemo(() => new Set(diaryDates), [diaryDates]);
  const diaryCount = diaryDates.filter((date) => date.startsWith(`${year}-${String(month).padStart(2, "0")}-`)).length;

  const daysInMonth = getDaysInMonth(year, month);
  const firstDay = getFirstDayOfWeek(year, month);

  const gridRef = useRef<HTMLDivElement>(null);
  const pendingFocusDateRef = useRef<string | null>(null);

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

  const [focusedDate, setFocusedDate] = useState(
    formatDate(year, month, initialFocusedDay),
  );
  const [focusedYear, focusedMonth, storedFocusedDay] = focusedDate.split("-").map(Number);
  const focusedDay = focusedYear === year && focusedMonth === month
    ? storedFocusedDay
    : initialFocusedDay;

  const focusDayButton = useCallback(
    (day: number) => {
      const dateStr = formatDate(year, month, day);
      const btn = gridRef.current?.querySelector<HTMLButtonElement>(`[data-day="${dateStr}"]`);
      btn?.focus();
    },
    [year, month],
  );

  useEffect(() => {
    const pendingFocusDate = pendingFocusDateRef.current;
    if (!pendingFocusDate) return;

    const [targetYear, targetMonth, targetDay] = pendingFocusDate.split("-").map(Number);
    if (targetYear !== year || targetMonth !== month) return;

    pendingFocusDateRef.current = null;
    focusDayButton(targetDay);
  }, [focusDayButton, month, year]);

  const handleDayKeyDown = useCallback(
    (e: React.KeyboardEvent, day: number) => {
      let dayOffset: number;

      switch (e.key) {
        case "ArrowRight":
          dayOffset = 1;
          break;
        case "ArrowLeft":
          dayOffset = -1;
          break;
        case "ArrowDown":
          dayOffset = 7;
          break;
        case "ArrowUp":
          dayOffset = -7;
          break;
        default:
          return;
      }

      e.preventDefault();
      const targetDate = new Date(year, month - 1, day + dayOffset);
      const targetYear = targetDate.getFullYear();
      const targetMonth = targetDate.getMonth() + 1;
      const targetDay = targetDate.getDate();
      const targetDateString = formatDate(targetYear, targetMonth, targetDay);
      setFocusedDate(targetDateString);

      if (targetYear === year && targetMonth === month) {
        focusDayButton(targetDay);
        return;
      }

      pendingFocusDateRef.current = targetDateString;
      setYear(targetYear);
      setMonth(targetMonth);
    },
    [focusDayButton, month, year],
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
  while (cells.length % 7 !== 0) cells.push(null);
  const weeks = Array.from(
    { length: cells.length / 7 },
    (_, index) => cells.slice(index * 7, index * 7 + 7),
  );

  const todayStr = formatDate(today.getFullYear(), today.getMonth() + 1, today.getDate());

  return (
    <section className="paper-panel paper-shell overflow-hidden rounded-[1.75rem] border-transparent bg-paper/84 p-5 shadow-none">
      <div className="paper-divider mb-4 space-y-4 border-b border-paper-border/60 pb-4">
        <div className="flex items-center justify-between gap-3">
          <div className="space-y-1">
            <h2 className="text-base font-semibold text-foreground">{t("yearMonth", { year, month })}</h2>
            <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
              <span className="paper-chip rounded-full px-2.5 py-1">{diaryCount}</span>
              <span className="paper-chip rounded-full px-2.5 py-1">{selectedDate ?? todayStr}</span>
            </div>
          </div>
          <div className="flex items-center gap-1">
            <Button
              variant="ghost"
              size="icon"
              onClick={prevMonth}
              aria-label={t("previousMonth")}
              title={t("previousMonth")}
              className="h-9 w-9 rounded-full"
            >
              <ChevronLeft className="size-4" />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              onClick={nextMonth}
              aria-label={t("nextMonth")}
              title={t("nextMonth")}
              className="h-9 w-9 rounded-full"
            >
              <ChevronRight className="size-4" />
            </Button>
          </div>
        </div>
        <div className="paper-note flex items-center justify-between rounded-[1.15rem] px-3 py-2 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-2"><span className="size-2 rounded-full bg-primary/75" />{t("selectDate")}</span>
          <span aria-busy={loading}>{loading ? t("loadingDates") : todayStr}</span>
        </div>
        {error ? (
          <div
            role="alert"
            aria-labelledby={datesErrorTitleId}
            aria-describedby={datesErrorDetailId}
            className="space-y-2 rounded-[1rem] border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
          >
            <p id={datesErrorDetailId} className="font-medium">{error}</p>
            <p id={datesErrorTitleId} className="text-muted-foreground">{t("datesLoadFailed")}</p>
            {onRetryMonth ? (
              <Button
                type="button"
                title={t("retryLoad")}
                variant="outline"
                size="sm"
                className="h-8 rounded-lg bg-background/80 text-xs"
                onClick={() => onRetryMonth(year, month)}
              >
                {t("retryLoad")}
              </Button>
            ) : null}
          </div>
        ) : null}
      </div>

      <div
        ref={gridRef}
        role="grid"
        aria-busy={loading}
        aria-colcount={7}
        aria-rowcount={weeks.length + 1}
        className="grid grid-cols-7 gap-1.5"
      >
        <div role="row" className="contents">
          {weekdays.map((weekday: string) => (
            <div
              key={weekday}
              role="columnheader"
              className="pb-2 text-center text-[11px] font-medium tracking-[0.08em] text-muted-foreground/90"
            >
              {weekday}
            </div>
          ))}
        </div>

        {weeks.map((week, weekIndex) => (
          <div key={`week-${weekIndex}`} role="row" className="contents">
            {week.map((day, dayIndex) => {
              if (day === null) {
                return (
                  <div
                    key={`empty-${weekIndex}-${dayIndex}`}
                    role="gridcell"
                    className="h-11"
                  />
                );
              }
              const dateStr = formatDate(year, month, day);
              const hasDiary = dateSet.has(dateStr);
              const isSelected = selectedDate === dateStr;
              const isToday = dateStr === todayStr;

              return (
                <div key={dateStr} role="gridcell" className="h-11">
                  <button
                    type="button"
                    data-day={dateStr}
                    tabIndex={day === focusedDay ? 0 : -1}
                    onClick={() => {
                      setFocusedDate(dateStr);
                      onSelectDate(dateStr);
                    }}
                    onKeyDown={(e) => handleDayKeyDown(e, day)}
                    aria-pressed={isSelected}
                    aria-current={isToday ? "date" : undefined}
                    aria-label={dateStr}
                    className={cn(
                      "relative flex h-11 w-full cursor-pointer items-center justify-center rounded-[1rem] border border-transparent text-sm transition-all",
                      isSelected
                        ? "bg-primary text-primary-foreground"
                        : hasDiary
                          ? "bg-primary/8 text-foreground hover:bg-gold-soft/75"
                          : "text-foreground hover:bg-paper-muted/60",
                      isToday && !isSelected && "bg-paper-strong font-semibold",
                    )}
                  >
                    <span>{day}</span>
                    {hasDiary && !isSelected && (
                      <span className="absolute bottom-1.5 left-1/2 size-1.5 -translate-x-1/2 rounded-full bg-primary/75" />
                    )}
                  </button>
                </div>
              );
            })}
          </div>
        ))}
      </div>
    </section>
  );
}

interface DiaryEntryViewProps {
  entry: {
    entry_date: string;
    content: string;
    created_at: string;
  } | null;
  loading: boolean;
  error?: string | null;
  selectedDate: string | null;
}

export function DiaryEntryView({
  entry,
  loading,
  error,
  selectedDate,
}: DiaryEntryViewProps) {
  const entryErrorTitleId = useId();
  const entryErrorDetailId = useId();
  const t = useTranslations("diary");

  if (loading) {
    return (
      <section className="paper-note flex-1 overflow-hidden rounded-[1.75rem] p-6 shadow-none">
        <div className="paper-divider border-b border-paper-border/60 pb-4">
          <div className="flex items-center gap-2.5">
            <Skeleton className="h-9 w-9 rounded-[1rem]" />
            <Skeleton className="h-4 w-24" />
          </div>
        </div>
        <div className="space-y-3 pt-5">
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-3/4" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-5/6" />
        </div>
      </section>
    );
  }

  if (error) {
    return (
      <section className="paper-note flex flex-1 items-center justify-center rounded-[1.75rem] p-6 shadow-none">
        <div className="flex max-w-sm flex-col items-center justify-center gap-4 py-16 text-center">
          <div className="flex h-16 w-16 items-center justify-center rounded-[1.4rem] bg-destructive/10 text-destructive">
            <Sparkles className="size-7" />
          </div>
          <div
            role="alert"
            aria-labelledby={entryErrorTitleId}
            aria-describedby={entryErrorDetailId}
            className="space-y-1"
          >
            <p id={entryErrorDetailId} className="text-sm leading-7 text-destructive">{error}</p>
            <p id={entryErrorTitleId} className="text-xs leading-6 text-muted-foreground">{t("entryLoadFailed")}</p>
          </div>
        </div>
      </section>
    );
  }

  if (!selectedDate) {
    return (
      <section className="paper-note flex flex-1 items-center justify-center rounded-[1.75rem] p-6 shadow-none">
        <div className="flex max-w-sm flex-col items-center justify-center gap-4 py-16 text-center">
          <div className="flex h-16 w-16 items-center justify-center rounded-[1.4rem] bg-gold-soft/80 text-primary">
            <BookOpen className="size-7" />
          </div>
          <p className="text-sm leading-7 text-muted-foreground">{t("selectDate")}</p>
        </div>
      </section>
    );
  }

  if (!entry) {
    return (
      <section className="paper-note flex flex-1 items-center justify-center rounded-[1.75rem] p-6 shadow-none">
        <div className="flex max-w-sm flex-col items-center justify-center gap-4 py-16 text-center">
          <div className="flex h-16 w-16 items-center justify-center rounded-[1.4rem] bg-paper-muted text-muted-foreground">
            <BookOpen className="size-7" />
          </div>
          <p className="text-sm leading-7 text-muted-foreground">{t("noEntry", { date: selectedDate })}</p>
        </div>
      </section>
    );
  }

  return (
    <section className="paper-note flex-1 overflow-hidden rounded-[1.75rem] p-6 shadow-none">
      <div className="paper-divider border-b border-paper-border/60 pb-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-[1rem] bg-gold-soft/80 text-primary">
            <BookOpen className="size-4" />
          </div>
          <div>
            <h3 className="text-sm font-semibold tracking-[0.02em]">{entry.entry_date}</h3>
          </div>
        </div>
      </div>
      <div className="pt-5">
        <div className="whitespace-pre-wrap text-sm leading-8 text-foreground/90">{entry.content}</div>
      </div>
    </section>
  );
}
