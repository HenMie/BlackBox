import { describe, expect, it } from "vitest";

import {
  createTokenUsageBreakdown,
  sumTokenUsageBreakdowns,
} from "@/lib/token-usage-breakdown";

describe("token-usage-breakdown", () => {
  it("derives regular input tokens from prompt minus cache write/read", () => {
    const breakdown = createTokenUsageBreakdown({
      prompt_tokens: 100,
      cache_write_prompt_tokens: 20,
      cache_read_prompt_tokens: 30,
      completion_tokens: 40,
      total_tokens: 140,
      estimated_cost: 0.1,
    });

    expect(breakdown.regularInput).toBe(50);
    expect(breakdown.cacheWrite).toBe(20);
    expect(breakdown.cacheRead).toBe(30);
  });

  it("clamps regular input at zero", () => {
    const breakdown = createTokenUsageBreakdown({
      prompt_tokens: 10,
      cache_write_prompt_tokens: 8,
      cache_read_prompt_tokens: 5,
      completion_tokens: 0,
      total_tokens: 10,
      estimated_cost: 0,
    });

    expect(breakdown.regularInput).toBe(0);
  });

  it("sums breakdown rows", () => {
    const total = sumTokenUsageBreakdowns([
      {
        prompt_tokens: 100,
        cache_write_prompt_tokens: 10,
        cache_read_prompt_tokens: 20,
        completion_tokens: 50,
        total_tokens: 150,
        estimated_cost: 0.1,
      },
      {
        prompt_tokens: 30,
        cache_write_prompt_tokens: 5,
        cache_read_prompt_tokens: 0,
        completion_tokens: 10,
        total_tokens: 40,
        estimated_cost: 0.02,
      },
    ]);

    expect(total.prompt).toBe(130);
    expect(total.regularInput).toBe(95);
    expect(total.cacheWrite).toBe(15);
    expect(total.cacheRead).toBe(20);
    expect(total.completion).toBe(60);
    expect(total.total).toBe(190);
    expect(total.cost).toBeCloseTo(0.12);
  });
});
