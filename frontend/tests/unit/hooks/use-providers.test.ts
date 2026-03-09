import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { useCredentials } from "@/hooks/use-providers";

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
});
