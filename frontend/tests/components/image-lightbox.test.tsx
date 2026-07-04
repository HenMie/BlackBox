import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ImageLightbox } from "@/components/image-lightbox";

describe("ImageLightbox", () => {
  const images = [
    { src: "/one.png", alt: "First screenshot" },
    { src: "/two.png", alt: "Second screenshot" },
    { src: "/three.png", alt: "Third screenshot" },
  ];

  it("exposes preview controls by role and name", () => {
    render(
      <ImageLightbox
        images={images}
        index={1}
        open
        onClose={vi.fn()}
        onIndexChange={vi.fn()}
      />,
    );

    expect(screen.getByRole("dialog", { name: "Image preview" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Close image preview" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous image" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Next image" })).toBeInTheDocument();
  });

  it("keeps close and navigation actions distinct", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    const onIndexChange = vi.fn();

    render(
      <ImageLightbox
        images={images}
        index={1}
        open
        onClose={onClose}
        onIndexChange={onIndexChange}
      />,
    );

    await user.click(screen.getByRole("button", { name: "Previous image" }));
    await user.click(screen.getByRole("button", { name: "Next image" }));
    await user.click(screen.getByRole("button", { name: "Close image preview" }));

    expect(onIndexChange).toHaveBeenNthCalledWith(1, 0);
    expect(onIndexChange).toHaveBeenNthCalledWith(2, 2);
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
