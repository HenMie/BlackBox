import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { useUserProfiles } from "@/hooks/use-user-profiles";

describe("useUserProfiles", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("fetches profiles on mount", async () => {
    const { result } = renderHook(() => useUserProfiles());

    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.profiles).toHaveLength(1);
    expect(result.current.profiles[0].name).toBe("默认人设");
    expect(result.current.error).toBeNull();
  });

  it("starts with loading true and transitions to false", async () => {
    const { result } = renderHook(() => useUserProfiles());

    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });
  });

  it("returns profile data matching mock shape", async () => {
    const { result } = renderHook(() => useUserProfiles());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    const profile = result.current.profiles[0];
    expect(profile.id).toBe("00000000-0000-0000-0000-000000000020");
    expect(profile.name).toBe("默认人设");
    expect(profile.username).toBe("TestUser");
    expect(profile.is_default).toBe(true);
  });

  it("refresh reloads profiles", async () => {
    const { result } = renderHook(() => useUserProfiles());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    await act(async () => {
      await result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.profiles).toHaveLength(1);
  });

  it("create adds a profile", async () => {
    const { result } = renderHook(() => useUserProfiles());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    await act(async () => {
      await result.current.create({ name: "新人设", username: "新用户" });
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.error).toBeNull();
    expect(result.current.profiles).toHaveLength(1);
  });
});
