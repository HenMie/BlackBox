import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { server } from "../../mocks/server";
import { useCalendar } from "@/hooks/use-calendar";

const CHARACTER_ID = "00000000-0000-0000-0000-000000000002";

describe("useCalendar", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("refreshMonth 拉取月视图并更新派生数据", async () => {
    server.use(
      http.get("/api/v1/calendar/:characterId", ({ request }) => {
        const url = new URL(request.url);
        const year = Number(url.searchParams.get("year"));
        const month = Number(url.searchParams.get("month"));

        return HttpResponse.json({
          year,
          month,
          items: [
            {
              type: "festival",
              code: "new_year",
              title: "元旦",
              date: "2026-01-01",
              note: null,
              is_lunar: false,
            },
            {
              type: "anniversary",
              code: "anniversary:evt-1",
              title: "相识纪念",
              date: "2026-01-03",
              note: "第一次约会",
            },
          ],
        });
      }),
    );

    const { result } = renderHook(() => useCalendar(CHARACTER_ID));

    await act(async () => {
      await result.current.refreshMonth(2026, 1);
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.error).toBeNull();
    expect(result.current.items).toHaveLength(2);
    expect(result.current.festivals).toHaveLength(1);
    expect(result.current.anniversaries).toHaveLength(1);
    expect(result.current.anniversaries[0].title).toBe("相识纪念");
  });

  it("refreshMonth 失败时写入错误信息", async () => {
    server.use(
      http.get("/api/v1/calendar/:characterId", () => {
        return HttpResponse.json({ detail: "calendar boom" }, { status: 500 });
      }),
    );

    const { result } = renderHook(() => useCalendar(CHARACTER_ID));

    await act(async () => {
      await result.current.refreshMonth(2026, 2);
    });

    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBe("calendar boom");
  });

  it("refreshMonth 失败时保留已经可见的日历事项", async () => {
    server.use(
      http.get("/api/v1/calendar/:characterId", ({ request }) => {
        const url = new URL(request.url);
        const month = Number(url.searchParams.get("month"));
        if (month === 2) {
          return HttpResponse.json(
            { detail: "calendar refresh unavailable" },
            { status: 503 },
          );
        }
        return HttpResponse.json({
          year: 2026,
          month,
          items: [
            {
              type: "anniversary",
              code: "anniversary:evt-1",
              title: "相识纪念",
              date: "2026-01-03",
              note: "第一次约会",
            },
          ],
        });
      }),
    );

    const { result } = renderHook(() => useCalendar(CHARACTER_ID));

    await act(async () => {
      await result.current.refreshMonth(2026, 1);
    });

    await act(async () => {
      await result.current.refreshMonth(2026, 2);
    });

    expect(result.current.items[0]?.title).toBe("相识纪念");
    expect(result.current.error).toBe("calendar refresh unavailable");
  });

  it("characterId 变化时清理旧事项和错误", async () => {
    server.use(
      http.get("/api/v1/calendar/:characterId", ({ request }) => {
        const url = new URL(request.url);
        const month = Number(url.searchParams.get("month"));
        if (month === 2) {
          return HttpResponse.json(
            { detail: "calendar refresh unavailable" },
            { status: 503 },
          );
        }
        return HttpResponse.json({
          year: 2026,
          month,
          items: [
            {
              type: "anniversary",
              code: "anniversary:evt-1",
              title: "相识纪念",
              date: "2026-01-03",
              note: "第一次约会",
            },
          ],
        });
      }),
    );

    const { result, rerender } = renderHook(
      ({ characterId }: { characterId: string | null }) => useCalendar(characterId),
      { initialProps: { characterId: CHARACTER_ID } },
    );

    await act(async () => {
      await result.current.refreshMonth(2026, 1);
    });

    await act(async () => {
      await result.current.refreshMonth(2026, 2);
    });

    expect(result.current.items[0]?.title).toBe("相识纪念");
    expect(result.current.error).toBe("calendar refresh unavailable");

    rerender({ characterId: "00000000-0000-0000-0000-000000000003" });

    await waitFor(() => {
      expect(result.current.items).toEqual([]);
    });
    expect(result.current.anniversaries).toEqual([]);
    expect(result.current.festivals).toEqual([]);
    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(false);
  });

  it("忽略上一个角色的延迟月视图响应", async () => {
    let releaseResponse!: () => void;
    let markRequestStarted!: () => void;
    const requestStarted = new Promise<void>((resolve) => {
      markRequestStarted = resolve;
    });

    server.use(
      http.get("/api/v1/calendar/:characterId", async () => {
        markRequestStarted();
        await new Promise<void>((resolve) => {
          releaseResponse = resolve;
        });
        return HttpResponse.json({
          year: 2026,
          month: 1,
          items: [
            {
              type: "anniversary",
              code: "anniversary:late",
              title: "延迟纪念日",
              date: "2026-01-09",
              note: null,
            },
          ],
        });
      }),
    );

    const { result, rerender } = renderHook(
      ({ characterId }: { characterId: string | null }) => useCalendar(characterId),
      { initialProps: { characterId: CHARACTER_ID } },
    );

    let refreshPromise!: Promise<void>;
    await act(async () => {
      refreshPromise = result.current.refreshMonth(2026, 1);
      await requestStarted;
    });

    act(() => {
      rerender({ characterId: "00000000-0000-0000-0000-000000000003" });
    });

    await act(async () => {
      releaseResponse();
      await refreshPromise;
    });

    expect(result.current.items).toEqual([]);
    expect(result.current.anniversaries).toEqual([]);
    expect(result.current.festivals).toEqual([]);
    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(false);
  });

  it("characterId 为空时的行为符合预期", async () => {
    const { result } = renderHook(() => useCalendar(null));

    await act(async () => {
      await result.current.refreshMonth(2026, 3);
      await result.current.deleteAnniversary("evt-1");
    });

    await expect(result.current.createAnniversary({
      title: "纪念",
      date: "2026-03-01",
    })).rejects.toThrow("character_id missing");

    await expect(result.current.updateAnniversary("evt-1", {
      title: "更新",
    })).rejects.toThrow("character_id missing");

    expect(result.current.items).toEqual([]);
    expect(result.current.loading).toBe(false);
  });
});
