import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AddStickerDialog, StickerGrid } from "@/components/sticker-grid";
import type { MediaAsset } from "@/hooks/use-media";

const state = vi.hoisted(() => ({
  packs: [] as Array<{ id: string; name: string; cover_url: string | null; created_at: string; updated_at: string }>,
  packDetails: {} as Record<string, { id: string; name: string; cover_url: string | null; created_at: string; updated_at: string; stickers: Array<{ id: string; media_asset_id: string; tags: string }> }>,
  packsLoading: false,
  packsError: null as string | null,
  packLoading: false,
  packError: null as string | null,
}));

const createPackMock = vi.fn();
const updatePackMock = vi.fn();
const deletePackMock = vi.fn();
const addStickerMock = vi.fn();
const deleteStickerMock = vi.fn();
const refreshPacksMock = vi.fn();
const refreshActivePackMock = vi.fn();
const apiMock = vi.hoisted(() => vi.fn());

const uploadedAsset: MediaAsset = {
  id: "asset-1",
  filename: "sticker.png",
  mime_type: "image/png",
  size_bytes: 1000,
  width: 256,
  height: 256,
  duration_seconds: null,
  created_at: "2026-01-01T00:00:00Z",
};

vi.mock("@/hooks/use-stickers", () => ({
  useStickerPacks: () => ({
    packs: state.packs,
    loading: state.packsLoading,
    error: state.packsError,
    refresh: refreshPacksMock,
    createPack: createPackMock,
    updatePack: updatePackMock,
    deletePack: deletePackMock,
  }),
  useStickerPackDetail: (packId: string | null) => ({
    pack: packId ? state.packDetails[packId] ?? null : null,
    loading: state.packLoading,
    error: state.packError,
    addSticker: addStickerMock,
    deleteSticker: deleteStickerMock,
    refresh: refreshActivePackMock,
  }),
}));

vi.mock("@/hooks/use-media", () => ({
  getMediaUrl: (id: string) => `/media/${id}`,
}));

vi.mock("next-intl", () => ({
  useTranslations: () => {
    const t = (key: string, values?: Record<string, unknown>) => {
      if (typeof values?.name === "string") {
        return `${key}:${values.name}`;
      }
      return key;
    };
    t.rich = (key: string) => key;
    t.raw = (key: string) => key;
    return t;
  },
  useLocale: () => "zh-CN",
}));

vi.mock("@/components/file-uploader", () => ({
  FileUploader: ({ onUploaded }: { onUploaded: (asset: MediaAsset) => void }) => (
    <button type="button" onClick={() => onUploaded(uploadedAsset)}>
      upload-file
    </button>
  ),
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...actual,
    api: apiMock,
  };
});

function resetState() {
  state.packsLoading = false;
  state.packsError = null;
  state.packLoading = false;
  state.packError = null;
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
      stickers: [
        {
          id: "sticker-1",
          media_asset_id: "asset-existing",
          tags: "wave, hello",
        },
      ],
    },
  };
}

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return { promise, resolve, reject };
}

