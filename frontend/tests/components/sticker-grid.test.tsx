import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StickerGrid } from "@/components/sticker-grid";

const state = vi.hoisted(() => ({
  packs: [] as Array<{ id: string; name: string; cover_url: string | null; created_at: string; updated_at: string }>,
  packDetails: {} as Record<string, { id: string; name: string; cover_url: string | null; created_at: string; updated_at: string; stickers: Array<{ id: string; media_asset_id: string; tags: string }> }>,
}));

const createPackMock = vi.fn();
const updatePackMock = vi.fn();
const deletePackMock = vi.fn(async (id: string) => {
  state.packs = state.packs.filter((pack) => pack.id !== id);
  delete state.packDetails[id];
});
const addStickerMock = vi.fn();
const deleteStickerMock = vi.fn();
const refreshActivePackMock = vi.fn();

vi.mock("@/hooks/use-stickers", () => ({
  useStickerPacks: () => ({
    packs: state.packs,
    createPack: createPackMock,
    updatePack: updatePackMock,
    deletePack: deletePackMock,
  }),
  useStickerPackDetail: (packId: string | null) => ({
    pack: packId ? state.packDetails[packId] ?? null : null,
    addSticker: addStickerMock,
    deleteSticker: deleteStickerMock,
    refresh: refreshActivePackMock,
  }),
}));

vi.mock("@/hooks/use-media", () => ({
  getMediaUrl: (id: string) => `/media/${id}`,
}));

vi.mock("@/components/file-uploader", () => ({
  FileUploader: () => <div data-testid="file-uploader" />,
}));

vi.mock("@/lib/api", () => ({
  api: vi.fn(),
}));

function resetState() {
  state.packs = [
    {
      id: "pack-1",
      name: "旅行贴纸",
      cover_url: null,
      created_at: "",
      updated_at: "",
    },
    {
      id: "pack-2",
      name: "日常贴纸",
      cover_url: null,
      created_at: "",
      updated_at: "",
    },
  ];
  state.packDetails = {
    "pack-1": {
      id: "pack-1",
      name: "旅行贴纸",
      cover_url: null,
      created_at: "",
      updated_at: "",
      stickers: [],
    },
  };
}

describe("StickerGrid", () => {
  beforeEach(() => {
    resetState();
    createPackMock.mockReset();
    updatePackMock.mockReset();
    deletePackMock.mockClear();
    addStickerMock.mockReset();
    deleteStickerMock.mockReset();
    refreshActivePackMock.mockReset();
  });

  it("resets the selected pack after deleting the active pack", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<StickerGrid />);

    await user.click(screen.getByRole("button", { name: /旅行贴纸/i }));
    expect(screen.getByRole("heading", { name: "旅行贴纸" })).toBeInTheDocument();

    const row = screen.getByRole("button", { name: /旅行贴纸/i });
    const deleteTrigger = row.querySelector("button");
    expect(deleteTrigger).not.toBeNull();

    await user.click(deleteTrigger!);
    rerender(<StickerGrid />);

    await waitFor(() => {
      expect(screen.getByText("selectOrCreatePack")).toBeInTheDocument();
    });
    expect(deletePackMock).toHaveBeenCalledWith("pack-1");
  });
});
