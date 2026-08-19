"use client";

import { useMemo, type ReactNode } from "react";
import { useTranslations } from "next-intl";
import { CalendarDays, ChevronLeft, ChevronRight } from "lucide-react";

import { DiscoveryMobileTabs, type DiscoveryMode } from "@/components/social/discovery-subnav";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

interface DiscoveryHeaderProps {
  readonly mode: DiscoveryMode;
  readonly title: string;
  readonly description?: string;
  readonly actions?: ReactNode;
  readonly year?: number;
  readonly month?: number;
  readonly onMonthChange?: (year: number, month: number) => void;
}

export function DiscoveryHeader({
  mode,
  title,
  description,
  actions,
  year,
  month,
  onMonthChange,
}: DiscoveryHeaderProps) {
  const t = useTranslations("social");
  const yearOptions = useMemo(() => {
    const center = year ?? new Date().getFullYear();
    return Array.from({ length: 11 }, (_, index) => center - 5 + index);
  }, [year]);
  const hasMonthPicker = year !== undefined && month !== undefined && onMonthChange;

  const shiftMonth = (offset: number) => {
    if (!hasMonthPicker) return;
    const next = new Date(year, month - 1 + offset, 1);
    onMonthChange?.(next.getFullYear(), next.getMonth() + 1);
  };

  return (
    <header className="discovery-header sticky top-0 z-20 shrink-0 border-b shadow-none">
      <div className="mx-auto flex w-full max-w-[760px] flex-col gap-4 px-5 pb-4 pt-5 sm:px-8 lg:px-10 lg:pb-5 lg:pt-6">
        <div className="flex min-w-0 items-start justify-between gap-4">
          <div className="min-w-0">
            <h1 className="text-[28px] font-semibold leading-10 text-foreground lg:text-[30px]">{title}</h1>
            {description ? (
              <p className="mt-1 max-w-xl text-sm leading-6 text-muted-foreground">{description}</p>
            ) : null}
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            {hasMonthPicker ? (
              <>
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  className="hidden size-9 rounded-full sm:inline-flex"
                  onClick={() => shiftMonth(-1)}
                  aria-label={t("previousMonth")}
                  title={t("previousMonth")}
                >
                  <ChevronLeft aria-hidden="true" className="size-4" />
                </Button>
                <Popover>
                  <PopoverTrigger asChild>
                    <Button
                      type="button"
                      variant="ghost"
                      className="discovery-month-trigger h-9 rounded-full px-3 text-xs font-medium shadow-none"
                      aria-label={t("chooseMonth")}
                      title={t("chooseMonth")}
                    >
                      {t("yearMonth", { year, month })}
                      <CalendarDays aria-hidden="true" className="size-4" />
                    </Button>
                  </PopoverTrigger>
                  <PopoverContent align="end" className="w-64 rounded-lg p-4 shadow-md">
                    <p className="mb-3 text-sm font-medium">{t("chooseMonth")}</p>
                    <div className="grid grid-cols-2 gap-2">
                      <Select
                        value={String(year)}
                        onValueChange={(value) => onMonthChange?.(Number(value), month)}
                      >
                        <SelectTrigger aria-label={t("chooseYear")} className="w-full shadow-none">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {yearOptions.map((option) => (
                            <SelectItem key={option} value={String(option)}>{option}</SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                      <Select
                        value={String(month)}
                        onValueChange={(value) => onMonthChange?.(year, Number(value))}
                      >
                        <SelectTrigger aria-label={t("chooseMonthNumber")} className="w-full shadow-none">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {Array.from({ length: 12 }, (_, index) => index + 1).map((option) => (
                            <SelectItem key={option} value={String(option)}>{t("monthNumber", { month: option })}</SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                  </PopoverContent>
                </Popover>
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  className="hidden size-9 rounded-full sm:inline-flex"
                  onClick={() => shiftMonth(1)}
                  aria-label={t("nextMonth")}
                  title={t("nextMonth")}
                >
                  <ChevronRight aria-hidden="true" className="size-4" />
                </Button>
              </>
            ) : null}
            {actions}
          </div>
        </div>
        <DiscoveryMobileTabs activeMode={mode} />
      </div>
    </header>
  );
}
