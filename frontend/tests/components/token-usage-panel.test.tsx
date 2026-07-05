import { describe, it, expect, beforeEach, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { TokenUsagePanel } from "@/components/settings/token-usage-panel";

const mocks = vi.hoisted(() => ({
  fetchSummary: vi.fn(),
  fetchHistory: vi.fn(),
  summaryError: null as string | null,
  historyError: null as string | null,
}));

vi.mock("@/components/token-ledger-table", () => ({
  TokenLedgerTable: () => <div data-testid="token-ledger-table" />,
}));

vi.mock("@/components/token-stats-cards", () => ({
  TokenStatsCards: () => <div data-testid="token-stats-cards" />,
}));

vi.mock("@/components/token-usage-chart", () => ({
  TokenUsageChart: () => <div data-testid="token-usage-chart" />,
}));

vi.mock("@/hooks/use-token-usage", () => ({
  useTokenSummary: () => ({
    summary: [],
    error: mocks.summaryError,
    fetch: mocks.fetchSummary,
  }),
  useTokenHistory: () => ({
    entries: [],
    error: mocks.historyError,
    loading: false,
    fetch: mocks.fetchHistory,
  }),
}));

describe("TokenUsagePanel", () => {
  beforeEach(() => {
    mocks.fetchSummary.mockReset();
    mocks.fetchHistory.mockReset();
    mocks.summaryError = null;
    mocks.historyError = null;
  });

  it("names the ledger filter controls", () => {
    render(<TokenUsagePanel />);

    expect(
      screen.getByRole("combobox", { name: "tokenDetail.filters.dateRange" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("combobox", { name: "tokenDetail.filters.taskType" }),
    ).toBeInTheDocument();
  });

  it("announces token usage summary and history errors", () => {
    mocks.summaryError = "summary failed";
    mocks.historyError = "history failed";

    render(<TokenUsagePanel />);

    expect(
      screen.getByRole("alert", { name: "tokenDetail.summaryLoadFailed" }),
    ).toHaveAccessibleDescription("summary failed");
    expect(
      screen.getByRole("alert", { name: "tokenDetail.historyLoadFailed" }),
    ).toHaveAccessibleDescription("history failed");
  });
});
