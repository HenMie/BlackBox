import { describe, expect, it } from "vitest";
import { isHindsightHealthy } from "@/lib/hindsight-health";

describe("isHindsightHealthy", () => {
  it("recognizes healthy, ok, and ready runtime statuses regardless of casing or padding", () => {
    expect(isHindsightHealthy("healthy")).toBe(true);
    expect(isHindsightHealthy("ok")).toBe(true);
    expect(isHindsightHealthy("ready")).toBe(true);
    expect(isHindsightHealthy("Healthy")).toBe(true);
    expect(isHindsightHealthy(" OK ")).toBe(true);
    expect(isHindsightHealthy("READY")).toBe(true);
  });

  it("treats degraded, unknown, empty, and missing statuses as unhealthy", () => {
    expect(isHindsightHealthy("degraded")).toBe(false);
    expect(isHindsightHealthy("unhealthy")).toBe(false);
    expect(isHindsightHealthy("unreachable")).toBe(false);
    expect(isHindsightHealthy("")).toBe(false);
    expect(isHindsightHealthy("   ")).toBe(false);
    expect(isHindsightHealthy(null)).toBe(false);
    expect(isHindsightHealthy(undefined)).toBe(false);
  });
});
