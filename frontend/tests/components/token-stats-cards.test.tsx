import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { TokenStatsCards } from "@/components/token-stats-cards";
import type { TokenUsageSummary } from "@/hooks/use-token-usage";

vi.mock("next-intl", () => ({
  useLocale: () => "en-US",
  useTranslations: () => (key: string) => key,
}));

const summary: TokenUsageSummary[] = [
  {
    date: "2026-07-30",
    task_type: "main_chat",
    prompt_tokens: 80,
    completion_tokens: 20,
    total_tokens: 100,
    estimated_cost: 0.002,
  },
];

describe("TokenStatsCards", () => {
  it("shows placeholders instead of zero totals while a new query loads", () => {
    const { container } = render(
      <TokenStatsCards summary={[]} loading error={null} />,
    );

    expect(container.querySelector('[aria-busy="true"]')).toBeInTheDocument();
    expect(screen.queryByText("0")).not.toBeInTheDocument();
    expect(screen.queryByText("$0.0000")).not.toBeInTheDocument();
  });

  it("keeps existing totals visible during a same-query refresh", () => {
    const { container } = render(
      <TokenStatsCards summary={summary} loading error={null} />,
    );

    expect(container.querySelector('[aria-busy="true"]')).not.toBeInTheDocument();
    expect(screen.getByText("100")).toBeInTheDocument();
    expect(screen.getByText("$0.0020")).toBeInTheDocument();
  });

  it("marks totals unavailable instead of reporting zero after a load failure", () => {
    render(
      <TokenStatsCards summary={[]} loading={false} error="store offline" />,
    );

    expect(screen.getAllByText("--")).toHaveLength(4);
    expect(screen.queryByText("0")).not.toBeInTheDocument();
    expect(screen.queryByText("$0.0000")).not.toBeInTheDocument();
    expect(screen.queryByText("title")).not.toBeInTheDocument();
  });
});
