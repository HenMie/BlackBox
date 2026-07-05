import { fireEvent, render, screen } from "@testing-library/react";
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

    const alert = screen.getByRole("alert", { name: "chat.imageGenerationFailed" });
    const detail = screen.getByText("image worker crashed");
    expect(alert).toHaveAttribute("aria-describedby", detail.id);
    expect(alert).toHaveTextContent("image worker crashed");
  });

  it("marks pending image generation as busy status", () => {
    render(<ImageGenPlaceholder jobId="job-1" status="pending" />);

    const status = screen.getByRole("status", { name: "chat.generatingImage" });
    expect(status).toHaveAttribute("aria-busy", "true");
    expect(status).toHaveTextContent("chat.generatingImage");
  });

  it("announces generated image loading until the image loads", () => {
    render(
      <ImageGenPlaceholder
        jobId="job-1"
        status="completed"
        url="/generated/image.png"
        width={512}
        height={512}
      />,
    );

    const status = screen.getByRole("status", { name: "chat.loadingGeneratedImage" });
    expect(status).toHaveAttribute("aria-busy", "true");

    const image = screen.getByRole("img", { name: "chat.generatedImageAlt" });
    expect(image).toHaveAttribute("src", "/api/generated/image.png");
    expect(image).toHaveClass("opacity-0");

    fireEvent.load(image);

    expect(screen.queryByRole("status", { name: "chat.loadingGeneratedImage" })).not.toBeInTheDocument();
    expect(image).toHaveClass("opacity-100");
  });

  it("surfaces generated image load failures", () => {
    render(
      <ImageGenPlaceholder
        jobId="job-1"
        status="completed"
        url="/generated/missing.png"
      />,
    );

    const image = screen.getByRole("img", { name: "chat.generatedImageAlt" });
    fireEvent.error(image);

    const alert = screen.getByRole("alert", { name: "chat.generatedImageLoadFailed" });
    const detail = screen.getByText("chat.generatedImageLoadFailed");
    expect(alert).toHaveAttribute("aria-describedby", detail.id);
    expect(alert).toHaveTextContent("chat.generatedImageLoadFailed");
    expect(screen.queryByRole("status", { name: "chat.loadingGeneratedImage" })).not.toBeInTheDocument();
  });
});
