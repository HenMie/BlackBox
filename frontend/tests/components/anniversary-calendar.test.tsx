import { describe, expect, it, vi, beforeEach } from "vitest";
import { act, render, screen, waitFor, within } from "@testing-library/react";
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

const festivalItem = {
  type: "festival" as const,
  code: "festival:mid-autumn",
  title: "中秋节",
  date: toLocalDateString(new Date()),
  note: "传统节日",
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

    const loadAlert = screen.getByRole("alert", { name: "itemsLoadFailed" });
    const loadDetail = screen.getByText("calendar backend offline");

    expect(loadAlert).toHaveAttribute("aria-describedby", loadDetail.id);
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

    const retryButton = screen.getByRole("button", { name: "retryLoad" });
    expect(retryButton).toHaveAttribute("title", "retryLoad");

    await user.click(retryButton);

    expect(refreshMonth).toHaveBeenCalledTimes(1);
  });

  it("renders festivals as read-only entries while anniversaries remain editable", async () => {
    const user = userEvent.setup();
    renderCalendar({
      items: [calendarItem, festivalItem],
      festivals: [festivalItem],
    });

    expect(screen.getByRole("article", { name: "中秋节" })).toHaveTextContent("传统节日");
    expect(screen.queryByRole("button", { name: /中秋节/ })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /相识纪念/ }));
    expect(screen.getByRole("dialog", { name: "editAnniversary" })).toBeInTheDocument();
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
      expect(
        within(screen.getByRole("dialog")).getByRole("alert", { name: "saveFailed" }),
      ).toHaveTextContent("title is locked");
    });

    const dialog = screen.getByRole("dialog");
    const alert = within(dialog).getByRole("alert", { name: "saveFailed" });
    const detail = within(dialog).getByText("title is locked");

    expect(alert).toHaveAttribute("aria-describedby", detail.id);
  });

  it("locks the anniversary dialog while a save is pending", async () => {
    const user = userEvent.setup();
    const pendingCreate = createDeferred<void>();
    const createAnniversary = vi.fn().mockReturnValueOnce(pendingCreate.promise);
    renderCalendar({
      items: [],
      anniversaries: [],
      createAnniversary,
    });

    await user.click(screen.getByRole("button", { name: "addAnniversary" }));
    await user.type(screen.getByRole("textbox", { name: "anniversaryTitle" }), "相识纪念");
    await user.click(screen.getByRole("button", { name: "save" }));

    const dialog = screen.getByRole("dialog");
    const savingButton = within(dialog).getByRole("button", { name: "saving" });
    expect(savingButton).toBeDisabled();
    expect(savingButton).toHaveAttribute("aria-busy", "true");
    expect(savingButton).toHaveAttribute("title", "saving");
    expect(within(dialog).getByRole("button", { name: "cancel" })).toBeDisabled();
    expect(within(dialog).queryByRole("button", { name: "close" })).not.toBeInTheDocument();

    await user.keyboard("{Escape}");

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(createAnniversary).toHaveBeenCalledTimes(1);
  });

  it("keeps the anniversary dialog open and names concrete delete failures", async () => {
    const user = userEvent.setup();
    const deleteAnniversary = vi.fn().mockRejectedValueOnce(new Error("delete is locked"));
    renderCalendar({ deleteAnniversary });

    await user.click(screen.getByRole("button", { name: /相识纪念/ }));
    await user.click(screen.getByRole("button", { name: "deleteAnniversary" }));

    await waitFor(() => {
      expect(
        within(screen.getByRole("dialog")).getByRole("alert", { name: "deleteFailed" }),
      ).toHaveTextContent("delete is locked");
    });

    const dialog = screen.getByRole("dialog");
    const alert = within(dialog).getByRole("alert", { name: "deleteFailed" });
    const detail = within(dialog).getByText("delete is locked");

    expect(alert).toHaveAttribute("aria-describedby", detail.id);
    expect(deleteAnniversary).toHaveBeenCalledWith("evt-1");
  });

  it("names and locks the anniversary dialog while deletion is pending", async () => {
    const user = userEvent.setup();
    const pendingDelete = createDeferred<void>();
    const deleteAnniversary = vi.fn().mockReturnValueOnce(pendingDelete.promise);
    renderCalendar({ deleteAnniversary });

    await user.click(screen.getByRole("button", { name: /相识纪念/ }));
    await user.click(screen.getByRole("button", { name: "deleteAnniversary" }));

    const dialog = screen.getByRole("dialog");
    const deletingButton = within(dialog).getByRole("button", { name: "deleting" });
    expect(deletingButton).toBeDisabled();
    expect(deletingButton).toHaveAttribute("aria-busy", "true");
    expect(deletingButton).toHaveAttribute("title", "deleting");
    expect(within(dialog).getByRole("button", { name: "cancel" })).toBeDisabled();
    expect(within(dialog).queryByRole("button", { name: "close" })).not.toBeInTheDocument();

    await user.keyboard("{Escape}");

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(deleteAnniversary).toHaveBeenCalledWith("evt-1");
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
