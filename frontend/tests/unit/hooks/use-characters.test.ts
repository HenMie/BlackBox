import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { useCharacters, invalidateCharacterCache } from "@/hooks/use-characters";

describe("useCharacters", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
    invalidateCharacterCache();
  });

  it("fetches characters on mount", async () => {
    const { result } = renderHook(() => useCharacters());

    // Initially loading
    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.characters).toHaveLength(1);
    expect(result.current.characters[0].name).toBe("Test Character");
    expect(result.current.error).toBeNull();
  });

  it("starts with loading true and transitions to false", async () => {
    const { result } = renderHook(() => useCharacters());

    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });
  });

  it("returns character data matching mock shape", async () => {
    const { result } = renderHook(() => useCharacters());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    const char = result.current.characters[0];
    expect(char.id).toBe("00000000-0000-0000-0000-000000000002");
    expect(char.persona).toBe("A helpful assistant");
    expect(char.is_default).toBe(false);
    expect(char.memory_recall_enabled).toBe(true);
    expect(char.memory_recall_visible_in_chat).toBe(true);
    expect(char.memory_write_visible_in_chat).toBe(true);
  });

  it("refresh reloads characters", async () => {
    const { result } = renderHook(() => useCharacters());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    // Call refresh
    await act(async () => {
      await result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.characters).toHaveLength(1);
  });
});
