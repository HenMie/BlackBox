import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MOBILE_VIEWPORT_QUERY, useMediaQuery } from "@/hooks/use-media-query";

const defaultMatchMedia = window.matchMedia;

function createMutableMediaQuery(query: string, initialMatches: boolean) {
  let matches = initialMatches;
  const listeners = new Set<(event: MediaQueryListEvent) => void>();
  const mediaQuery = {
    get matches() {
      return matches;
    },
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn((type: string, listener: (event: MediaQueryListEvent) => void) => {
      if (type === "change") listeners.add(listener);
    }),
    removeEventListener: vi.fn((type: string, listener: (event: MediaQueryListEvent) => void) => {
      if (type === "change") listeners.delete(listener);
    }),
    dispatchEvent: vi.fn(),
  } as unknown as MediaQueryList;

  return {
    mediaQuery,
    setMatches(nextMatches: boolean) {
      matches = nextMatches;
      const event = { matches, media: query } as MediaQueryListEvent;
      listeners.forEach((listener) => listener(event));
    },
  };
}

describe("useMediaQuery", () => {
  afterEach(() => {
    Object.defineProperty(window, "matchMedia", {
      configurable: true,
      writable: true,
      value: defaultMatchMedia,
    });
  });

  it("tracks viewport changes and removes its listener on unmount", () => {
    const mutableQuery = createMutableMediaQuery(MOBILE_VIEWPORT_QUERY, false);
    Object.defineProperty(window, "matchMedia", {
      configurable: true,
      writable: true,
      value: vi.fn(() => mutableQuery.mediaQuery),
    });

    const view = renderHook(() => useMediaQuery(MOBILE_VIEWPORT_QUERY));
    expect(view.result.current).toBe(false);

    act(() => mutableQuery.setMatches(true));
    expect(view.result.current).toBe(true);

    view.unmount();
    expect(mutableQuery.mediaQuery.removeEventListener).toHaveBeenCalledWith(
      "change",
      expect.any(Function),
    );
  });
});
