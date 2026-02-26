import { describe, expect, it } from "vitest";
import {
  resolvePromptBackAction,
  safeFromHref,
} from "@/app/settings/prompts/navigation-utils";

describe("prompts navigation utils", () => {
  it("returns safe in-app path when from is valid", () => {
    expect(safeFromHref("/settings/characters/abc?tab=scheme")).toBe(
      "/settings/characters/abc?tab=scheme",
    );
  });

  it("falls back to /settings for unsafe from values", () => {
    expect(safeFromHref(null)).toBe("/settings");
    expect(safeFromHref("https://evil.example.com/attack")).toBe("/settings");
    expect(safeFromHref("//evil.example.com/attack")).toBe("/settings");
    expect(safeFromHref("javascript:alert(1)")).toBe("/settings");
  });

  it("uses history back when history stack exists", () => {
    expect(resolvePromptBackAction(2)).toBe("back");
    expect(resolvePromptBackAction(10)).toBe("back");
  });

  it("falls back to replace when no history stack", () => {
    expect(resolvePromptBackAction(0)).toBe("replace");
    expect(resolvePromptBackAction(1)).toBe("replace");
  });
});
