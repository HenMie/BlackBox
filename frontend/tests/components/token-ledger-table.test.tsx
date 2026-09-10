import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { TokenLedgerTable } from "@/components/token-ledger-table";
import type { TokenUsageEntry } from "@/hooks/use-token-usage";

const entry: TokenUsageEntry = {
  id: "usage-1",
  conversation_id: "conversation-1",
  provider: "openai",
  model: "gpt-5.6-terra",
  task_type: "main_chat",
  prompt_tokens: 100,
  cache_write_prompt_tokens: 20,
  cache_read_prompt_tokens: 10,
  completion_tokens: 50,
  total_tokens: 180,
  estimated_cost: 0.0032,
  created_at: "2026-07-04T12:00:00Z",
};

describe("TokenLedgerTable", () => {
  it("announces loading and empty states", () => {
    const { rerender } = render(
      <TokenLedgerTable
        entries={[]}
        loading
        page={0}
        pageSize={50}
        onPageChange={vi.fn()}
      />,
    );

    expect(screen.getByRole("status", { name: "loading" })).toHaveAttribute("aria-busy", "true");
    expect(screen.getByRole("status", { name: "loading" })).toHaveTextContent("loading");

    rerender(
      <TokenLedgerTable
        entries={[]}
        loading={false}
        page={0}
        pageSize={50}
        onPageChange={vi.fn()}
      />,
    );

    expect(screen.getByRole("status", { name: "emptyTitle" })).toHaveTextContent("emptyTitle");
    expect(screen.getByRole("status", { name: "emptyTitle" })).toHaveTextContent("emptyDesc");
  });

  it("names the ledger table and pagination actions", async () => {
    const user = userEvent.setup();
    const onPageChange = vi.fn();

    render(
      <TokenLedgerTable
        entries={[entry]}
        loading={false}
        page={1}
        pageSize={1}
        onPageChange={onPageChange}
      />,
    );

    expect(screen.getByRole("table", { name: "title" })).toBeInTheDocument();
    expect(screen.getByText("caption")).toHaveClass("sr-only");
    expect(screen.getByText("openai")).toBeInTheDocument();
    expect(screen.getByText("gpt-5.6-terra")).toBeInTheDocument();
    expect(screen.getByRole("row", { name: "rowLabel" })).toBeInTheDocument();

    expect(screen.getByRole("navigation", { name: "paginationLabel" })).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "pageStatus" })).toHaveTextContent("page");

    const previousButton = screen.getByRole("button", { name: "previousPageLabel" });
    expect(previousButton).toHaveAttribute("title", "previousPageLabel");
    await user.click(previousButton);
    expect(onPageChange).toHaveBeenCalledWith(0);

    const nextButton = screen.getByRole("button", { name: "nextPageLabel" });
    expect(nextButton).toHaveAttribute("title", "nextPageLabel");
    await user.click(nextButton);
    expect(onPageChange).toHaveBeenCalledWith(2);
  });
});
