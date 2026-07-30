import { describe, it, expect, beforeEach, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { TokenUsagePanel } from "@/components/settings/token-usage-panel";

const mocks = vi.hoisted(() => ({
  fetchSummary: vi.fn(),
  fetchHistory: vi.fn(),
  summary: [] as Array<{ date: string }>,
  summaryLoading: false,
  summaryCurrent: true,
  summaryError: null as string | null,
  historyCurrent: true,
  historyError: null as string | null,
  entries: [] as Array<{ id: string; task_type: string }>,
  chartProps: null as null | Record<string, unknown>,
  statsProps: null as null | Record<string, unknown>,
  ledgerProps: null as null | Record<string, unknown>,
}));

vi.mock("@/components/token-ledger-table", () => ({
  TokenLedgerTable: (props: Record<string, unknown>) => {
    mocks.ledgerProps = props;
    return <div data-testid="token-ledger-table" />;
  },
}));

vi.mock("@/components/token-stats-cards", () => ({
  TokenStatsCards: (props: Record<string, unknown>) => {
    mocks.statsProps = props;
    return <div data-testid="token-stats-cards" />;
  },
}));

vi.mock("@/components/token-usage-chart", () => ({
  TokenUsageChart: (props: Record<string, unknown>) => {
    mocks.chartProps = props;
    return <div data-testid="token-usage-chart" />;
  },
}));

vi.mock("@/hooks/use-token-usage", () => ({
  useTokenSummary: () => ({
    summary: mocks.summary,
    loading: mocks.summaryLoading,
    error: mocks.summaryError,
    fetch: mocks.fetchSummary,
    isCurrentQuery: () => mocks.summaryCurrent,
  }),
  useTokenHistory: () => ({
    entries: mocks.entries,
    error: mocks.historyError,
    loading: false,
    fetch: mocks.fetchHistory,
    isCurrentQuery: () => mocks.historyCurrent,
  }),
}));

describe("TokenUsagePanel", () => {
  beforeEach(() => {
    mocks.fetchSummary.mockReset();
    mocks.fetchHistory.mockReset();
    mocks.summary = [];
    mocks.summaryLoading = false;
    mocks.summaryCurrent = true;
    mocks.summaryError = null;
    mocks.historyCurrent = true;
    mocks.historyError = null;
    mocks.entries = [];
    mocks.chartProps = null;
    mocks.statsProps = null;
    mocks.ledgerProps = null;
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

  it("announces token usage history errors", () => {
    mocks.summaryError = "summary failed";
    mocks.historyError = "history failed";

    render(<TokenUsagePanel />);

    expect(
      screen.getByRole("alert", { name: "tokenDetail.historyLoadFailed" }),
    ).toHaveAccessibleDescription("history failed");
  });

  it("shares one summary state and retry action across stats and chart", () => {
    mocks.summary = [{ date: "2026-07-30" }];
    mocks.summaryLoading = true;
    mocks.summaryError = "summary failed";

    render(<TokenUsagePanel />);

    expect(mocks.statsProps).toMatchObject({
      summary: mocks.summary,
      loading: true,
      error: "summary failed",
    });
    expect(mocks.chartProps).toMatchObject({
      summary: mocks.summary,
      loading: true,
      error: "summary failed",
      onRetry: expect.any(Function),
    });

    const firstSummaryQuery = mocks.fetchSummary.mock.calls[0]?.[0];
    (mocks.chartProps?.onRetry as () => void)();
    expect(mocks.fetchSummary).toHaveBeenLastCalledWith(firstSummaryQuery);
  });

  it("hides stale range state until both current queries have started", () => {
    mocks.summary = [{ date: "2026-07-01" }];
    mocks.summaryCurrent = false;
    mocks.summaryError = "old summary error";
    mocks.historyCurrent = false;
    mocks.historyError = "old history error";
    mocks.entries = [{ id: "old-entry", task_type: "main_chat" }];

    render(<TokenUsagePanel />);

    expect(mocks.statsProps).toMatchObject({
      summary: [],
      loading: true,
      error: null,
    });
    expect(mocks.chartProps).toMatchObject({
      summary: [],
      loading: true,
      error: null,
    });
    expect(mocks.ledgerProps).toMatchObject({
      entries: [],
      loading: true,
    });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});
