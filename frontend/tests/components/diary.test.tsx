import { describe, it, expect, vi, beforeAll, afterAll } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

// Override next-intl mock for DiaryCalendar since it uses t.raw("weekdays")
// which must return an array.
vi.mock("next-intl", () => ({
  useTranslations: () => {
    const t = (key: string) => key;
    t.rich = (key: string) => key;
    t.raw = (key: string) => {
      if (key === "weekdays") return ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
      return key;
    };
    return t;
  },
  useLocale: () => "zh-CN",
  useFormatter: () => ({
    dateTime: (d: Date) => d.toISOString(),
    number: (n: number) => String(n),
  }),
}));

import { DiaryCalendar, DiaryEntryView } from "@/components/diary";

describe("DiaryCalendar", () => {
  // Pin Date.now to Feb 15, 2026 so the calendar renders February
  const FAKE_NOW = new Date(2026, 1, 15).getTime();
  let realDateNow: typeof Date.now;
  beforeAll(() => {
    realDateNow = Date.now;
    Date.now = () => FAKE_NOW;
    // Override Date constructor for `new Date()` (no-arg) calls
    const OrigDate = globalThis.Date;
    const FakeDate = function (...args: unknown[]) {
      if (args.length === 0) {
        return new OrigDate(FAKE_NOW);
      }
      // @ts-expect-error - spread into Date constructor
      return new OrigDate(...args);
    } as unknown as DateConstructor;
    FakeDate.now = () => FAKE_NOW;
    FakeDate.parse = OrigDate.parse;
    FakeDate.UTC = OrigDate.UTC;
    FakeDate.prototype = OrigDate.prototype;
    globalThis.Date = FakeDate;
  });
  afterAll(() => {
    Date.now = realDateNow;
    // Restore is handled by vitest teardown
  });

  const defaultProps = {
    diaryDates: ["2026-02-05", "2026-02-10"],
    selectedDate: null,
    onSelectDate: vi.fn(),
    onMonthChange: vi.fn(),
  };

  it("renders month header with year and month", () => {
    render(<DiaryCalendar {...defaultProps} />);

    // useTranslations mock returns the key, so t("yearMonth", { year, month }) => "yearMonth"
    expect(screen.getByText("yearMonth")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "previousMonth" })).toHaveAttribute(
      "title",
      "previousMonth",
    );
    expect(screen.getByRole("button", { name: "nextMonth" })).toHaveAttribute(
      "title",
      "nextMonth",
    );
  });

  it("highlights dates with diary entries", () => {
    render(<DiaryCalendar {...defaultProps} />);

    // Day buttons now use aria-label={dateStr} (full date string)
    const day5Button = screen.getByRole("button", { name: "2026-02-05" });
    expect(day5Button).toBeInTheDocument();
    // The button for a date with an entry should have special styling
    expect(day5Button.className).toContain("bg-primary");

    // Day 15 should not have diary styling
    const day15Button = screen.getByRole("button", { name: "2026-02-15" });
    expect(day15Button).toBeInTheDocument();
    expect(day15Button.className).not.toContain("bg-primary/10");
  });

  it("calls onSelectDate when date clicked", async () => {
    const user = userEvent.setup();
    const onSelectDate = vi.fn();
    render(<DiaryCalendar {...defaultProps} onSelectDate={onSelectDate} />);

    const day10Button = screen.getByRole("button", { name: "2026-02-10" });
    await user.click(day10Button);

    expect(onSelectDate).toHaveBeenCalledWith("2026-02-10");
  });

  it("moves keyboard focus across month boundaries", async () => {
    const user = userEvent.setup();
    const onMonthChange = vi.fn();
    render(<DiaryCalendar {...defaultProps} onMonthChange={onMonthChange} />);

    const februaryLastDay = screen.getByRole("button", { name: "2026-02-28" });
    februaryLastDay.focus();
    await user.keyboard("{ArrowRight}");

    const marchFirstDay = await screen.findByRole("button", { name: "2026-03-01" });
    await waitFor(() => expect(marchFirstDay).toHaveFocus());
    expect(marchFirstDay).toHaveAttribute("tabindex", "0");
    expect(onMonthChange).toHaveBeenCalledWith(2026, 3);

    await user.keyboard("{ArrowLeft}");

    const restoredFebruaryLastDay = await screen.findByRole("button", {
      name: "2026-02-28",
    });
    await waitFor(() => expect(restoredFebruaryLastDay).toHaveFocus());
    expect(restoredFebruaryLastDay).toHaveAttribute("tabindex", "0");
    expect(onMonthChange).toHaveBeenCalledWith(2026, 2);
  });

  it("exposes a complete ARIA grid hierarchy", () => {
    render(<DiaryCalendar {...defaultProps} />);

    const grid = screen.getByRole("grid");
    expect(within(grid).getAllByRole("columnheader")).toHaveLength(7);
    expect(within(grid).getAllByRole("row")).toHaveLength(5);
    expect(within(grid).getAllByRole("gridcell")).toHaveLength(28);
    expect(
      screen.getByRole("button", { name: "2026-02-15" }).closest('[role="gridcell"]'),
    ).not.toBeNull();
  });

  it("shows a retryable month-load error without hiding existing diary dates", async () => {
    const user = userEvent.setup();
    const onRetryMonth = vi.fn();

    render(
      <DiaryCalendar
        {...defaultProps}
        error="diary date index offline"
        onRetryMonth={onRetryMonth}
      />,
    );

    const alert = screen.getByRole("alert", { name: "datesLoadFailed" });
    const detail = screen.getByText("diary date index offline");
    const retryButton = screen.getByRole("button", { name: "retryLoad" });

    expect(alert).toHaveAttribute("aria-describedby", detail.id);
    expect(screen.getByRole("button", { name: "2026-02-05" })).toBeInTheDocument();
    expect(retryButton).toHaveAttribute("title", "retryLoad");

    await user.click(retryButton);

    expect(onRetryMonth).toHaveBeenCalledWith(2026, 2);
  });
});

