import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { TokenUsageChart } from "@/components/token-usage-chart";
import type { TokenUsageSummary } from "@/hooks/use-token-usage";

let mockSummary: TokenUsageSummary[] = [];
let mockLoading = false;
let mockError: string | null = null;
const mockFetch = vi.fn();

vi.mock("@/hooks/use-token-usage", () => ({
  useTokenSummary: () => ({
    summary: mockSummary,
    loading: mockLoading,
    error: mockError,
    fetch: mockFetch,
  }),
}));

describe("TokenUsageChart", () => {
  it("renders chart container (Card)", () => {
    mockSummary = [];
    mockLoading = false;
    mockError = null;

    render(<TokenUsageChart />);

    // The component renders a Card with CardTitle showing t("title") => "title"
    expect(screen.getByText("title")).toBeInTheDocument();
  });

  it("shows no data state when empty and not loading", () => {
    mockSummary = [];
    mockLoading = false;
    mockError = null;

    render(<TokenUsageChart />);

    // t("noData") => "noData"
    expect(screen.getByText("noData")).toBeInTheDocument();
  });

  it("shows loading state", () => {
    mockSummary = [];
    mockLoading = true;
    mockError = null;

    render(<TokenUsageChart />);

    // tc("loading") => "loading"
    expect(screen.getByText("loading")).toBeInTheDocument();
  });

  it("renders bar chart when data is present", () => {
    mockSummary = [
      {
        date: "2026-02-01",
        task_type: "main_chat",
        prompt_tokens: 100,
        completion_tokens: 50,
        total_tokens: 150,
        estimated_cost: 0.002,
      },
      {
        date: "2026-02-02",
        task_type: "main_chat",
        prompt_tokens: 200,
        completion_tokens: 100,
        total_tokens: 300,
        estimated_cost: 0.004,
      },
    ];
    mockLoading = false;
    mockError = null;

    render(<TokenUsageChart />);

    // Date range labels should be visible at bottom
    expect(screen.getByText("2026-02-01")).toBeInTheDocument();
    expect(screen.getByText("2026-02-02")).toBeInTheDocument();

    // The "noData" text should NOT be shown
    expect(screen.queryByText("noData")).not.toBeInTheDocument();
  });

  it("calls fetch on mount", () => {
    mockSummary = [];
    mockLoading = false;
    mockError = null;

    render(<TokenUsageChart />);

    expect(mockFetch).toHaveBeenCalled();
  });
});
