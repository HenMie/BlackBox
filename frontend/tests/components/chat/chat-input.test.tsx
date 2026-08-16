import { beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import React from "react";
import { ChatInput } from "@/components/chat/chat-input";

type EditorOptions = {
  onUpdate?: (args: { editor: { getText: () => string } }) => void;
  editorProps?: {
    handlePaste?: (view: unknown, event: ClipboardEvent) => boolean;
  };
};

const mockUpload = vi.hoisted(() => vi.fn());
const mockToastError = vi.hoisted(() => vi.fn());
const mockMediaUploadState = vi.hoisted(() => ({ uploading: false }));
let latestEditorOptions: EditorOptions | null = null;
let mockEditorText = "";
const mockClearContent = vi.hoisted(() => vi.fn());
const mockSetEditable = vi.hoisted(() => vi.fn());
type ClipboardItemMock = {
  kind: "file" | "string";
  getAsFile: () => File | null;
};

// Mock Tiptap since it requires browser APIs that jsdom may not fully support
vi.mock("@tiptap/react", () => ({
  useEditor: (options: EditorOptions) => {
    latestEditorOptions = options;
    return {
      getText: () => mockEditorText,
      commands: {
        clearContent: () => {
          mockEditorText = "";
          mockClearContent();
        },
      },
      setEditable: mockSetEditable,
    };
  },
  EditorContent: () => (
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

// Mock StickerPicker (it uses dynamic imports internally)
vi.mock("@/components/sticker-picker", () => ({
  StickerPicker: () => <button data-testid="sticker-picker">Sticker</button>,
}));

vi.mock("sonner", () => ({
  toast: {
    error: mockToastError,
  },
}));

// Mock useMediaUpload
vi.mock("@/hooks/use-media", () => ({
  useMediaUpload: () => ({
    upload: async (file: File) => {
      const result = await mockUpload(file);
      if (result && typeof result === "object" && "ok" in result) {
        return result.ok ? result.asset : null;
      }
      return result;
    },
    uploadWithResult: async (file: File) => {
      const result = await mockUpload(file);
      if (result && typeof result === "object" && "ok" in result) {
        return result;
      }
      if (result) {
        return { ok: true, asset: result };
      }
      return { ok: false, error: "upload failed in test" };
    },
    uploading: mockMediaUploadState.uploading,
  }),
  getMediaUrl: (id: string) => `/api/v1/media/${id}`,
}));

function createMediaAsset(id: string, filename: string, mimeType: string) {
  return {
    id,
    filename,
    mime_type: mimeType,
    file_size: 10,
    checksum: "checksum",
    width: null,
    height: null,
    created_at: "2026-02-28T00:00:00Z",
  };
}

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

function createClipboardData({
  items = [],
  files = [],
}: {
  items?: ClipboardItemMock[];
  files?: File[];
}): DataTransfer {
  const clipboardFiles = files as unknown as FileList;
  return { items, files: clipboardFiles } as unknown as DataTransfer;
}

function createFileItem(file: File): ClipboardItemMock {
  return {
    kind: "file",
    getAsFile: () => file,
  };
}

function createStringItem(): ClipboardItemMock {
  return {
    kind: "string",
    getAsFile: () => null,
  };
}

async function triggerPaste(event: ClipboardEvent) {
  const handlePaste = latestEditorOptions?.editorProps?.handlePaste;
  let handled = false;
  await act(async () => {
    handled = handlePaste?.({}, event) ?? false;
  });
  return handled;
}

function setComposerText(value: string) {
  mockEditorText = value;
  act(() => {
    latestEditorOptions?.onUpdate?.({
      editor: { getText: () => mockEditorText },
    });
  });
}

describe("ChatInput", () => {
  beforeEach(() => {
    latestEditorOptions = null;
    mockEditorText = "";
    mockClearContent.mockReset();
    mockSetEditable.mockReset();
    mockUpload.mockReset();
    mockToastError.mockReset();
    mockMediaUploadState.uploading = false;
  });

  it("clears the submitted draft only after the server accepts it", async () => {
    const user = userEvent.setup();
    const acceptance = createDeferred<{ status: "accepted" }>();
    const onSend = vi.fn().mockResolvedValue({ acceptance: acceptance.promise });
    render(<ChatInput onSend={onSend} />);
    setComposerText("Hello Alice");

    await user.click(screen.getByRole("button", { name: "send" }));

    expect(onSend).toHaveBeenCalledWith({ content: "Hello Alice" });
    await user.click(screen.getByRole("button", { name: "sendingMessage" }));
    expect(onSend).toHaveBeenCalledOnce();
    expect(mockClearContent).not.toHaveBeenCalled();
    expect(mockSetEditable).toHaveBeenCalledWith(false);
    expect(screen.getByRole("button", { name: "sendingMessage" })).toBeDisabled();

    acceptance.resolve({ status: "accepted" });

    await waitFor(() => {
      expect(mockClearContent).toHaveBeenCalledOnce();
      expect(mockSetEditable).toHaveBeenLastCalledWith(true);
    });
  });

  it("keeps the draft and attachments when the server rejects the send", async () => {
    const user = userEvent.setup();
    const acceptance = createDeferred<{
      status: "rejected";
      error: string;
    }>();
    const onSend = vi.fn().mockResolvedValue({ acceptance: acceptance.promise });
    mockUpload.mockResolvedValueOnce(
      createMediaAsset("asset-draft", "draft.txt", "text/plain"),
    );
    render(<ChatInput onSend={onSend} />);
    setComposerText("Keep this draft");
    const file = new File(["draft"], "draft.txt", { type: "text/plain" });
    await triggerPaste({
      clipboardData: createClipboardData({ items: [createFileItem(file)] }),
      preventDefault: vi.fn(),
    } as unknown as ClipboardEvent);
    expect(await screen.findByText("draft.txt")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "send" }));
    acceptance.resolve({ status: "rejected", error: "network unavailable" });

    await waitFor(() => {
      expect(mockSetEditable).toHaveBeenLastCalledWith(true);
      expect(screen.getByRole("button", { name: "send" })).toBeEnabled();
    });
    expect(mockClearContent).not.toHaveBeenCalled();
    expect(screen.getByText("draft.txt")).toBeInTheDocument();
    expect(onSend).toHaveBeenCalledWith({
      content: "Keep this draft",
      media_asset_ids: ["asset-draft"],
    });
  });

  it("renders the Tiptap editor area", () => {
    const onSend = vi.fn();
    render(<ChatInput onSend={onSend} />);

    expect(screen.getByTestId("tiptap-editor")).toBeInTheDocument();
    const composer = screen.getByTestId("chat-composer-shell");
    expect(composer).toBeInTheDocument();
    expect(composer).toHaveClass("chat-composer-surface");
    expect(composer.className).toContain("grid-cols-[auto_minmax(0,1fr)_auto]");
  });

  it("renders without crashing and shows send button", () => {
    const onSend = vi.fn();
    render(<ChatInput onSend={onSend} />);

    expect(screen.getByRole("button", { name: "send" })).toHaveAttribute(
      "title",
      "send",
    );
    expect(screen.getAllByRole("button").length).toBeGreaterThanOrEqual(2);
  });

  it("replaces send with an accessible stop action while generating", () => {
    const onStop = vi.fn();

    render(<ChatInput onSend={vi.fn()} onStop={onStop} generating disabled />);

    expect(screen.queryByRole("button", { name: "send" })).not.toBeInTheDocument();
    const stopButton = screen.getByRole("button", { name: "stopGenerating" });
    expect(stopButton).toHaveAttribute("title", "stopGenerating");

    fireEvent.click(stopButton);

    expect(onStop).toHaveBeenCalledOnce();
  });

  it("names the memory drawer trigger", () => {
    render(
      <ChatInput onSend={vi.fn()} characterId="char-1" onMemoryOpen={vi.fn()} />,
    );

    expect(screen.getByRole("button", { name: "promptInspector.memory" })).toHaveAttribute(
      "title",
      "promptInspector.memory",
    );
  });

  it("shows the upload button and hidden file input", () => {
    const onSend = vi.fn();
    render(<ChatInput onSend={onSend} />);

    const fileInput = document.querySelector('input[type="file"]');
    expect(fileInput).toBeInTheDocument();
  });

  it("explains why sending is unavailable while attachments upload", () => {
    mockMediaUploadState.uploading = true;

    render(<ChatInput onSend={vi.fn()} />);

    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("uploadingAttachmentsStatus");
    expect(status).toHaveAttribute("aria-busy", "true");
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(status).toHaveAttribute("aria-atomic", "true");

    const attachButton = screen.getByRole("button", { name: "uploadingAttachments" });
    expect(attachButton).toBeDisabled();
    expect(attachButton).toHaveAttribute("aria-busy", "true");
    expect(attachButton).toHaveAttribute("aria-describedby", status.id);
    expect(attachButton.querySelector(".animate-spin")).toHaveAttribute("aria-hidden", "true");

    const sendButton = screen.getByRole("button", { name: "send" });
    expect(sendButton).toBeDisabled();
    expect(sendButton).toHaveAttribute("aria-describedby", status.id);
  });

  it("shows the sticker picker trigger", async () => {
    const onSend = vi.fn();
    render(<ChatInput onSend={onSend} />);

    expect(await screen.findByTestId("sticker-picker")).toBeInTheDocument();
  });

  it("uploads pasted files and shows attachment", async () => {
    mockUpload.mockResolvedValueOnce(
      createMediaAsset("asset-1", "pasted-note.txt", "text/plain"),
    );
    render(<ChatInput onSend={vi.fn()} />);

    expect(latestEditorOptions?.editorProps?.handlePaste).toBeTypeOf("function");

    const pastedFile = new File(["hello"], "pasted-note.txt", {
      type: "text/plain",
    });
    const event = {
      clipboardData: createClipboardData({ items: [createFileItem(pastedFile)] }),
      preventDefault: vi.fn(),
    } as unknown as ClipboardEvent;

    const handled = await triggerPaste(event);
    expect(handled).toBe(false);
    expect(event.preventDefault).not.toHaveBeenCalled();

    await waitFor(() => {
      expect(mockUpload).toHaveBeenCalledWith(pastedFile);
    });
    expect(await screen.findByText("pasted-note.txt")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "removeAttachment:pasted-note.txt" })).toBeInTheDocument();
  });

  it("clears draft attachments when the conversation changes", async () => {
    mockUpload.mockResolvedValueOnce(
      createMediaAsset("asset-conv-1", "conv-one.txt", "text/plain"),
    );
    const onSend = vi.fn();
    const { rerender } = render(<ChatInput key="conv-1" onSend={onSend} conversationId="conv-1" />);

    const pastedFile = new File(["conv-one"], "conv-one.txt", {
      type: "text/plain",
    });
    await triggerPaste({
      clipboardData: createClipboardData({ items: [createFileItem(pastedFile)] }),
      preventDefault: vi.fn(),
    } as unknown as ClipboardEvent);

    expect(await screen.findByText("conv-one.txt")).toBeInTheDocument();

    rerender(<ChatInput key="conv-2" onSend={onSend} conversationId="conv-2" />);

    await waitFor(() => {
      expect(screen.queryByText("conv-one.txt")).not.toBeInTheDocument();
    });
  });

  it("ignores pasted upload completions after the conversation changes", async () => {
    const staleUpload = createDeferred<ReturnType<typeof createMediaAsset> | null>();
    mockUpload.mockImplementationOnce(() => staleUpload.promise);
    const onSend = vi.fn();
    const { rerender } = render(<ChatInput key="conv-1" onSend={onSend} conversationId="conv-1" />);

    const pastedFile = new File(["late"], "late-upload.txt", {
      type: "text/plain",
    });
    await triggerPaste({
      clipboardData: createClipboardData({ items: [createFileItem(pastedFile)] }),
      preventDefault: vi.fn(),
    } as unknown as ClipboardEvent);

    await waitFor(() => {
      expect(mockUpload).toHaveBeenCalledWith(pastedFile);
    });

    rerender(<ChatInput key="conv-2" onSend={onSend} conversationId="conv-2" />);

    await act(async () => {
      staleUpload.resolve(createMediaAsset("asset-late", "late-upload.txt", "text/plain"));
      await staleUpload.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(screen.queryByText("late-upload.txt")).not.toBeInTheDocument();
    expect(mockToastError).not.toHaveBeenCalled();
  });

  it("names attachment remove buttons by filename", async () => {
    mockUpload
      .mockResolvedValueOnce(createMediaAsset("asset-10", "first.txt", "text/plain"))
      .mockResolvedValueOnce(createMediaAsset("asset-11", "second.txt", "text/plain"));
    render(<ChatInput onSend={vi.fn()} />);

    const firstFile = new File(["first"], "first.txt", { type: "text/plain" });
    const secondFile = new File(["second"], "second.txt", { type: "text/plain" });
    await triggerPaste({
      clipboardData: createClipboardData({
        items: [createFileItem(firstFile), createFileItem(secondFile)],
      }),
      preventDefault: vi.fn(),
    } as unknown as ClipboardEvent);

    expect(await screen.findByText("first.txt")).toBeInTheDocument();
    expect(await screen.findByText("second.txt")).toBeInTheDocument();

    const firstRemoveButton = screen.getByRole("button", {
      name: "removeAttachment:first.txt",
    });
    expect(firstRemoveButton).toBeInTheDocument();
    expect(firstRemoveButton).toHaveClass("size-7", "focus-visible:opacity-100");
    firstRemoveButton.focus();
    expect(document.activeElement).toBe(firstRemoveButton);

    fireEvent.click(screen.getByRole("button", { name: "removeAttachment:second.txt" }));

    expect(screen.getByText("first.txt")).toBeInTheDocument();
    expect(screen.queryByText("second.txt")).not.toBeInTheDocument();
  });

  it("keeps default paste behavior when clipboard has text and file", async () => {
    mockUpload.mockResolvedValueOnce(
      createMediaAsset("asset-2", "clip.png", "image/png"),
    );
    render(<ChatInput onSend={vi.fn()} />);

    const pastedFile = new File(["img"], "clip.png", { type: "image/png" });
    const event = {
      clipboardData: createClipboardData({
        items: [createStringItem(), createFileItem(pastedFile)],
      }),
      preventDefault: vi.fn(),
    } as unknown as ClipboardEvent;

    const handled = await triggerPaste(event);
    expect(handled).toBe(false);
    expect(event.preventDefault).not.toHaveBeenCalled();

    await waitFor(() => {
      expect(mockUpload).toHaveBeenCalledWith(pastedFile);
    });
  });

  it("shows the concrete toast error when pasted file upload fails", async () => {
    mockUpload.mockResolvedValueOnce({
      ok: false,
      error: "media upload rejected",
    });
    render(<ChatInput onSend={vi.fn()} />);

    const pastedFile = new File(["bad"], "failed.txt", { type: "text/plain" });
    const event = {
      clipboardData: createClipboardData({ items: [createFileItem(pastedFile)] }),
      preventDefault: vi.fn(),
    } as unknown as ClipboardEvent;

    const handled = await triggerPaste(event);
    expect(handled).toBe(false);

    await waitFor(() => {
      expect(mockUpload).toHaveBeenCalledWith(pastedFile);
    });
    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalledWith("media upload rejected");
    });
  });

  it("shows thrown upload errors and keeps the upload queue usable", async () => {
    mockUpload
      .mockRejectedValueOnce(new Error("media worker crashed"))
      .mockResolvedValueOnce(createMediaAsset("asset-queued", "queued.txt", "text/plain"));
    render(<ChatInput onSend={vi.fn()} />);

    const failedFile = new File(["bad"], "crash.txt", { type: "text/plain" });
    await triggerPaste({
      clipboardData: createClipboardData({ items: [createFileItem(failedFile)] }),
      preventDefault: vi.fn(),
    } as unknown as ClipboardEvent);

    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalledWith("media worker crashed");
    });

    const queuedFile = new File(["queued"], "queued.txt", { type: "text/plain" });
    await triggerPaste({
      clipboardData: createClipboardData({ items: [createFileItem(queuedFile)] }),
      preventDefault: vi.fn(),
    } as unknown as ClipboardEvent);

    await waitFor(() => {
      expect(screen.getByText("queued.txt")).toBeInTheDocument();
    });
  });

  it("ignores non-file paste content", async () => {
    render(<ChatInput onSend={vi.fn()} />);

    const event = {
      clipboardData: createClipboardData({ items: [createStringItem()] }),
      preventDefault: vi.fn(),
    } as unknown as ClipboardEvent;

    const handled = await triggerPaste(event);
    expect(handled).toBe(false);
    expect(mockUpload).not.toHaveBeenCalled();
    expect(event.preventDefault).not.toHaveBeenCalled();
  });

  it("falls back to clipboardData.files when clipboard items are empty", async () => {
    mockUpload.mockResolvedValueOnce(
      createMediaAsset("asset-3", "fallback.txt", "text/plain"),
    );
    render(<ChatInput onSend={vi.fn()} />);

    const pastedFile = new File(["fallback"], "fallback.txt", {
      type: "text/plain",
    });
    const event = {
      clipboardData: createClipboardData({ items: [], files: [pastedFile] }),
      preventDefault: vi.fn(),
    } as unknown as ClipboardEvent;

    const handled = await triggerPaste(event);
    expect(handled).toBe(false);

    await waitFor(() => {
      expect(mockUpload).toHaveBeenCalledWith(pastedFile);
    });
  });

  it("queues upload batches to avoid overlapping paste uploads", async () => {
    const firstUpload = createDeferred<ReturnType<typeof createMediaAsset> | null>();
    mockUpload
      .mockImplementationOnce(() => firstUpload.promise)
      .mockResolvedValueOnce(createMediaAsset("asset-5", "second.txt", "text/plain"));

    render(<ChatInput onSend={vi.fn()} />);
    const attachButton = screen.getByRole("button", { name: "uploadFile" });

    const firstFile = new File(["first"], "first.txt", { type: "text/plain" });
    const secondFile = new File(["second"], "second.txt", { type: "text/plain" });

    await triggerPaste({
      clipboardData: createClipboardData({ items: [createFileItem(firstFile)] }),
      preventDefault: vi.fn(),
    } as unknown as ClipboardEvent);
    await triggerPaste({
      clipboardData: createClipboardData({ items: [createFileItem(secondFile)] }),
      preventDefault: vi.fn(),
    } as unknown as ClipboardEvent);

    await waitFor(() => {
      expect(mockUpload).toHaveBeenCalledTimes(1);
    });
    expect(mockUpload).toHaveBeenNthCalledWith(1, firstFile);
    expect(attachButton).toBeDisabled();

    firstUpload.resolve(createMediaAsset("asset-4", "first.txt", "text/plain"));

    await waitFor(() => {
      expect(mockUpload).toHaveBeenCalledTimes(2);
    });
    expect(mockUpload).toHaveBeenNthCalledWith(2, secondFile);
    await waitFor(() => {
      expect(screen.getByText("first.txt")).toBeInTheDocument();
      expect(screen.getByText("second.txt")).toBeInTheDocument();
    });
    await waitFor(() => {
      expect(attachButton).not.toBeDisabled();
    });
  });
});
