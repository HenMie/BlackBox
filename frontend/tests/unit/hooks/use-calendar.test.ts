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

  it("loadFestivalPreferences 拉取节日偏好", async () => {
    server.use(
      http.get("/api/v1/calendar/:characterId/festivals/preferences", () => {
        return HttpResponse.json({
          items: [
            {
              festival_code: "new_year",
              enabled: true,
              title_override: null,
              note: null,
            },
            {
              festival_code: "valentines_day",
              enabled: false,
              title_override: "二人世界日",
              note: "仅私人提醒",
            },
          ],
        });
      }),
    );

    const { result } = renderHook(() => useCalendar(CHARACTER_ID));

    await act(async () => {
      await result.current.loadFestivalPreferences();
    });

    expect(result.current.preferences).toHaveLength(2);
    expect(result.current.preferences[1].festival_code).toBe("valentines_day");
    expect(result.current.preferences[1].enabled).toBe(false);
  });

  it("setFestivalEnabled 更新本地偏好状态", async () => {
    server.use(
      http.get("/api/v1/calendar/:characterId/festivals/preferences", () => {
        return HttpResponse.json({
          items: [
            {
              festival_code: "new_year",
              enabled: true,
              title_override: null,
              note: null,
            },
          ],
        });
      }),
      http.patch("/api/v1/calendar/:characterId/festivals/preferences/:festivalCode", ({ params }) => {
        return HttpResponse.json({
          festival_code: params.festivalCode,
          enabled: false,
          title_override: null,
          note: null,
        });
      }),
    );

    const { result } = renderHook(() => useCalendar(CHARACTER_ID));

    await act(async () => {
      await result.current.loadFestivalPreferences();
    });

    await act(async () => {
      const updated = await result.current.setFestivalEnabled("new_year", false);
      expect(updated?.enabled).toBe(false);
    });

    expect(result.current.preferences[0].festival_code).toBe("new_year");
    expect(result.current.preferences[0].enabled).toBe(false);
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
    expect(result.current.error).toBe("Failed to load calendar");
  });

  it("characterId 为空时的行为符合预期", async () => {
    const { result } = renderHook(() => useCalendar(null));

    await act(async () => {
      await result.current.refreshMonth(2026, 3);
      await result.current.loadFestivalPreferences();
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
    expect(result.current.preferences).toEqual([]);
    expect(result.current.loading).toBe(false);
  });
});
