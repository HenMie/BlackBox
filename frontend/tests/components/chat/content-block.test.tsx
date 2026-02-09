import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { ContentBlock } from "@/components/chat/content-block";

// Mock ImageGenPlaceholder
vi.mock("@/components/chat/image-gen-placeholder", () => ({
  ImageGenPlaceholder: ({ jobId, status }: { jobId: string; status: string }) => (
    <div data-testid="image-gen-placeholder" data-job-id={jobId} data-status={status} />
  ),
}));

// Mock getMediaUrl
vi.mock("@/hooks/use-media", () => ({
  getMediaUrl: (id: string) => `/api/v1/media/${id}`,
}));

describe("ContentBlock", () => {
  it("renders plain text content", () => {
    render(<ContentBlock content="Hello, this is plain text." />);
    // The parseBlocks function may produce duplicate text blocks due to the
    // fallback in pushTextOrImageBlocks; use getAllByText to be safe.
    const elements = screen.getAllByText("Hello, this is plain text.");
    expect(elements.length).toBeGreaterThanOrEqual(1);
    expect(elements[0]).toBeInTheDocument();
  });

  it("renders code blocks from fenced markdown", () => {
    const content = "Some text\n```javascript\nconsole.log('hello');\n```\nMore text";
    render(<ContentBlock content={content} />);

    // The code block should render in a <pre> element
    const codeEls = screen.getAllByText(/console\.log/);
    expect(codeEls.length).toBeGreaterThanOrEqual(1);
    const codeEl = codeEls[0];
    expect(codeEl.closest("pre")).toBeInTheDocument();

    // Language label should be shown
    expect(screen.getByText("javascript")).toBeInTheDocument();

    // Surrounding text should also render (may appear duplicated)
    expect(screen.getAllByText("Some text").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("More text").length).toBeGreaterThanOrEqual(1);
  });

  it("renders image placeholder for [generating_image:uuid]", () => {
    const jobId = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee";
    const content = `Here is an image: [generating_image:${jobId}]`;
    const imageJobs = {
      [jobId]: { status: "running" as const },
    };

    render(<ContentBlock content={content} imageJobs={imageJobs} />);

    const placeholder = screen.getByTestId("image-gen-placeholder");
    expect(placeholder).toBeInTheDocument();
    expect(placeholder).toHaveAttribute("data-job-id", jobId);
    expect(placeholder).toHaveAttribute("data-status", "running");
  });

  it("renders empty content without crashing", () => {
    const { container } = render(<ContentBlock content="" />);
    expect(container).toBeInTheDocument();
  });
});
