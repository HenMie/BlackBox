import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StickerPicker } from "@/components/sticker-picker";

const mocks = vi.hoisted(() => ({
  packs: [] as Array<{
    id: string;
    name: string;
    cover_url: string | null;
    created_at: string;
    updated_at: string;
  }>,
  createPack: vi.fn(),
  addStickerToPack: vi.fn(),
  searchResults: [] as Array<{
    id: string;
    pack_id: string;
    media_asset_id: string;
    tags: string;
    created_at: string;
  }>,
  search: vi.fn(),
  searchError: null as string | null,
  api: vi.fn(),
}));

vi.mock("@/hooks/use-stickers", () => ({
  useStickerPacks: () => ({
    packs: mocks.packs,
    loading: false,
    error: null,
    refresh: vi.fn(),
    createPack: mocks.createPack,
    deletePack: vi.fn(),
  }),
  useStickerSearch: () => ({
    results: mocks.searchResults,
    searching: false,
    error: mocks.searchError,
    search: mocks.search,
  }),
  useStickerPackDetail: () => ({
    pack: null,
    loading: false,
    refresh: vi.fn(),
    addSticker: vi.fn(),
    addStickerToPack: mocks.addStickerToPack,
    removeSticker: vi.fn(),
  }),
}));

vi.mock("@/hooks/use-media", () => ({
  getMediaUrl: (id: string) => `/api/v1/media/${id}`,
}));

vi.mock("@/lib/api", () => ({
  api: mocks.api,
}));

vi.mock("@/components/sticker-grid", () => ({
  AddStickerDialog: ({
    open,
    onOpenChange,
    onAdd,
  }: {
    open: boolean;
    onOpenChange: (open: boolean) => void;
    onAdd: (mediaAssetId: string, tags: string) => Promise<unknown>;
  }) =>
    open ? (
      <button
        type="button"
        onClick={async () => {
          await onAdd("asset-quick", "happy, wave");
          onOpenChange(false);
        }}
      >
        confirm-quick-upload
      </button>
    ) : null,
}));

function makePack(id: string, name = "Pack") {
  return {
    id,
    name,
    cover_url: null,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
}

function makeSticker(packId: string) {
  return {
    id: "sticker-1",
    pack_id: packId,
    media_asset_id: "asset-quick",
    tags: "happy, wave",
    created_at: "2026-01-01T00:00:00Z",
  };
}

async function openQuickUpload() {
  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name: "manageStickers" }));
  await user.click(await screen.findByRole("button", { name: "quickUpload" }));
  await user.click(await screen.findByRole("button", { name: "confirm-quick-upload" }));
}

describe("StickerPicker", () => {
  beforeEach(() => {
    mocks.packs = [];
    mocks.createPack.mockReset();
    mocks.createPack.mockResolvedValue(makePack("pack-new", "defaultPackName"));
    mocks.addStickerToPack.mockReset();
    mocks.addStickerToPack.mockResolvedValue(makeSticker("pack-new"));
    mocks.searchResults = [];
    mocks.search.mockReset();
    mocks.searchError = null;
    mocks.api.mockReset();
    mocks.api.mockResolvedValue({ stickers: [] });
  });

  it("exposes an accessible trigger name", () => {
    render(<StickerPicker onSelect={vi.fn()} />);

    expect(screen.getByRole("button", { name: "manageStickers" })).toBeInTheDocument();
  });

  it("creates a default pack before quick uploading when no pack exists", async () => {
    render(<StickerPicker onSelect={vi.fn()} />);

    await openQuickUpload();

    await waitFor(() => {
      expect(mocks.createPack).toHaveBeenCalledWith("defaultPackName");
    });
    expect(mocks.addStickerToPack).toHaveBeenCalledWith(
      "pack-new",
      "asset-quick",
      "happy, wave",
    );
  });

  it("shows a concrete pack load failure and lets the user retry", async () => {
    const user = userEvent.setup();
    mocks.packs = [makePack("pack-existing", "Daily")];
    mocks.api
      .mockRejectedValueOnce(new Error("pack storage offline"))
      .mockResolvedValueOnce({ stickers: [makeSticker("pack-existing")] });

    render(<StickerPicker onSelect={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "manageStickers" }));

    const alert = await screen.findByRole("alert", { name: "loadPackFailed" });
    const detail = screen.getByText("pack storage offline");
    const retryButton = screen.getByRole("button", { name: "retryLoad" });

    expect(alert).toHaveAttribute("aria-describedby", detail.id);
    expect(retryButton).toHaveAttribute("title", "retryLoad");

    await user.click(retryButton);

    expect(await screen.findByAltText("happy, wave")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(mocks.api).toHaveBeenCalledTimes(2);
  });

  it("shows a concrete search failure and retries the current query", async () => {
    const user = userEvent.setup();
    mocks.searchError = "search index offline";

    render(<StickerPicker onSelect={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "manageStickers" }));
    await user.type(screen.getByLabelText("searchPlaceholder"), "wave");

    const alert = await screen.findByRole("alert", { name: "searchFailed" });
    const detail = screen.getByText("search index offline");
    const retryButton = screen.getByRole("button", { name: "retryLoad" });

    expect(alert).toHaveAttribute("aria-describedby", detail.id);
    expect(retryButton).toHaveAttribute("title", "retryLoad");

    mocks.search.mockClear();
    await user.click(retryButton);

    expect(mocks.search).toHaveBeenCalledWith("wave");
  });

  it("keeps retained search results visible under a search failure", async () => {
    const user = userEvent.setup();
    mocks.searchError = "search index offline";
    mocks.searchResults = [makeSticker("pack-existing")];

    render(<StickerPicker onSelect={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "manageStickers" }));
    await user.type(screen.getByLabelText("searchPlaceholder"), "wave");

    const alert = await screen.findByRole("alert", { name: "searchFailed" });
    const detail = screen.getByText("search index offline");

    expect(alert).toHaveAttribute("aria-describedby", detail.id);
    expect(screen.getByAltText("happy, wave")).toBeInTheDocument();
  });

  it("titles pack tabs and exposes the active pack state", async () => {
    const user = userEvent.setup();
    mocks.packs = [makePack("pack-daily", "Daily"), makePack("pack-favorites", "Favorites")];

    render(<StickerPicker onSelect={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "manageStickers" }));

    const dailyPack = await screen.findByRole("button", { name: "Daily" });
    const favoritesPack = screen.getByRole("button", { name: "Favorites" });

    expect(dailyPack).toHaveAttribute("title", "Daily");
    expect(dailyPack).toHaveAttribute("aria-pressed", "true");
    expect(favoritesPack).toHaveAttribute("title", "Favorites");
    expect(favoritesPack).toHaveAttribute("aria-pressed", "false");

    await user.click(favoritesPack);

    expect(dailyPack).toHaveAttribute("aria-pressed", "false");
    expect(favoritesPack).toHaveAttribute("aria-pressed", "true");
  });

  it("quick uploads into the first available pack without creating another pack", async () => {
    mocks.packs = [makePack("pack-existing", "Daily")];
    mocks.addStickerToPack.mockResolvedValue(makeSticker("pack-existing"));

    render(<StickerPicker onSelect={vi.fn()} />);

    await openQuickUpload();

    expect(mocks.createPack).not.toHaveBeenCalled();
    await waitFor(() => {
      expect(mocks.addStickerToPack).toHaveBeenCalledWith(
        "pack-existing",
        "asset-quick",
        "happy, wave",
      );
    });
  });
});
