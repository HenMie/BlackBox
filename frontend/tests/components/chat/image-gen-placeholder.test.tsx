import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ImageGenPlaceholder } from "@/components/chat/image-gen-placeholder";

vi.mock("next-intl", () => ({
  useTranslations: (ns: string) => (key: string) => `${ns}.${key}`,
}));

describe("ImageGenPlaceholder", () => {
  it("announces failed image generation", () => {
    render(
      <ImageGenPlaceholder
        jobId="job-1"
        status="failed"
        error="image worker crashed"
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent(
      "image worker crashed",
    );
  });

  it("marks pending image generation as busy status", () => {
    render(<ImageGenPlaceholder jobId="job-1" status="pending" />);

    const status = screen.getByRole("status");
    expect(status).toHaveAttribute("aria-busy", "true");
    expect(status).toHaveTextContent("chat.generatingImage");
  });
});
