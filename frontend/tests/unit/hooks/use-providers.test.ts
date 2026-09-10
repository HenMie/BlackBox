import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { useModelProfiles, type ModelProfile } from "@/hooks/use-providers";
import { server } from "../../mocks/server";
import { runSessionResets } from "@/lib/session-reset";

const modelProfile: ModelProfile = {
  id: "profile-1",
  task_type: "main_chat",
  assignment_mode: "custom",
  provider: "openai",
  model: "gpt-5.6-terra",
  effective_preset_id: "preset-1",
  effective_preset_name: "Chat preset",
  admin_preset_id: null,
  admin_preset_name: null,
  is_admin_default_configured: true,
  warning: null,
  created_at: "2026-02-12T00:00:00Z",
  updated_at: "2026-02-12T00:00:00Z",
};

describe("useModelProfiles", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("keeps the concrete API error when model profiles fail to load", async () => {
    server.use(
      http.get("/api/v1/settings/models", () =>
        HttpResponse.json(
          { detail: "model routes unavailable" },
          { status: 503 },
        ),
      ),
    );
    const { result } = renderHook(() => useModelProfiles());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.profiles).toEqual([]);
    expect(result.current.error).toBe("model routes unavailable");
  });

  it("keeps existing model profiles visible when refresh fails", async () => {
    server.use(
      http.get("/api/v1/settings/models", () => HttpResponse.json([modelProfile])),
    );
    const { result } = renderHook(() => useModelProfiles());

    await waitFor(() => {
      expect(result.current.profiles).toHaveLength(1);
    });

    server.use(
      http.get("/api/v1/settings/models", () =>
        HttpResponse.json(
          { detail: "model route refresh failed" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.profiles[0]?.task_type).toBe("main_chat");
    expect(result.current.error).toBe("model route refresh failed");
  });

  it("clears old model routes and reloads them for the current session", async () => {
    server.use(
      http.get("/api/v1/settings/models", () => HttpResponse.json([modelProfile])),
    );
    const { result } = renderHook(() => useModelProfiles());
    await waitFor(() => expect(result.current.profiles).toHaveLength(1));

    let releaseCurrentRequest!: () => void;
    const currentRequest = new Promise<void>((resolve) => {
      releaseCurrentRequest = resolve;
    });
    server.use(
      http.get("/api/v1/settings/models", async () => {
        await currentRequest;
        return HttpResponse.json([{
          ...modelProfile,
          id: "current-account-profile",
        }]);
      }),
    );

    act(() => runSessionResets());
    expect(result.current.profiles).toEqual([]);
    expect(result.current.loading).toBe(true);

    await act(async () => {
      releaseCurrentRequest();
      await currentRequest;
    });
    await waitFor(() => {
      expect(result.current.profiles[0]?.id).toBe("current-account-profile");
      expect(result.current.loading).toBe(false);
    });
  });

  it("clears model routes without reloading after logout", async () => {
    server.use(
      http.get("/api/v1/settings/models", () => HttpResponse.json([modelProfile])),
    );
    const { result } = renderHook(() => useModelProfiles());
    await waitFor(() => expect(result.current.profiles).toHaveLength(1));

    localStorage.removeItem("blackbox_access_token");
    act(() => runSessionResets());

    expect(result.current.profiles).toEqual([]);
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBe("");
  });
});