describe("StickerGrid", () => {
  beforeEach(() => {
    resetState();
    createPackMock.mockReset();
    createPackMock.mockImplementation(async (name: string) => {
      const pack = {
        id: "pack-new",
        name,
        cover_url: null,
        created_at: "",
        updated_at: "",
      };
      state.packs = [...state.packs, pack];
      state.packDetails[pack.id] = { ...pack, stickers: [] };
      return pack;
    });
    updatePackMock.mockReset();
    updatePackMock.mockResolvedValue(undefined);
    deletePackMock.mockClear();
    deletePackMock.mockImplementation(async (id: string) => {
      state.packs = state.packs.filter((pack) => pack.id !== id);
      delete state.packDetails[id];
    });
    addStickerMock.mockReset();
    addStickerMock.mockResolvedValue({});
    deleteStickerMock.mockReset();
    deleteStickerMock.mockResolvedValue(undefined);
    refreshPacksMock.mockReset();
    refreshPacksMock.mockImplementation(async () => {
      state.packsError = null;
    });
    refreshActivePackMock.mockReset();
    refreshActivePackMock.mockResolvedValue(undefined);
    apiMock.mockReset();
    apiMock.mockResolvedValue({ tags: ["happy", "wave"] });
  });

  it("resets the selected pack after deleting the active pack", async () => {
    const user = userEvent.setup();
    render(<StickerGrid />);

    await user.click(screen.getByRole("button", { name: "旅行贴纸" }));
    expect(screen.getByRole("heading", { name: "旅行贴纸" })).toBeInTheDocument();

    const deleteTrigger = screen.getByRole("button", { name: "deletePackFor:旅行贴纸" });
    expect(deleteTrigger).toHaveAttribute("title", "deletePackFor:旅行贴纸");

    await user.click(deleteTrigger);
    const dialog = await screen.findByRole("alertdialog");
    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    await waitFor(() => {
      expect(screen.getByText("selectOrCreatePack")).toBeInTheDocument();
    });
    expect(deletePackMock).toHaveBeenCalledWith("pack-1");
  });

  it("keeps the delete confirmation open and selected pack visible when deletion fails", async () => {
    const user = userEvent.setup();
    deletePackMock.mockRejectedValueOnce(new Error("pack still has linked shortcuts"));

    render(<StickerGrid />);

    await user.click(screen.getByRole("button", { name: "旅行贴纸" }));
    await user.click(screen.getByRole("button", { name: "deletePackFor:旅行贴纸" }));

    const dialog = await screen.findByRole("alertdialog");
    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    await waitFor(() => {
      expect(within(dialog).getByRole("alert", { name: "deletePackFailed" })).toHaveAccessibleDescription(
        "pack still has linked shortcuts",
      );
    });
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();

    await user.click(within(dialog).getByRole("button", { name: "cancel" }));
    expect(screen.getByRole("heading", { name: "旅行贴纸" })).toBeInTheDocument();
  });

  it("announces pack deletion while the confirmation request is running", async () => {
    const user = userEvent.setup();
    const deleteRequest = createDeferred<void>();
    deletePackMock.mockReturnValueOnce(deleteRequest.promise);

    render(<StickerGrid />);

    await user.click(screen.getByRole("button", { name: "旅行贴纸" }));
    await user.click(screen.getByRole("button", { name: "deletePackFor:旅行贴纸" }));

    const dialog = await screen.findByRole("alertdialog");
    const deleteButton = within(dialog).getByRole("button", { name: "delete" });
    expect(deleteButton).toHaveAttribute("title", "delete");
    await user.click(deleteButton);

    const deletingButton = await within(dialog).findByRole("button", { name: "deletingPack" });
    expect(deletingButton).toBeDisabled();
    expect(deletingButton).toHaveAttribute("aria-busy", "true");
    expect(deletingButton).toHaveAttribute("aria-live", "polite");
    expect(deletingButton).toHaveAttribute("aria-atomic", "true");
    expect(deletingButton).toHaveAttribute("title", "deletingPack");
    expect(deletingButton.querySelector(".animate-spin")).toHaveAttribute(
      "aria-hidden",
      "true",
    );
    expect(within(dialog).getByRole("button", { name: "cancel" })).toBeDisabled();
    await user.click(deletingButton);
    expect(deletePackMock).toHaveBeenCalledTimes(1);

    deleteRequest.reject(new Error("pack still has linked shortcuts"));

    await waitFor(() => {
      expect(within(dialog).getByRole("alert", { name: "deletePackFailed" })).toHaveAccessibleDescription(
        "pack still has linked shortcuts",
      );
    });
    await waitFor(() => {
      expect(within(dialog).getByRole("button", { name: "delete" })).not.toBeDisabled();
    });
  });

  it("names sticker delete controls by tag", async () => {
    const user = userEvent.setup();
    render(<StickerGrid />);

    await user.click(screen.getByRole("button", { name: "旅行贴纸" }));
    await user.click(screen.getByRole("button", { name: "deleteStickerFor:wave" }));

    await waitFor(() => {
      expect(deleteStickerMock).toHaveBeenCalledWith("sticker-1");
    });
  });

  it("announces sticker deletion while the request is running", async () => {
    const user = userEvent.setup();
    const deleteRequest = createDeferred<void>();
    deleteStickerMock.mockReturnValueOnce(deleteRequest.promise);

    render(<StickerGrid />);

    await user.click(screen.getByRole("button", { name: "旅行贴纸" }));
    await user.click(screen.getByRole("button", { name: "deleteStickerFor:wave" }));

    await waitFor(() => {
      expect(deleteStickerMock).toHaveBeenCalledWith("sticker-1");
    });
    const deletingButton = await screen.findByRole("button", { name: "deleting" });
    expect(deletingButton).toBeDisabled();
    expect(deletingButton).toHaveAttribute("aria-busy", "true");
    expect(deletingButton).toHaveAttribute("aria-live", "polite");
    expect(deletingButton).toHaveAttribute("aria-atomic", "true");
    expect(deletingButton.querySelector(".animate-spin")).toHaveAttribute(
      "aria-hidden",
      "true",
    );

    deleteRequest.resolve();

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "deleteStickerFor:wave" })).toBeInTheDocument();
    });
  });

  it("names sticker delete failures by action", async () => {
    const user = userEvent.setup();
    deleteStickerMock.mockRejectedValueOnce(new Error("sticker is still pinned"));

    render(<StickerGrid />);

    await user.click(screen.getByRole("button", { name: "旅行贴纸" }));
    await user.click(screen.getByRole("button", { name: "deleteStickerFor:wave" }));

    await waitFor(() => {
      expect(screen.getByRole("alert", { name: "deleteStickerFailed" })).toHaveAccessibleDescription(
        "sticker is still pinned",
      );
    });
  });

  it("marks pack creation busy, blocks duplicates, and shows the concrete failure", async () => {
    const user = userEvent.setup();
    let rejectCreate!: (reason?: unknown) => void;
    const createRequest = new Promise<never>((_, reject) => {
      rejectCreate = reject;
    });
    createPackMock.mockReturnValueOnce(createRequest);

    render(<StickerGrid />);

    await user.type(screen.getByRole("textbox", { name: "packName" }), "新分组");
    await user.click(screen.getByRole("button", { name: "createPack" }));

    const creatingButton = await screen.findByRole("button", { name: "creating" });
    expect(creatingButton).toHaveAttribute("title", "creating");
    expect(creatingButton).toBeDisabled();
    expect(creatingButton).toHaveAttribute("aria-busy", "true");
    expect(creatingButton).toHaveAttribute("aria-live", "polite");
    expect(creatingButton).toHaveAttribute("aria-atomic", "true");
    expect(creatingButton.querySelector(".animate-spin")).toHaveAttribute(
      "aria-hidden",
      "true",
    );
    await user.click(creatingButton);
    expect(createPackMock).toHaveBeenCalledTimes(1);

    rejectCreate(new Error("pack name already exists"));

    await waitFor(() => {
      expect(screen.getByRole("alert", { name: "createPackFailed" })).toHaveAccessibleDescription(
        "pack name already exists",
      );
    });
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "createPack" })).not.toBeDisabled();
    });
  });

  it("titles pack selection and pack header actions", async () => {
    const user = userEvent.setup();

    render(<StickerGrid />);

    const packButton = screen.getByRole("button", { name: "旅行贴纸" });
    expect(packButton).toHaveAttribute("title", "旅行贴纸");

    await user.click(packButton);

    expect(screen.getByRole("button", { name: "renamePack" })).toHaveAttribute(
      "title",
      "renamePack",
    );
    expect(screen.getByRole("button", { name: "addSticker" })).toHaveAttribute(
      "title",
      "addSticker",
    );
  });

  it("keeps the rename dialog open and names rename failures", async () => {
    const user = userEvent.setup();
    let rejectRename!: (reason?: unknown) => void;
    const renameRequest = new Promise<never>((_, reject) => {
      rejectRename = reject;
    });
    updatePackMock.mockReturnValueOnce(renameRequest);

    render(<StickerGrid />);

    await user.click(screen.getByRole("button", { name: "旅行贴纸" }));
    await user.click(screen.getByRole("button", { name: "renamePack" }));

    const dialog = await screen.findByRole("dialog");
    const nameInput = within(dialog).getByRole("textbox", { name: "packName" });
    expect(nameInput).toHaveAttribute("title", "packName");
    await user.clear(nameInput);
    await user.type(nameInput, "旅行改名");

    const saveButton = within(dialog).getByRole("button", { name: "save" });
    expect(saveButton).toHaveAttribute("title", "save");
    expect(within(dialog).getByRole("button", { name: "cancel" })).toHaveAttribute("title", "cancel");
    await user.click(saveButton);

    await waitFor(() => {
      const savingButton = within(dialog).getByRole("button", { name: "saving" });
      expect(savingButton).toHaveAttribute("aria-busy", "true");
      expect(savingButton).toHaveAttribute("title", "saving");
      expect(within(dialog).getByRole("button", { name: "cancel" })).toBeDisabled();
      expect(within(dialog).queryByRole("button", { name: "close" })).not.toBeInTheDocument();
    });
    await user.keyboard("{Escape}");
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    rejectRename(new Error("pack name locked"));

    await waitFor(() => {
      expect(within(dialog).getByRole("alert", { name: "renamePackFailed" })).toHaveAccessibleDescription(
        "pack name locked",
      );
    });
    expect(updatePackMock).toHaveBeenCalledWith("pack-1", "旅行改名");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("shows pack loading errors with a retry action", async () => {
    const user = userEvent.setup();
    state.packsError = "sticker service offline";

    render(<StickerGrid />);

    const alert = screen.getByRole("alert", { name: "loadPacksFailed" });
    expect(alert).toHaveAccessibleDescription("sticker service offline");
    expect(within(alert).getByRole("button", { name: "retryLoad" })).toHaveAttribute(
      "title",
      "retryLoad",
    );
    await user.click(within(alert).getByRole("button", { name: "retryLoad" }));

    expect(refreshPacksMock).toHaveBeenCalledTimes(1);
  });

  it("keeps the current pack visible when detail refresh fails", async () => {
    const user = userEvent.setup();
    state.packError = "pack detail offline";

    render(<StickerGrid />);

    await user.click(screen.getByRole("button", { name: "旅行贴纸" }));

    expect(screen.getByRole("heading", { name: "旅行贴纸" })).toBeInTheDocument();
    expect(screen.getByAltText("wave, hello")).toBeInTheDocument();

    const alert = screen.getByRole("alert", { name: "loadPackFailed" });
    expect(alert).toHaveAccessibleDescription("pack detail offline");
    expect(within(alert).getByRole("button", { name: "retryLoad" })).toHaveAttribute(
      "title",
      "retryLoad",
    );

    await user.click(within(alert).getByRole("button", { name: "retryLoad" }));

    expect(refreshActivePackMock).toHaveBeenCalledTimes(1);
  });

  it("keeps the add sticker dialog open when auto-tagging or saving fails", async () => {
    const user = userEvent.setup();
    const onAdd = vi.fn().mockRejectedValueOnce(new Error("sticker quota reached"));
    apiMock.mockRejectedValueOnce(new Error("auto tag unavailable"));

    render(<AddStickerDialog open onOpenChange={vi.fn()} onAdd={onAdd} />);

    expect(screen.getByRole("button", { name: "cancel" })).toHaveAttribute("title", "cancel");
    expect(screen.getByRole("button", { name: "add" })).toHaveAttribute("title", "add");

    await user.click(screen.getByRole("button", { name: "upload-file" }));

    await waitFor(() => {
      expect(screen.getByRole("alert", { name: "autoTagFailed" })).toHaveAccessibleDescription(
        "auto tag unavailable",
      );
    });

    const tagsInput = screen.getByRole("textbox", { name: "label" });
    expect(tagsInput).toHaveAttribute("title", "label");
    await user.type(tagsInput, "manual, tag");
    await user.click(screen.getByRole("button", { name: "add" }));

    expect(await screen.findByRole("alert", { name: "addStickerFailed" })).toHaveAccessibleDescription(
      "sticker quota reached",
    );
    expect(onAdd).toHaveBeenCalledWith("asset-1", "manual, tag");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("announces auto-tagging while tag generation is pending", async () => {
    const user = userEvent.setup();
    let resolveAutoTag!: (value: { tags: string[] }) => void;
    apiMock.mockReturnValueOnce(new Promise((resolve) => {
      resolveAutoTag = resolve;
    }));

    render(<AddStickerDialog open onOpenChange={vi.fn()} onAdd={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "upload-file" }));

    const status = screen.getByRole("status", { name: "autoTagging" });
    expect(status).toHaveAttribute("aria-busy", "true");
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(status).toHaveAttribute("aria-atomic", "true");
    expect(status.querySelector(".animate-spin")).toHaveAttribute(
      "aria-hidden",
      "true",
    );

    resolveAutoTag({ tags: ["happy", "wave"] });

    await waitFor(() => {
      expect(screen.getByRole("textbox", { name: "label" })).toHaveValue("happy, wave");
    });
  });

  it("locks the add sticker dialog while saving", async () => {
    const user = userEvent.setup();
    const onOpenChange = vi.fn();
    const pendingAdd = createDeferred<unknown>();
    const onAdd = vi.fn().mockReturnValueOnce(pendingAdd.promise);

    render(<AddStickerDialog open onOpenChange={onOpenChange} onAdd={onAdd} />);

    await user.click(screen.getByRole("button", { name: "upload-file" }));
    await waitFor(() => {
      expect(screen.getByRole("textbox", { name: "label" })).toHaveValue("happy, wave");
    });

    await user.click(screen.getByRole("button", { name: "add" }));

    await waitFor(() => {
      const addingButton = screen.getByRole("button", { name: "adding" });
      expect(addingButton).toHaveAttribute("aria-busy", "true");
      expect(addingButton).toHaveAttribute("aria-live", "polite");
      expect(addingButton).toHaveAttribute("aria-atomic", "true");
      expect(addingButton).toHaveAttribute("title", "adding");
      expect(addingButton.querySelector(".animate-spin")).toHaveAttribute(
        "aria-hidden",
        "true",
      );
      expect(screen.getByRole("button", { name: "cancel" })).toBeDisabled();
      expect(screen.queryByRole("button", { name: "close" })).not.toBeInTheDocument();
    });
    await user.keyboard("{Escape}");
    expect(onOpenChange).not.toHaveBeenCalledWith(false);

    pendingAdd.resolve({});

    await waitFor(() => {
      expect(onOpenChange).toHaveBeenCalledWith(false);
    });
    expect(onAdd).toHaveBeenCalledWith("asset-1", "happy, wave");
  });
});
