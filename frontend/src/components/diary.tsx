"use client";

import { useEffect, useState, useMemo, useCallback } from "react";
import { useTranslations } from "next-intl";
import { ChevronLeft, ChevronRight, BookOpen } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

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
  const today = new Date();
  const [year, setYear] = useState(today.getFullYear());
  const [month, setMonth] = useState(today.getMonth() + 1);
  const t = useTranslations("diary");
  const weekdays = t.raw("weekdays") as string[];

  const dateSet = useMemo(() => new Set(diaryDates), [diaryDates]);

  const daysInMonth = getDaysInMonth(year, month);
  const firstDay = getFirstDayOfWeek(year, month);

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
    <Card>
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <Button variant="ghost" size="icon-sm" onClick={prevMonth}>
            <ChevronLeft className="size-4" />
          </Button>
          <CardTitle className="text-base">
            {t("yearMonth", { year, month })}
          </CardTitle>
          <Button variant="ghost" size="icon-sm" onClick={nextMonth}>
            <ChevronRight className="size-4" />
          </Button>
        </div>
      </CardHeader>
      <CardContent className="px-4">
        <div className="grid grid-cols-7 gap-1 text-center text-xs text-muted-foreground mb-1">
          {weekdays.map((w: string) => (
            <div key={w} className="py-1">
              {w}
            </div>
          ))}
        </div>
        <div className="grid grid-cols-7 gap-1">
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
                onClick={() => onSelectDate(dateStr)}
                className={cn(
                  "relative flex h-8 w-full items-center justify-center rounded-md text-sm transition-colors",
                  isSelected
                    ? "bg-primary text-primary-foreground"
                    : hasDiary
                      ? "bg-primary/10 text-primary hover:bg-primary/20"
                      : "hover:bg-accent",
                  isToday && !isSelected && "font-bold"
                )}
              >
                {day}
                {hasDiary && !isSelected && (
                  <span className="absolute bottom-0.5 left-1/2 -translate-x-1/2 size-1 rounded-full bg-primary" />
                )}
              </button>
            );
          })}
        </div>
      </CardContent>
    </Card>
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
  const tc = useTranslations("common");

  if (loading) {
    return (
      <Card className="flex-1">
        <CardContent className="flex items-center justify-center py-20">
          <p className="text-muted-foreground">{tc("loading")}</p>
        </CardContent>
      </Card>
    );
  }

  if (!selectedDate) {
    return (
      <Card className="flex-1">
        <CardContent className="flex flex-col items-center justify-center py-20 gap-3">
          <BookOpen className="size-10 text-muted-foreground/50" />
          <p className="text-muted-foreground">{t("selectDate")}</p>
        </CardContent>
      </Card>
    );
  }

  if (!entry) {
    return (
      <Card className="flex-1">
        <CardContent className="flex flex-col items-center justify-center py-20 gap-3">
          <BookOpen className="size-10 text-muted-foreground/50" />
          <p className="text-muted-foreground">
            {t("noEntry", { date: selectedDate })}
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className="flex-1">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <BookOpen className="size-5" />
          {entry.entry_date}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="whitespace-pre-wrap leading-relaxed text-sm">
          {entry.content}
        </div>
      </CardContent>
    </Card>
  );
}
