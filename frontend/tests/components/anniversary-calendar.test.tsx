import { describe, expect, it, vi, beforeEach } from "vitest";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AnniversaryCalendar } from "@/components/anniversary-calendar";

const useCalendarMock = vi.hoisted(() => vi.fn());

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

vi.mock("@/hooks/use-calendar", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/hooks/use-calendar")>();
  return {
    ...actual,
    useCalendar: useCalendarMock,
  };
});

const calendarItem = {
  type: "anniversary" as const,
  code: "anniversary:evt-1",
  title: "相识纪念",
  date: toLocalDateString(new Date()),
  note: "第一次约会",
};

function toLocalDateString(date: Date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function renderCalendar(overrides: Partial<ReturnType<typeof baseCalendarState>> = {}) {
  const state = { ...baseCalendarState(), ...overrides };
  useCalendarMock.mockReturnValue(state);
  render(
    <AnniversaryCalendar
      characterId="char-1"
      festivalsEnabled={true}
      onFestivalsEnabledChange={vi.fn()}
    />,
  );
  return state;
}

function baseCalendarState() {
  const items = [calendarItem];
  return {
    items,
    loading: false,
    error: null,
    refreshMonth: vi.fn(),
    createAnniversary: vi.fn(),
    updateAnniversary: vi.fn(),
    deleteAnniversary: vi.fn(),
    anniversaries: items,
    festivals: [],
  };
}

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((promiseResolve, promiseReject) => {
    resolve = promiseResolve;
    reject = promiseReject;
  });
  return { promise, resolve, reject };
}

describe("AnniversaryCalendar", () => {
  beforeEach(() => {
    useCalendarMock.mockReset();
  });

  it("shows a retryable load failure without hiding visible items", async () => {
    const user = userEvent.setup();
    const refreshMonth = vi.fn();
    renderCalendar({
      error: "calendar backend offline",
      refreshMonth,
    });

    await waitFor(() => {
      expect(refreshMonth).toHaveBeenCalled();
    });
    refreshMonth.mockClear();

    expect(screen.getByRole("alert")).toHaveTextContent("calendar backend offline");
    expect(screen.getByRole("alert")).toHaveTextContent("itemsLoadFailed");
    expect(screen.getByText("相识纪念")).toBeInTheDocument();
    expect(screen.getByRole("switch", { name: "showFestivals" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "previousMonth" })).toHaveAttribute(
      "title",
      "previousMonth",
    );
    expect(screen.getByRole("button", { name: "nextMonth" })).toHaveAttribute(
      "title",
      "nextMonth",
    );

    await user.click(screen.getByRole("button", { name: "retryLoad" }));

    expect(refreshMonth).toHaveBeenCalledTimes(1);
  });

  it("keeps the anniversary dialog open and shows concrete save failures", async () => {
    const user = userEvent.setup();
    const createAnniversary = vi.fn().mockRejectedValueOnce(new Error("title is locked"));
    renderCalendar({
      items: [],
      anniversaries: [],
      createAnniversary,
    });

    await user.click(screen.getByRole("button", { name: "addAnniversary" }));
    expect(screen.getByLabelText("anniversaryDate")).toBeInTheDocument();
    await user.type(screen.getByRole("textbox", { name: "anniversaryTitle" }), "相识纪念");
    await user.type(screen.getByRole("textbox", { name: "anniversaryNote" }), "第一次约会");
    await user.click(screen.getByRole("button", { name: "save" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("title is locked");
    });
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("clears pending save state on character change and ignores the previous failure", async () => {
    const user = userEvent.setup();
    const pendingCreate = createDeferred<void>();
    const createAnniversary = vi.fn().mockReturnValueOnce(pendingCreate.promise);
    const nextCreateAnniversary = vi.fn();
    const refreshMonth = vi.fn();

    useCalendarMock.mockReturnValue({
      ...baseCalendarState(),
      items: [],
      anniversaries: [],
      createAnniversary,
      refreshMonth,
    });

    const { rerender } = render(
      <AnniversaryCalendar
        characterId="char-1"
        festivalsEnabled={true}
        onFestivalsEnabledChange={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "addAnniversary" }));
    await user.type(screen.getByRole("textbox", { name: "anniversaryTitle" }), "旧角色纪念日");
    await user.click(screen.getByRole("button", { name: "save" }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "saving" })).toBeDisabled();
    });

    useCalendarMock.mockReturnValue({
      ...baseCalendarState(),
      items: [],
      anniversaries: [],
      createAnniversary: nextCreateAnniversary,
      refreshMonth,
    });

    rerender(
      <AnniversaryCalendar
        characterId="char-2"
        festivalsEnabled={true}
        onFestivalsEnabledChange={vi.fn()}
      />,
    );

    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: "addAnniversary" }));
    await user.type(screen.getByRole("textbox", { name: "anniversaryTitle" }), "新角色纪念日");
    expect(screen.getByRole("button", { name: "save" })).not.toBeDisabled();

    await act(async () => {
      pendingCreate.reject(new Error("old anniversary save failed"));
      await expect(pendingCreate.promise).rejects.toThrow("old anniversary save failed");
    });

    expect(screen.queryByText("old anniversary save failed")).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(nextCreateAnniversary).not.toHaveBeenCalled();
  });
});
