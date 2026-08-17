import { render, screen } from "@testing-library/react";
import { createRef } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { VirtualizedThreadMessages } from "@/components/assistant-ui/virtualized-thread-messages";

const mocks = vi.hoisted(() => ({
  messageIds: [] as string[],
  virtualCount: 10,
}));

vi.mock("@assistant-ui/react", () => ({
  unstable_useThreadMessageIds: () => mocks.messageIds,
  ThreadPrimitive: {
    Unstable_MessageById: ({ messageId }: { messageId: string }) => (
      <article data-testid="message">{messageId}</article>
    ),
  },
}));

vi.mock("@tanstack/react-virtual", () => ({
  useVirtualizer: ({ count }: { count: number }) => ({
    getVirtualItems: () => Array.from(
      { length: Math.min(count, mocks.virtualCount) },
      (_, index) => ({ index, start: index * 192 }),
    ),
    getTotalSize: () => count * 192,
    measureElement: vi.fn(),
  }),
}));

describe("VirtualizedThreadMessages", () => {
  beforeEach(() => {
    mocks.messageIds = [];
    mocks.virtualCount = 10;
  });

  it("keeps short conversations in normal document flow", () => {
    mocks.messageIds = ["m1", "m2", "m3"];
    render(
      <VirtualizedThreadMessages
        viewportRef={createRef<HTMLDivElement>()}
        Message={() => null}
      />,
    );

    expect(screen.getAllByTestId("message")).toHaveLength(3);
    expect(screen.queryByText("m3")).toBeInTheDocument();
    expect(document.querySelector("[data-slot='aui_virtual-message-group']")).toBeNull();
  });

  it("windows a 500-message conversation by stable message id", () => {
    mocks.messageIds = Array.from({ length: 500 }, (_, index) => `message-${index}`);
    render(
      <VirtualizedThreadMessages
        viewportRef={createRef<HTMLDivElement>()}
        Message={() => null}
      />,
    );

    expect(screen.getAllByTestId("message")).toHaveLength(10);
    expect(screen.getByText("message-0")).toBeInTheDocument();
    expect(screen.queryByText("message-499")).not.toBeInTheDocument();
    expect(
      document.querySelector("[data-slot='aui_virtual-message-group']"),
    ).toHaveAttribute("data-message-count", "500");
  });
});
