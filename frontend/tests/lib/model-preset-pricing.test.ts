import { describe, expect, it } from "vitest";

import {
  formatPricePerMillion,
  normalizePriceInput,
  parsePriceInput,
  toModelPresetPricingItems,
} from "@/lib/model-preset-pricing";

describe("model-preset-pricing", () => {
  it("rejects blank inputs", () => {
    expect(parsePriceInput("")).toBeNull();
    expect(parsePriceInput("   ")).toBeNull();
  });

  it("accepts non-negative numeric inputs", () => {
    expect(parsePriceInput("0")).toBe(0);
    expect(parsePriceInput("1.25")).toBe(1.25);
    expect(normalizePriceInput(undefined)).toBe("0");
    expect(normalizePriceInput(0.75)).toBe("0.75");
  });

  it("formats summary items in a stable order", () => {
    expect(
      toModelPresetPricingItems({
        input: 1,
        cacheWrite: 0.2,
        cacheRead: 0.1,
        output: 4,
      }).map((item) => item.key),
    ).toEqual(["input", "cacheWrite", "cacheRead", "output"]);
    expect(formatPricePerMillion(0.25)).toBe("0.25");
  });
});
