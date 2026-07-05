import { beforeEach, describe, it, expect, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { TokenUsageChart } from "@/components/token-usage-chart";
import type { TokenUsageSummary } from "@/hooks/use-token-usage";

vi.mock("next-intl", () => ({
  useLocale: () => "en-US",
  useTranslations: () => (key: string, values?: Record<string, string>) => {
    if (key === "barTitle" && values) {
      return `${values.date}: ${values.tokens} total · Regular ${values.regularInput} · Cache write ${values.cacheWrite} · Cache read ${values.cacheRead} · Completion ${values.completion}`;
    }
    return key;
  },
}));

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
  beforeEach(() => {
    mockSummary = [];
    mockLoading = false;
    mockError = null;
    mockFetch.mockReset();
  });

  it("renders chart container", () => {
    render(<TokenUsageChart />);

    expect(screen.getByText("title")).toBeInTheDocument();
  });

  it("shows no data state when empty and not loading", () => {
    render(<TokenUsageChart />);

    expect(screen.getByRole("status")).toHaveTextContent("noData");
  });

  it("shows loading state", () => {
    mockLoading = true;

    render(<TokenUsageChart />);

    expect(screen.getByRole("status")).toHaveTextContent("loading");
  });

  it("renders bar chart when data is present", () => {
    mockSummary = [
      {
        date: "2026-02-01",
        task_type: "main_chat",
        prompt_tokens: 100,
        cache_write_prompt_tokens: 20,
        cache_read_prompt_tokens: 10,
        completion_tokens: 50,
        total_tokens: 150,
        estimated_cost: 0.002,
      },
      {
        date: "2026-02-02",
        task_type: "main_chat",
        prompt_tokens: 200,
        cache_write_prompt_tokens: 30,
        cache_read_prompt_tokens: 40,
        completion_tokens: 100,
        total_tokens: 300,
        estimated_cost: 0.004,
      },
    ];

    render(<TokenUsageChart />);

    expect(screen.getByText("2026-02-01")).toBeInTheDocument();
    expect(screen.getByText("2026-02-02")).toBeInTheDocument();
    const chart = screen.getByRole("list", { name: "dailyBreakdown" });
    expect(
      within(chart).getByRole("listitem", {
        name: "2026-02-01: 150 total · Regular 70 · Cache write 20 · Cache read 10 · Completion 50",
      }),
    ).toHaveAttribute(
      "title",
      "2026-02-01: 150 total · Regular 70 · Cache write 20 · Cache read 10 · Completion 50",
    );
    expect(
      within(chart).getByRole("listitem", {
        name: "2026-02-02: 300 total · Regular 130 · Cache write 30 · Cache read 40 · Completion 100",
      }),
    ).toBeInTheDocument();
    expect(screen.queryByText("noData")).not.toBeInTheDocument();
  });

  it("calls fetch on mount", () => {
    render(<TokenUsageChart />);

    expect(mockFetch).toHaveBeenCalled();
  });

  it("shows concrete load errors with retry instead of the empty state", async () => {
    const user = userEvent.setup();
    mockError = "summary store offline";

    render(<TokenUsageChart />);

    expect(
      screen.getByRole("alert", { name: "loadFailed" }),
    ).toHaveAccessibleDescription("summary store offline");
    expect(screen.getByRole("alert", { name: "loadFailed" })).toHaveAttribute(
      "aria-live",
      "assertive",
    );
    expect(screen.queryByText("noData")).not.toBeInTheDocument();

    const retryButton = screen.getByRole("button", { name: "retryLoad" });
    expect(retryButton).toHaveAttribute("title", "retryLoad");
    await user.click(retryButton);

    expect(mockFetch).toHaveBeenCalledTimes(2);
  });
});
