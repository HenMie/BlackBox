import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { ChatInput } from "@/components/chat/chat-input";

// Mock Tiptap since it requires browser APIs that jsdom may not fully support
vi.mock("@tiptap/react", () => ({
  useEditor: () => ({
    getText: () => "",
    commands: { clearContent: vi.fn() },
  }),
  EditorContent: ({ editor }: { editor: unknown }) => (
    <div data-testid="tiptap-editor">Tiptap Editor</div>
  ),
}));

vi.mock("@tiptap/starter-kit", () => ({
  default: { configure: () => ({}) },
}));

vi.mock("@tiptap/extension-placeholder", () => ({
  default: { configure: () => ({}) },
}));

// Mock next/dynamic to use React.lazy + Suspense (works with vitest async resolution)
vi.mock("next/dynamic", () => {
  const React = require("react");
  return {
    default: (loader: () => Promise<{ default: React.ComponentType }>) => {
      const LazyComp = React.lazy(loader);
      return function DynamicWrapper(props: Record<string, unknown>) {
        return React.createElement(
          React.Suspense,
          { fallback: null },
          React.createElement(LazyComp, props),
        );
      };
    },
  };
});

// Mock StickerPicker (it uses dynamic imports internally)
vi.mock("@/components/sticker-picker", () => ({
  StickerPicker: ({ onSelect }: { onSelect: (s: unknown) => void }) => (
    <button data-testid="sticker-picker">Sticker</button>
  ),
}));

// Mock useMediaUpload
vi.mock("@/hooks/use-media", () => ({
  useMediaUpload: () => ({
    upload: vi.fn(),
    uploading: false,
  }),
  getMediaUrl: (id: string) => `/api/v1/media/${id}`,
}));

describe("ChatInput", () => {
  it("renders the Tiptap editor area", () => {
    const onSend = vi.fn();
    render(<ChatInput onSend={onSend} />);

    expect(screen.getByTestId("tiptap-editor")).toBeInTheDocument();
  });

  it("renders without crashing and shows send button", () => {
    const onSend = vi.fn();
    render(<ChatInput onSend={onSend} />);

    // The send button (icon button with Send icon) should be present
    // There should be multiple buttons: file upload, sticker, send
    const buttons = screen.getAllByRole("button");
    expect(buttons.length).toBeGreaterThanOrEqual(2);
  });

  it("shows the upload button (Paperclip icon)", () => {
    const onSend = vi.fn();
    render(<ChatInput onSend={onSend} />);

    // The hidden file input should exist
    const fileInput = document.querySelector('input[type="file"]');
    expect(fileInput).toBeInTheDocument();
  });

  it("shows the sticker picker trigger", async () => {
    const onSend = vi.fn();
    render(<ChatInput onSend={onSend} />);

    expect(await screen.findByTestId("sticker-picker")).toBeInTheDocument();
  });
});
