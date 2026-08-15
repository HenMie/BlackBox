import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryHealthNotice } from "@/components/chat/memory-health-notice";
import type { MemoryHealthSummary } from "@/hooks/use-memory-health";

const mockHealth: MemoryHealthSummary = {
  character_id: "char-1",
  is_stale: true,
  stale_tables: ["world_anchor", "chat_summaries"],
  tables: [
    {
      table_name: "world_anchor",
      status: "stale",
      reason: "message_deleted",
      updated_at: "2026-03-15T00:00:00Z",
      source: "message_delete_stale",
    },
    {
      table_name: "chat_summaries",
      status: "stale",
      reason: "message_deleted",
      updated_at: "2026-03-15T00:00:00Z",
      source: "message_delete_stale",
    },
  ],
};

describe("MemoryHealthNotice", () => {
  it("renders stale summary and table badges", () => {
    const { container } = render(
      <MemoryHealthNotice
        health={mockHealth}
        onRetry={vi.fn()}
        onOpenRebuild={vi.fn()}
      />,
    );

    expect(screen.getByText("memoryHealthStaleTitle")).toBeInTheDocument();
    expect(screen.getByText("worldAnchor")).toBeInTheDocument();
    expect(screen.getByText("chatSummaries")).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "memoryHealthStaleTitle" })).toHaveAttribute("aria-busy", "false");
    expect(container.firstChild).toHaveClass("bg-paper/86");
  });

  it("opens rebuild flow when CTA is clicked", async () => {
    const user = userEvent.setup();
    const onOpenRebuild = vi.fn();

    render(
      <MemoryHealthNotice
        health={mockHealth}
        loading={true}
        error="Failed to fetch memory health"
        onRetry={vi.fn()}
        onOpenRebuild={onOpenRebuild}
      />,
    );

    expect(screen.getByText("memoryHealthFetchError")).toBeInTheDocument();
    expect(screen.getByText("memoryHealthFetchErrorDetail")).toBeInTheDocument();
    expect(screen.getByRole("alert", { name: "memoryHealthStaleTitle" })).toHaveAttribute("aria-busy", "true");
    const retryButton = screen.getByRole("button", {
      name: "retryMemoryHealth: Failed to fetch memory health",
    });
    expect(retryButton).toBeDisabled();
    expect(retryButton).toHaveAttribute("aria-busy", "true");
    expect(retryButton).toHaveTextContent("retryingMemoryHealth");

    const rebuildButton = screen.getByRole("button", { name: "openMemoryRebuild" });
    expect(rebuildButton).toHaveAttribute("type", "button");
    expect(rebuildButton).toHaveAttribute("title", "openMemoryRebuild");
    await user.click(rebuildButton);
    expect(onOpenRebuild).toHaveBeenCalledTimes(1);
  });

  it("retries a fetch failure without offering an unverified rebuild", async () => {
    const user = userEvent.setup();
    const onRetry = vi.fn();
    render(
      <MemoryHealthNotice
        health={null}
        error="Failed to fetch memory health"
        onRetry={onRetry}
        onOpenRebuild={vi.fn()}
      />,
    );

    const alert = screen.getByRole("alert", { name: "memoryHealthFetchError" });
    expect(alert).toHaveTextContent("memoryHealthFetchError");
    expect(alert).toHaveTextContent("memoryHealthFetchErrorDetail");
    expect(alert).not.toHaveTextContent("memoryHealthStaleTitle");
    expect(screen.queryByRole("button", { name: "openMemoryRebuild" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", {
      name: "retryMemoryHealth: Failed to fetch memory health",
    }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("stays hidden when memory health is healthy and no error exists", () => {
    const { container } = render(
      <MemoryHealthNotice
        health={{ ...mockHealth, is_stale: false, stale_tables: [], tables: [] }}
        onRetry={vi.fn()}
        onOpenRebuild={vi.fn()}
      />,
    );

    expect(container).toBeEmptyDOMElement();
  });
});
