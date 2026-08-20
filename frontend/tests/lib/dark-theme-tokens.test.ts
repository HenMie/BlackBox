import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

const css = readFileSync(resolve(process.cwd(), "src/app/globals.css"), "utf8");

function rule(selector: string): string {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = css.match(new RegExp(`${escaped}\\s*\\{([\\s\\S]*?)\\n\\}`, "m"));
  expect(match, `missing CSS rule for ${selector}`).not.toBeNull();
  return match?.[1] ?? "";
}

function ruleContaining(selector: string, token: string): string {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const matches = [...css.matchAll(new RegExp(`${escaped}\\s*\\{([\\s\\S]*?)\\n\\}`, "gm"))];
  const match = matches.find((candidate) => candidate[1]?.includes(token));
  expect(match, `missing CSS rule for ${selector} containing ${token}`).toBeDefined();
  return match?.[1] ?? "";
}

describe("Serenity dark theme tokens", () => {
  it("uses the warm-night tonal hierarchy for global surfaces", () => {
    const dark = ruleContaining(".dark", "--background:");

    expect(dark).toContain("--background: #161311;");
    expect(dark).toContain("--foreground: #eae1dd;");
    expect(dark).toContain("--card: #25201e;");
    expect(dark).toContain("--popover: #2d2826;");
    expect(dark).toContain("--primary: #f4a286;");
    expect(dark).toContain("--secondary: #393431;");
    expect(dark).toContain("--accent: #393431;");
    expect(dark).toContain("--sidebar-accent: #393431;");
    expect(dark).toContain("--theme-shell-active-surface: #393431;");
    expect(dark).toContain("--muted-foreground: #a39995;");
  });

  it.each(["chat", "friends", "social", "settings"])(
    "keeps the %s module on the shared dark canvas",
    (module) => {
      const darkModule = rule(`.dark [data-module="${module}"]`);

      expect(darkModule).toContain("--background: #161311;");
      expect(darkModule).toContain("--foreground: #eae1dd;");
      expect(darkModule).toContain("--popover: #2d2826;");
      expect(darkModule).toContain("--border: #53433e;");
    },
  );

  it("maps chat surfaces and bubbles to distinct tonal layers", () => {
    const chat = rule('.dark [data-module="chat"]');

    expect(chat).toContain("--chat-nav-surface: #1f1b19;");
    expect(chat).toContain("--chat-header-surface: #25201e;");
    expect(chat).toContain("--chat-composer: #2d2826;");
    expect(chat).toContain("--chat-user-bubble: #3d2a24;");
    expect(chat).toContain("--chat-nav-active: #393431;");
  });

  it("uses neutral gray for module selection states", () => {
    const shared = ruleContaining(".dark", "--app-middle-panel-selected:");
    const friends = rule('.dark [data-module="friends"]');
    const social = rule('.dark [data-module="social"]');
    const settings = rule('.dark [data-module="settings"]');

    expect(shared).toContain("--app-middle-panel-selected: #393431;");
    expect(shared).toContain("--app-middle-panel-selected-foreground: #eae1dd;");
    expect(friends).toContain("--friends-selected: #393431;");
    expect(social).toContain("--discovery-selected: #393431;");
    expect(settings).toContain("--settings-selected: #393431;");
  });

  it.each([
    ["warm_gold", "#54210d"],
    ["ink_amber", "#291809"],
    ["moss_jade", "#141f07"],
  ])("keeps the %s primary action readable", (preset, foreground) => {
    const darkPreset = rule(`html.dark[data-theme-preset="${preset}"]`);

    expect(darkPreset).toContain("--accent: #393431;");
    expect(darkPreset).toContain(`--primary-foreground: ${foreground};`);
    expect(darkPreset).toContain(`--sidebar-primary-foreground: ${foreground};`);
  });
});
