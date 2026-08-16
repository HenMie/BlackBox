import { beforeEach, describe, it, expect, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { ContentBlock } from "@/components/chat/content-block";
import type { FillInstruction } from "@/hooks/use-table-fill";
import { runSessionResets } from "@/lib/session-reset";
import { server } from "../../mocks/server";

// Mock MarkdownRenderer (replaces old ImageGenPlaceholder mock)
vi.mock("@/components/chat/markdown-renderer", () => ({
  MarkdownRenderer: ({
    content,
    isStreaming,
    imageJobs,
  }: {
    content: string;
    isStreaming?: boolean;
    imageJobs?: Record<string, unknown>;
  }) => (
    <div
      data-testid="markdown-renderer"
      data-streaming={isStreaming ?? false}
      data-has-image-jobs={imageJobs ? "true" : "false"}
    >
      {content}
    </div>
  ),
}));

// Mock getMediaUrl
vi.mock("@/hooks/use-media", () => ({
  getMediaUrl: (id: string) => `/api/v1/media/${id}`,
}));

describe("ContentBlock", () => {
  beforeEach(() => {
    runSessionResets();
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("renders content via MarkdownRenderer", () => {
    render(<ContentBlock content="Hello, this is plain text." />);
    const renderer = screen.getByTestId("markdown-renderer");
    expect(renderer).toBeInTheDocument();
    expect(renderer).toHaveTextContent("Hello, this is plain text.");
  });

  it("passes isStreaming to MarkdownRenderer", () => {
    render(<ContentBlock content="streaming content" isStreaming={true} />);
    const renderer = screen.getByTestId("markdown-renderer");
    expect(renderer).toHaveAttribute("data-streaming", "true");
  });

  it("passes imageJobs to MarkdownRenderer", () => {
    const imageJobs = { "job-1": { status: "running" as const } };
    render(<ContentBlock content="content" imageJobs={imageJobs} />);
    const renderer = screen.getByTestId("markdown-renderer");
    expect(renderer).toHaveAttribute("data-has-image-jobs", "true");
  });

  it("renders empty content without crashing", () => {
    const { container } = render(<ContentBlock content="" />);
    expect(container).toBeInTheDocument();
    // MarkdownRenderer should not be rendered for empty content
    expect(screen.queryByTestId("markdown-renderer")).not.toBeInTheDocument();
  });

  it("renders user sticker without MarkdownRenderer", () => {
    render(
      <ContentBlock
        content=""
        metadata={{ sticker_id: "stk-1" }}
        media={[
          {
            id: "m-1",
            media_asset_id: "asset-1",
            filename: "sticker.png",
            mime_type: "image/png",
          },
        ]}
      />,
    );
    // Sticker image should render
    const img = screen.getByAltText("sticker");
    expect(img).toBeInTheDocument();
    // MarkdownRenderer should not be present
    expect(screen.queryByTestId("markdown-renderer")).not.toBeInTheDocument();
  });

  it("names image preview links with the attachment filename", () => {
    render(
      <ContentBlock
        content=""
        media={[
          {
            id: "m-1",
            media_asset_id: "asset-image",
            filename: "portrait.png",
            mime_type: "image/png",
          },
        ]}
      />,
    );

    const previewLink = screen.getByRole("link", { name: "portrait.png" });
    expect(previewLink).toHaveAttribute("href", "/api/v1/media/asset-image");
    expect(previewLink).toHaveAttribute("title", "portrait.png");
  });

  it("names file download links with the attachment filename", () => {
    render(
      <ContentBlock
        content=""
        media={[
          {
            id: "m-1",
            media_asset_id: "asset-file",
            filename: "brief.pdf",
            mime_type: "application/pdf",
          },
        ]}
      />,
    );

    const fileLink = screen.getByRole("link", { name: "brief.pdf" });
    expect(fileLink).toHaveAttribute("href", "/api/v1/media/asset-file");
    expect(fileLink).toHaveAttribute("title", "brief.pdf");
  });

  it("names and handles the table-fill suggestion dismiss action", async () => {
    const user = userEvent.setup();
    const onClearPendingEdits = vi.fn();

    render(
      <ContentBlock
        content="pending table suggestion"
        messageId="msg-1"
        characterId="char-1"
        pendingEdits={[
          {
            op: "update",
            table: "profile",
            record_id: "record-1",
            data: { name: "Ada" },
          },
        ]}
        onClearPendingEdits={onClearPendingEdits}
      />,
    );

    const previewButton = screen.getByRole("button", {
      name: "aiTableFill (1)",
    });
    expect(previewButton).toHaveAttribute("title", "aiTableFill (1)");
    expect(previewButton).toHaveAttribute("aria-haspopup", "dialog");
    expect(previewButton).toHaveAttribute("aria-expanded", "false");

    const dismissButton = screen.getByRole("button", {
      name: "dismissTableFillSuggestion",
    });
    expect(dismissButton).toHaveAttribute("title", "dismissTableFillSuggestion");
    await user.click(dismissButton);

    expect(onClearPendingEdits).toHaveBeenCalledWith("msg-1");
  });

  it("retries only unapplied table-fill suggestions after a partial result", async () => {
    const user = userEvent.setup();
    const onClearPendingEdits = vi.fn();
    const requests: FillInstruction[][] = [];
    server.use(
      http.post("/api/v1/memory/table-fill/apply", async ({ request }) => {
        const body = (await request.json()) as { instructions: FillInstruction[] };
        requests.push(body.instructions);
        if (requests.length === 1) {
          return HttpResponse.json({
            status: "partial_error",
            results: [
              { index: 0, success: true, record_id: "saved-record" },
              { index: 1, success: false, error: "row locked" },
            ],
            embedding_results: [],
          });
        }
        return HttpResponse.json({
          status: "ok",
          results: [{ index: 0, success: true, record_id: "retried-record" }],
          embedding_results: [],
        });
      }),
    );

    render(
      <ContentBlock
        content="pending table suggestions"
        messageId="msg-1"
        characterId="char-1"
        pendingEdits={[
          { op: "insert", table: "tasks", data: { title: "Already saved" } },
          { op: "insert", table: "tasks", data: { title: "Retry me" } },
        ]}
        onClearPendingEdits={onClearPendingEdits}
      />,
    );

    await user.click(screen.getByRole("button", { name: "aiTableFill (2)" }));
    await user.click(screen.getByRole("button", { name: "applyNChanges" }));
    expect(await screen.findByText("applyPartialFail")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "fillRetryFailed" }));
    await waitFor(() => expect(requests).toHaveLength(2));
    expect(requests[1]).toEqual([
      { op: "insert", table: "tasks", data: { title: "Retry me" } },
    ]);
    expect(await screen.findByText("applySuccess")).toBeInTheDocument();
    expect(screen.queryByText("Already saved")).not.toBeInTheDocument();

    const closeButtons = screen.getAllByRole("button", { name: "close" });
    await user.click(closeButtons[closeButtons.length - 1]);
    expect(onClearPendingEdits).toHaveBeenCalledWith("msg-1");
  });

  it("keeps failed table-fill suggestions after the result dialog closes", async () => {
    const user = userEvent.setup();
    const onClearPendingEdits = vi.fn();
    server.use(
      http.post("/api/v1/memory/table-fill/apply", () => HttpResponse.json({
        status: "partial_error",
        results: [{ index: 0, success: false, error: "row locked" }],
        embedding_results: [],
      })),
    );

    render(
      <ContentBlock
        content="pending table suggestion"
        messageId="msg-1"
        characterId="char-1"
        pendingEdits={[
          { op: "insert", table: "tasks", data: { title: "Retry me" } },
        ]}
        onClearPendingEdits={onClearPendingEdits}
      />,
    );

    await user.click(screen.getByRole("button", { name: "aiTableFill (1)" }));
    await user.click(screen.getByRole("button", { name: "applyNChanges" }));
    expect(await screen.findByText("applyPartialFail")).toBeInTheDocument();

    const closeButtons = screen.getAllByRole("button", { name: "close" });
    await user.click(closeButtons[closeButtons.length - 1]);

    expect(onClearPendingEdits).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "aiTableFill (1)" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "aiTableFill (1)" }));
    expect(screen.getByText("Retry me")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "applyNChanges" })).toBeEnabled();
  });
});
