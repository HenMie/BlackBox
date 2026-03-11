import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { TokenUsageBreakdownSummary } from "@/components/token-usage-breakdown-summary";

describe("TokenUsageBreakdownSummary", () => {
  it("renders prompt breakdown items", () => {
    render(
      <TokenUsageBreakdownSummary
        breakdown={{
          prompt: 100,
          regularInput: 60,
          cacheWrite: 20,
          cacheRead: 20,
          completion: 50,
          total: 150,
          cost: 0.02,
        }}
      />,
    );

    expect(screen.getByText("regularInput")).toBeInTheDocument();
    expect(screen.getByText("cacheWrite")).toBeInTheDocument();
    expect(screen.getByText("cacheRead")).toBeInTheDocument();
    expect(screen.queryByText("prompt")).not.toBeInTheDocument();
    expect(screen.queryByText("completion")).not.toBeInTheDocument();
  });
});
