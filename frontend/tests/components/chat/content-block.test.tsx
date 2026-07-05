import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ContentBlock } from "@/components/chat/content-block";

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
});
