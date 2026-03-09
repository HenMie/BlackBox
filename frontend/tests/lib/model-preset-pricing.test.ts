import { describe, expect, it } from "vitest";

import {
  normalizePriceInput,
  parsePriceInput,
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
  });
});
