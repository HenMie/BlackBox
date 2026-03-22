import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { StickerPicker } from "@/components/sticker-picker";

// Mock the hooks that StickerPicker depends on
vi.mock("@/hooks/use-stickers", () => ({
  useStickerPacks: () => ({
    packs: [],
    loading: false,
    error: null,
    refresh: vi.fn(),
    createPack: vi.fn(),
    deletePack: vi.fn(),
  }),
  useStickerSearch: () => ({
    results: [],
    searching: false,
    search: vi.fn(),
  }),
  useStickerPackDetail: () => ({
    pack: null,
    loading: false,
    refresh: vi.fn(),
    addSticker: vi.fn(),
    removeSticker: vi.fn(),
  }),
}));

vi.mock("@/hooks/use-media", () => ({
  getMediaUrl: (id: string) => `/api/v1/media/${id}`,
}));

// Mock the dynamic import of api used inside StickerPicker's useEffect
vi.mock("@/lib/api", () => ({
  api: vi.fn().mockResolvedValue({ stickers: [] }),
}));

// Mock AddStickerDialog from sticker-grid (complex component with own dependencies)
vi.mock("@/components/sticker-grid", () => ({
  AddStickerDialog: () => null,
}));

describe("StickerPicker", () => {
  it("renders popover trigger button", () => {
    const onSelect = vi.fn();
    render(<StickerPicker onSelect={onSelect} />);

    // The trigger button should be rendered (it contains a Smile icon)
    const triggerButton = screen.getByRole("button");
    expect(triggerButton).toBeInTheDocument();
  });

  it("renders without crashing", () => {
    const onSelect = vi.fn();
    const { container } = render(<StickerPicker onSelect={onSelect} />);
    expect(container).toBeInTheDocument();
  });

  it("exposes an accessible trigger name", () => {
    render(<StickerPicker onSelect={vi.fn()} />);

    expect(screen.getByRole("button", { name: "manageStickers" })).toBeInTheDocument();
  });
});