describe("DiaryEntryView", () => {
  it("shows loading skeleton when loading", () => {
    render(
      <DiaryEntryView entry={null} loading={true} selectedDate="2026-02-10" />,
    );

    // Loading state renders Skeleton placeholders instead of text
    const skeletons = document.querySelectorAll("[data-slot='skeleton']");
    expect(skeletons.length).toBeGreaterThanOrEqual(1);
  });

  it("shows entry content when loaded", () => {
    const entry = {
      entry_date: "2026-02-10",
      content: "Today was a productive day.",
      created_at: "2026-02-10T23:00:00Z",
    };

    render(
      <DiaryEntryView entry={entry} loading={false} selectedDate="2026-02-10" />,
    );

    expect(screen.getByText("2026-02-10")).toBeInTheDocument();
    expect(screen.getByText("Today was a productive day.")).toBeInTheDocument();
  });

  it("shows explicit error when diary loading fails", () => {
    render(
      <DiaryEntryView entry={null} loading={false} error="Failed to load diary entry" selectedDate="2026-02-15" />,
    );

    const alert = screen.getByRole("alert", { name: "entryLoadFailed" });
    const detail = screen.getByText("Failed to load diary entry");

    expect(alert).toHaveAttribute("aria-describedby", detail.id);
  });

  it("shows placeholder when no entry and no date selected", () => {
    render(
      <DiaryEntryView entry={null} loading={false} selectedDate={null} />,
    );

    // t("selectDate") => "selectDate"
    expect(screen.getByText("selectDate")).toBeInTheDocument();
  });

  it("shows no-entry message when date selected but no entry", () => {
    render(
      <DiaryEntryView entry={null} loading={false} selectedDate="2026-02-15" />,
    );

    // t("noEntry", { date: "2026-02-15" }) => "noEntry"
    expect(screen.getByText("noEntry")).toBeInTheDocument();
  });
});
