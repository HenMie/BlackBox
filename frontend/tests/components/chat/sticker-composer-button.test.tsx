import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { StickerComposerButton } from "@/components/chat/sticker-composer-button";

const mocks = vi.hoisted(() => ({
  addAttachment: vi.fn(),
}));

vi.mock("@assistant-ui/react", () => ({
  useAui: () => ({ composer: { addAttachment: mocks.addAttachment } }),
}));

vi.mock("@/components/sticker-picker", () => ({
  StickerPicker: ({ onSelect }: { onSelect: (sticker: Record<string, string>) => void }) => (
    <button
      type="button"
      onClick={() => onSelect({
        id: "sticker-1",
        pack_id: "pack-1",
        media_asset_id: "asset-1",
        tags: "hello",
        created_at: "2026-08-17T00:00:00Z",
      })}
    >
      choose sticker
    </button>
  ),
}));

describe("StickerComposerButton", () => {
  beforeEach(() => {
    mocks.addAttachment.mockReset();
    mocks.addAttachment.mockResolvedValue(undefined);
  });

  it("adds a structured sticker attachment to the assistant-ui composer", async () => {
    const user = userEvent.setup();
    render(<StickerComposerButton />);

    await user.click(screen.getByRole("button", { name: "choose sticker" }));

    expect(mocks.addAttachment).toHaveBeenCalledWith({
      id: "sticker:sticker-1",
      type: "sticker",
      name: "hello",
      contentType: "image/png",
      content: [
        {
          type: "data",
          name: "sticker",
          data: {
            sticker_id: "sticker-1",
            media_asset_id: "asset-1",
            tags: "hello",
          },
        },
      ],
    });
  });
});
