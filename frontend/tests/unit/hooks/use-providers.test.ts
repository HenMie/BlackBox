import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { useCredentials, useModelProfiles, type ModelProfile } from "@/hooks/use-providers";
import { server } from "../../mocks/server";
import { runSessionResets } from "@/lib/session-reset";

const modelProfile: ModelProfile = {
  id: "profile-1",
  task_type: "main_chat",
  assignment_mode: "custom",
  provider: "openai",
  model: "gpt-4o-mini",
  config: null,
  effective_preset_id: "preset-1",
  effective_preset_name: "Chat preset",
  admin_preset_id: null,
  admin_preset_name: null,
  is_admin_default_configured: true,
  is_legacy_custom_config: false,
  warning: null,
  created_at: "2026-02-12T00:00:00Z",
  updated_at: "2026-02-12T00:00:00Z",
};

describe("useCredentials", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("fetches credentials list on mount", async () => {
    const { result } = renderHook(() => useCredentials());

    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.credentials).toHaveLength(1);
    expect(result.current.credentials[0].provider).toBe("openai");
    expect(result.current.credentials[0].key_hint).toBe("sk-...abc");
    expect(result.current.credentials[0].is_valid).toBe(true);
  });

  it("starts with loading true", () => {
    const { result } = renderHook(() => useCredentials());
    expect(result.current.loading).toBe(true);
  });

  it("refresh reloads credentials", async () => {
    const { result } = renderHook(() => useCredentials());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    await act(async () => {
      await result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.credentials).toHaveLength(1);
  });

  it("returns credential with expected shape", async () => {
    const { result } = renderHook(() => useCredentials());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    const cred = result.current.credentials[0];
    expect(cred).toHaveProperty("id");
    expect(cred).toHaveProperty("provider");
    expect(cred).toHaveProperty("key_hint");
    expect(cred).toHaveProperty("is_valid");
    expect(cred).toHaveProperty("created_at");
    expect(cred).toHaveProperty("updated_at");
  });

  it("keeps the concrete API error when credentials fail to load", async () => {
    server.use(
      http.get("/api/v1/providers/credentials", () =>
        HttpResponse.json(
          { detail: "credential vault unavailable" },
          { status: 503 },
        ),
      ),
    );
    const { result } = renderHook(() => useCredentials());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.credentials).toEqual([]);
    expect(result.current.error).toBe("credential vault unavailable");
  });

  it("keeps existing credentials visible when refresh fails", async () => {
    const { result } = renderHook(() => useCredentials());

    await waitFor(() => {
      expect(result.current.credentials).toHaveLength(1);
    });

    server.use(
      http.get("/api/v1/providers/credentials", () =>
        HttpResponse.json(
          { detail: "credential refresh failed" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.credentials[0]?.provider).toBe("openai");
    expect(result.current.error).toBe("credential refresh failed");
  });

  it("clears old credentials and reloads them for the current session", async () => {
    const { result } = renderHook(() => useCredentials());
    await waitFor(() => expect(result.current.credentials).toHaveLength(1));
    const previousCredential = result.current.credentials[0];

    let releaseCurrentRequest!: () => void;
    const currentRequest = new Promise<void>((resolve) => {
      releaseCurrentRequest = resolve;
    });
    server.use(
      http.get("/api/v1/providers/credentials", async () => {
        await currentRequest;
        return HttpResponse.json([{
          ...previousCredential,
          id: "current-account-credential",
        }]);
      }),
    );

    act(() => runSessionResets());
    expect(result.current.credentials).toEqual([]);
    expect(result.current.loading).toBe(true);

    await act(async () => {
      releaseCurrentRequest();
      await currentRequest;
    });
    await waitFor(() => {
      expect(result.current.credentials[0]?.id).toBe("current-account-credential");
      expect(result.current.loading).toBe(false);
    });
  });

  it("clears credentials without reloading after logout", async () => {
    const { result } = renderHook(() => useCredentials());
    await waitFor(() => expect(result.current.credentials).toHaveLength(1));

    localStorage.removeItem("blackbox_access_token");
    act(() => runSessionResets());

    expect(result.current.credentials).toEqual([]);
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBe("");
  });
});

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
