import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createRef } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PromptCanvas, type PromptCanvasRef } from "@/components/prompts/prompt-canvas";
import type {
  PromptBlock,
  RenderPreviewResult,
  TemplateWithBlocks,
} from "@/hooks/use-prompts";

const promptApiMocks = vi.hoisted(() => ({
  createBlock: vi.fn(),
  deleteBlock: vi.fn(),
  renderPreview: vi.fn(),
  reorderBlocks: vi.fn(),
  updateBlock: vi.fn(),
}));

vi.mock("next-intl", () => {
  const t = (key: string, values?: Record<string, unknown>) => {
    if (typeof values?.name === "string") {
      return `${key}:${values.name}`;
    }
    if (typeof values?.title === "string") {
      return `${key}:${values.title}`;
    }
    return key;
  };
  t.rich = (key: string) => key;
  t.raw = (key: string) => key;

  return {
    useTranslations: () => t,
  };
});

vi.mock("@/hooks/use-prompts", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/hooks/use-prompts")>();
  return {
    ...actual,
    createBlock: promptApiMocks.createBlock,
    deleteBlock: promptApiMocks.deleteBlock,
    renderPreview: promptApiMocks.renderPreview,
    reorderBlocks: promptApiMocks.reorderBlocks,
    updateBlock: promptApiMocks.updateBlock,
  };
});

vi.mock("@dnd-kit/core", async () => {
  const React = await import("react");

  return {
    closestCenter: vi.fn(),
    KeyboardSensor: vi.fn(),
    PointerSensor: vi.fn(),
    useSensor: vi.fn((sensor, options) => ({ sensor, options })),
    useSensors: vi.fn((...sensors) => sensors),
    DndContext: ({
      children,
      onDragEnd,
    }: {
      children: React.ReactNode;
      onDragEnd: (event: { active: { id: string }; over: { id: string } }) => void;
    }) =>
      React.createElement(
        React.Fragment,
        null,
        React.createElement("button", {
          type: "button",
          "data-testid": "test-reorder-blocks",
          hidden: true,
          onClick: () => onDragEnd({
            active: { id: "block-2" },
            over: { id: "block-1" },
          }),
        }),
        children,
      ),
  };
});

vi.mock("@dnd-kit/sortable", async () => {
  const React = await import("react");

  return {
    arrayMove: <T,>(items: T[], from: number, to: number) => {
      const next = [...items];
      const [moved] = next.splice(from, 1);
      next.splice(to, 0, moved);
      return next;
    },
    SortableContext: ({ children }: { children: React.ReactNode }) =>
      React.createElement(React.Fragment, null, children),
    sortableKeyboardCoordinates: vi.fn(),
    verticalListSortingStrategy: vi.fn(),
    useSortable: () => ({
      attributes: {},
      listeners: {},
      setNodeRef: vi.fn(),
      transform: null,
      transition: undefined,
      isDragging: false,
    }),
  };
});

const promptBlock: PromptBlock = {
  id: "block-1",
  template_id: "template-1",
  role: "system",
  title: "Opening",
  content: "Set a warm tone.",
  enabled: false,
  order_no: 0,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

const previewResult: RenderPreviewResult = {
  rendered_blocks: [],
  total_chars: 0,
  total_token_estimate: 0,
};

function makeTemplate(
  blocks: PromptBlock[] = [],
  id = "template-1",
): TemplateWithBlocks {
  return {
    id,
    user_id: "user-1",
    character_id: null,
    name: "Warm Chat",
    scope: "chat",
    is_default: false,
    model_preset_id: null,
    temperature: 0.7,
    top_p: 1,
    max_tokens: 1024,
    reasoning_effort: null,
    enable_thinking: false,
    bound_character_count: 0,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    blocks,
  };
}

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("PromptCanvas", () => {
  beforeEach(() => {
    Object.values(promptApiMocks).forEach((mock) => mock.mockReset());
    promptApiMocks.renderPreview.mockResolvedValue(previewResult);
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.useRealTimers();
  });

  it("shows the concrete preview failure message", async () => {
    vi.useFakeTimers();
    promptApiMocks.renderPreview.mockRejectedValueOnce(
      new Error("preview variables unavailable")
    );

    render(<PromptCanvas template={makeTemplate()} />);

    await act(async () => {
      vi.advanceTimersByTime(800);
      await Promise.resolve();
    });

    expect(screen.getByRole("alert")).toHaveTextContent("preview variables unavailable");
  });

  it("keeps the last successful preview visible when a refresh fails", async () => {
    vi.useFakeTimers();
    const initialPreview: RenderPreviewResult = {
      rendered_blocks: [
        {
          block_id: "preview-block-1",
          role: "system",
          title: "Rendered Opening",
          content: "Initial rendered prompt",
          segments: [],
        },
      ],
      total_chars: 23,
      total_token_estimate: 5,
    };
    promptApiMocks.renderPreview
      .mockResolvedValueOnce(initialPreview)
      .mockRejectedValueOnce(new Error("preview render offline"));
    promptApiMocks.updateBlock.mockResolvedValueOnce({
      ...promptBlock,
      enabled: true,
    });

    render(<PromptCanvas template={makeTemplate([promptBlock])} />);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(800);
    });
    expect(screen.getByText("Initial rendered prompt")).toBeInTheDocument();
    expect(screen.queryByText("preview render offline")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("switch", { name: "blockInclusion:Opening" }));
    await act(async () => {
      await Promise.resolve();
    });

    expect(promptApiMocks.updateBlock).toHaveBeenCalledWith(promptBlock.id, {
      enabled: true,
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(800);
    });

    expect(screen.getByRole("alert", { name: "previewFailed" }))
      .toHaveAccessibleDescription("preview render offline");
    expect(screen.getByText("Initial rendered prompt")).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "previewBlocksFor:Warm Chat" }))
      .toBeInTheDocument();
  });

  it("clears stale preview errors when a new refresh is scheduled", async () => {
    vi.useFakeTimers();
    const initialPreview: RenderPreviewResult = {
      rendered_blocks: [
        {
          block_id: "preview-block-stale-error",
          role: "system",
          title: "Rendered Opening",
          content: "Last good preview",
          segments: [],
        },
      ],
      total_chars: 17,
      total_token_estimate: 4,
    };
    const nextPreview = createDeferred<RenderPreviewResult>();
    promptApiMocks.renderPreview
      .mockResolvedValueOnce(initialPreview)
      .mockRejectedValueOnce(new Error("old render failure"))
      .mockReturnValueOnce(nextPreview.promise);
    promptApiMocks.updateBlock
      .mockResolvedValueOnce({
        ...promptBlock,
        enabled: true,
      })
      .mockResolvedValueOnce({
        ...promptBlock,
        enabled: false,
      });

    render(<PromptCanvas template={makeTemplate([promptBlock])} />);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(800);
    });
    expect(screen.getByText("Last good preview")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("switch", { name: "blockInclusion:Opening" }));
    await act(async () => {
      await Promise.resolve();
      await vi.advanceTimersByTimeAsync(800);
    });
    expect(screen.getByRole("alert", { name: "previewFailed" }))
      .toHaveAccessibleDescription("old render failure");
    expect(screen.getByText("Last good preview")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("switch", { name: "blockInclusion:Opening" }));
    await act(async () => {
      await Promise.resolve();
    });

    expect(screen.queryByText("old render failure")).not.toBeInTheDocument();
    expect(screen.getByText("Last good preview")).toBeInTheDocument();
    expect(promptApiMocks.updateBlock).toHaveBeenLastCalledWith(promptBlock.id, {
      enabled: false,
    });

    await act(async () => {
      nextPreview.resolve({
        rendered_blocks: [
          {
            block_id: "preview-block-next",
            role: "system",
            title: "Rendered Opening",
            content: "Recovered preview",
            segments: [],
          },
        ],
        total_chars: 17,
        total_token_estimate: 4,
      });
      await vi.advanceTimersByTimeAsync(800);
      await nextPreview.promise;
    });
    expect(screen.getByText("Recovered preview")).toBeInTheDocument();
  });

  it("ignores in-flight preview results after a newer refresh is scheduled", async () => {
    vi.useFakeTimers();
    const initialPreview: RenderPreviewResult = {
      rendered_blocks: [
        {
          block_id: "preview-block-current",
          role: "system",
          title: "Rendered Opening",
          content: "Current stable preview",
          segments: [],
        },
      ],
      total_chars: 22,
      total_token_estimate: 5,
    };
    const stalePreview = createDeferred<RenderPreviewResult>();
    const latestPreview = createDeferred<RenderPreviewResult>();
    promptApiMocks.renderPreview
      .mockResolvedValueOnce(initialPreview)
      .mockReturnValueOnce(stalePreview.promise)
      .mockReturnValueOnce(latestPreview.promise);
    promptApiMocks.updateBlock
      .mockResolvedValueOnce({
        ...promptBlock,
        enabled: true,
      })
      .mockResolvedValueOnce({
        ...promptBlock,
        enabled: false,
      });

    render(<PromptCanvas template={makeTemplate([promptBlock])} />);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(800);
    });
    expect(screen.getByText("Current stable preview")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("switch", { name: "blockInclusion:Opening" }));
    await act(async () => {
      await Promise.resolve();
      await vi.advanceTimersByTimeAsync(800);
    });
    expect(promptApiMocks.renderPreview).toHaveBeenCalledTimes(2);
    expect(screen.getByRole("status", { name: "previewLoadingFor:Warm Chat" }))
      .toBeInTheDocument();

    fireEvent.click(screen.getByRole("switch", { name: "blockInclusion:Opening" }));
    await act(async () => {
      await Promise.resolve();
    });
    expect(promptApiMocks.updateBlock).toHaveBeenLastCalledWith(promptBlock.id, {
      enabled: false,
    });

    await act(async () => {
      stalePreview.resolve({
        rendered_blocks: [
          {
            block_id: "preview-block-stale",
            role: "system",
            title: "Rendered Opening",
            content: "Stale in-flight preview",
            segments: [],
          },
        ],
        total_chars: 23,
        total_token_estimate: 5,
      });
      await stalePreview.promise;
    });
    expect(screen.queryByText("Stale in-flight preview")).not.toBeInTheDocument();
    expect(screen.getByText("Current stable preview")).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "previewLoadingFor:Warm Chat" }))
      .toBeInTheDocument();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(800);
      latestPreview.resolve({
        rendered_blocks: [
          {
            block_id: "preview-block-latest",
            role: "system",
            title: "Rendered Opening",
            content: "Latest rendered preview",
            segments: [],
          },
        ],
        total_chars: 23,
        total_token_estimate: 5,
      });
      await latestPreview.promise;
    });
    expect(screen.getByText("Latest rendered preview")).toBeInTheDocument();
    expect(screen.queryByText("Current stable preview")).not.toBeInTheDocument();
  });

  it("shows an informative read-only empty block state", () => {
    render(<PromptCanvas template={makeTemplate()} readOnly />);

    const emptyStatus = screen.getByRole("status", { name: "emptyTitleFor:Warm Chat" });
    expect(emptyStatus).toHaveAccessibleDescription("emptyReadOnlyDescriptionFor:Warm Chat");
    expect(screen.queryByRole("button", { name: "addFirstBlockFor:Warm Chat" }))
      .not.toBeInTheDocument();
  });

  it("keeps the latest saved block confirmation visible through repeated saves", async () => {
    vi.useFakeTimers();
    promptApiMocks.updateBlock
      .mockResolvedValueOnce({
        ...promptBlock,
        enabled: true,
      })
      .mockResolvedValueOnce({
        ...promptBlock,
        enabled: false,
      });

    render(<PromptCanvas template={makeTemplate([promptBlock])} />);

    fireEvent.click(screen.getByRole("switch", { name: "blockInclusion:Opening" }));
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByRole("status", { name: "savedBlockFor:Opening" }))
      .toBeInTheDocument();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000);
    });
    fireEvent.click(screen.getByRole("switch", { name: "blockInclusion:Opening" }));
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByRole("status", { name: "savedBlockFor:Opening" }))
      .toBeInTheDocument();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(501);
    });
    expect(screen.getByRole("status", { name: "savedBlockFor:Opening" }))
      .toBeInTheDocument();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(999);
    });
    expect(screen.queryByRole("status", { name: "savedBlockFor:Opening" }))
      .not.toBeInTheDocument();
  });

  it("ignores stale block save responses after a newer toggle saves", async () => {
    const firstToggle = createDeferred<PromptBlock>();
    const secondToggle = createDeferred<PromptBlock>();
    promptApiMocks.updateBlock
      .mockReturnValueOnce(firstToggle.promise)
      .mockReturnValueOnce(secondToggle.promise);

    render(<PromptCanvas template={makeTemplate([promptBlock])} />);

    const inclusionSwitch = screen.getByRole("switch", {
      name: "blockInclusion:Opening",
    });
    fireEvent.click(inclusionSwitch);
    expect(inclusionSwitch).toHaveAttribute("aria-checked", "true");
    fireEvent.click(inclusionSwitch);
    expect(inclusionSwitch).toHaveAttribute("aria-checked", "false");

    await act(async () => {
      secondToggle.resolve({
        ...promptBlock,
        enabled: false,
      });
      await secondToggle.promise;
    });

    expect(screen.getByRole("switch", { name: "blockInclusion:Opening" }))
      .toHaveAttribute("aria-checked", "false");

    await act(async () => {
      firstToggle.resolve({
        ...promptBlock,
        enabled: true,
      });
      await firstToggle.promise;
    });

    expect(promptApiMocks.updateBlock).toHaveBeenNthCalledWith(1, promptBlock.id, {
      enabled: true,
    });
    expect(promptApiMocks.updateBlock).toHaveBeenNthCalledWith(2, promptBlock.id, {
      enabled: false,
    });
    expect(screen.getByRole("switch", { name: "blockInclusion:Opening" }))
      .toHaveAttribute("aria-checked", "false");
  });

  it("saves pending block edits together with an immediate inclusion toggle", async () => {
    vi.useFakeTimers();
    promptApiMocks.updateBlock.mockImplementation(async (_blockId, data) => ({
      ...promptBlock,
      ...data,
    }));

    render(<PromptCanvas template={makeTemplate([promptBlock])} />);

    fireEvent.click(screen.getByRole("button", { name: "expandBlock:Opening" }));
    fireEvent.change(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }), {
      target: { value: "Toggled title" },
    });

    fireEvent.click(screen.getByRole("switch", {
      name: "blockInclusion:Toggled title",
    }));
    await act(async () => {
      await Promise.resolve();
    });

    expect(promptApiMocks.updateBlock).toHaveBeenCalledTimes(1);
    expect(promptApiMocks.updateBlock).toHaveBeenCalledWith(promptBlock.id, {
      title: "Toggled title",
      enabled: true,
    });
    expect(screen.getByRole("switch", { name: "blockInclusion:Toggled title" }))
      .toHaveAttribute("aria-checked", "true");

    await act(async () => {
      await vi.advanceTimersByTimeAsync(501);
    });

    expect(promptApiMocks.updateBlock).toHaveBeenCalledTimes(1);
  });

  it("ignores stale preview failures after the template changes", async () => {
    vi.useFakeTimers();
    const stalePreview = createDeferred<RenderPreviewResult>();
    const currentPreview = createDeferred<RenderPreviewResult>();
    const firstTemplate = makeTemplate([], "template-1");
    const secondTemplate = makeTemplate([], "template-2");
    promptApiMocks.renderPreview
      .mockReturnValueOnce(stalePreview.promise)
      .mockReturnValueOnce(currentPreview.promise);

    const { rerender } = render(<PromptCanvas template={firstTemplate} />);

    await act(async () => {
      vi.advanceTimersByTime(800);
      await Promise.resolve();
    });
    expect(promptApiMocks.renderPreview).toHaveBeenCalledWith({
      template_id: "template-1",
    });

    rerender(<PromptCanvas template={secondTemplate} />);

    await act(async () => {
      vi.advanceTimersByTime(800);
      await Promise.resolve();
    });
    expect(promptApiMocks.renderPreview).toHaveBeenCalledWith({
      template_id: "template-2",
    });

    await act(async () => {
      stalePreview.reject(new Error("old preview failed"));
      try {
        await stalePreview.promise;
      } catch {
        // Expected rejection; the stale request must not own the visible error.
      }
      await Promise.resolve();
    });

    expect(screen.queryByText("old preview failed")).not.toBeInTheDocument();

    await act(async () => {
      currentPreview.resolve({
        rendered_blocks: [],
        total_chars: 123,
        total_token_estimate: 45,
      });
      await currentPreview.promise;
      await Promise.resolve();
    });
  });

  it("refreshes the preview when the same template updates externally", async () => {
    vi.useFakeTimers();
    const updatedBlock: PromptBlock = {
      ...promptBlock,
      content: "Set a clearer tone.",
      updated_at: "2026-01-01T00:01:00Z",
    };
    const initialPreview: RenderPreviewResult = {
      rendered_blocks: [
        {
          block_id: "preview-block-initial",
          role: "system",
          title: "Rendered Opening",
          content: "Initial external preview",
          segments: [],
        },
      ],
      total_chars: 24,
      total_token_estimate: 5,
    };
    const refreshedPreview: RenderPreviewResult = {
      rendered_blocks: [
        {
          block_id: "preview-block-refreshed",
          role: "system",
          title: "Rendered Opening",
          content: "Synced external preview",
          segments: [],
        },
      ],
      total_chars: 23,
      total_token_estimate: 5,
    };
    promptApiMocks.renderPreview
      .mockResolvedValueOnce(initialPreview)
      .mockResolvedValueOnce(refreshedPreview);

    const { rerender } = render(
      <PromptCanvas template={makeTemplate([promptBlock])} />
    );

    await act(async () => {
      await vi.advanceTimersByTimeAsync(800);
    });
    expect(screen.getByText("Initial external preview")).toBeInTheDocument();

    rerender(<PromptCanvas template={makeTemplate([updatedBlock])} />);

    expect(screen.getByText("Initial external preview")).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "previewLoadingFor:Warm Chat" }))
      .toBeInTheDocument();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(800);
    });

    expect(promptApiMocks.renderPreview).toHaveBeenCalledTimes(2);
    expect(screen.getByText("Synced external preview")).toBeInTheDocument();
    expect(screen.queryByText("Initial external preview")).not.toBeInTheDocument();
  });

  it("cancels pending block edits when switching templates", async () => {
    vi.useFakeTimers();
    const secondBlock: PromptBlock = {
      ...promptBlock,
      id: "block-2",
      template_id: "template-2",
      title: "Second Opening",
    };
    const { rerender } = render(
      <PromptCanvas template={makeTemplate([promptBlock], "template-1")} />
    );

    fireEvent.click(screen.getByRole("button", { name: "expandBlock:Opening" }));
    fireEvent.change(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }), {
      target: { value: "Unsaved old title" },
    });

    expect(promptApiMocks.updateBlock).not.toHaveBeenCalled();

    rerender(<PromptCanvas template={makeTemplate([secondBlock], "template-2")} />);

    expect(screen.getByText("Second Opening")).toBeInTheDocument();
    expect(screen.queryByDisplayValue("Unsaved old title")).not.toBeInTheDocument();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(501);
    });

    expect(promptApiMocks.updateBlock).not.toHaveBeenCalled();
  });

  it("shows the concrete add-block failure message", async () => {
    const user = userEvent.setup();
    promptApiMocks.createBlock.mockRejectedValueOnce(new Error("block quota reached"));

    render(<PromptCanvas template={makeTemplate()} />);

    const addButton = screen.getByRole("button", { name: "addBlockFor:Warm Chat" });
    expect(addButton).toHaveAttribute("title", "addBlockFor:Warm Chat");

    await user.click(addButton);

    const alert = await screen.findByRole("alert", { name: "addBlockFailed" });
    expect(alert).toHaveAccessibleDescription("block quota reached");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(promptApiMocks.createBlock).toHaveBeenCalledWith("template-1", {
      title: "newBlockTitle",
      content: " ",
      order_no: 0,
    });
  });

  it("marks add-block requests busy and blocks duplicate creates", async () => {
    const user = userEvent.setup();
    const createRequest = createDeferred<PromptBlock>();
    promptApiMocks.createBlock.mockReturnValueOnce(createRequest.promise);

    render(<PromptCanvas template={makeTemplate()} />);

    await user.click(screen.getByRole("button", { name: "addFirstBlockFor:Warm Chat" }));

    const busyButtons = screen.getAllByRole("button", { name: "addingBlockFor:Warm Chat" });
    expect(busyButtons).toHaveLength(2);
    for (const button of busyButtons) {
      expect(button).toBeDisabled();
      expect(button).toHaveAttribute("aria-busy", "true");
      expect(button).toHaveAttribute("title", "addingBlockFor:Warm Chat");
    }

    await user.click(busyButtons[0]);

    expect(promptApiMocks.createBlock).toHaveBeenCalledTimes(1);

    await act(async () => {
      createRequest.resolve(promptBlock);
      await createRequest.promise;
    });

    expect(await screen.findByText("Opening")).toBeInTheDocument();
  });

  it("freezes block editing controls while an add request is in flight", async () => {
    const user = userEvent.setup();
    const secondBlock: PromptBlock = {
      ...promptBlock,
      id: "block-2",
      title: "Style",
      content: "Keep replies concise.",
      order_no: 1,
    };
    const createdBlock: PromptBlock = {
      ...promptBlock,
      id: "block-3",
      title: "newBlockTitle",
      content: " ",
      order_no: 2,
    };
    const createRequest = createDeferred<PromptBlock>();
    promptApiMocks.createBlock.mockReturnValueOnce(createRequest.promise);

    render(<PromptCanvas template={makeTemplate([promptBlock, secondBlock])} />);

    fireEvent.click(screen.getByRole("button", { name: "expandBlock:Opening" }));
    await user.click(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }));

    await waitFor(() => {
      expect(promptApiMocks.createBlock).toHaveBeenCalledWith("template-1", {
        title: "newBlockTitle",
        content: " ",
        order_no: 2,
      });
    });

    const addButton = screen.getByRole("button", {
      name: "addingBlockFor:Warm Chat",
    });
    expect(addButton).toBeDisabled();
    expect(addButton).toHaveAttribute("aria-busy", "true");
    expect(screen.getByRole("button", { name: "expandAllBlocks" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "expandAllBlocks" }))
      .toHaveAttribute("title", "blockLayoutControlsLocked");
    expect(screen.getByRole("button", { name: "collapseAllBlocks" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "collapseAllBlocks" }))
      .toHaveAttribute("title", "blockLayoutControlsLocked");
    const toggleOpeningButton = screen.getByRole("button", {
      name: "collapseBlock:Opening",
    });
    expect(toggleOpeningButton).toBeDisabled();
    expect(toggleOpeningButton).toHaveAttribute("title", "blockLayoutControlsLocked");
    expect(screen.getByRole("button", { name: "batchActions" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "batchActions" }))
      .toHaveAttribute("aria-busy", "false");
    expect(screen.getByRole("button", { name: "dragBlockFor:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "dragBlockFor:Opening" }))
      .toHaveAttribute("aria-busy", "false");
    expect(screen.getByRole("switch", { name: "blockInclusion:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "blockActionsFor:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("combobox", { name: "fields.roleFor:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("textbox", { name: "fields.contentFor:Opening" }))
      .toBeDisabled();

    fireEvent.click(screen.getByRole("switch", { name: "blockInclusion:Opening" }));
    fireEvent.change(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }), {
      target: { value: "Ignored during add" },
    });
    fireEvent.click(toggleOpeningButton);
    fireEvent.click(screen.getByTestId("test-reorder-blocks"));

    expect(promptApiMocks.updateBlock).not.toHaveBeenCalled();
    expect(promptApiMocks.reorderBlocks).not.toHaveBeenCalled();
    expect(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }))
      .toBeInTheDocument();

    await act(async () => {
      createRequest.resolve(createdBlock);
      await createRequest.promise;
    });

    expect(await screen.findByText("newBlockTitle")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }))
      .not.toBeDisabled();
    expect(screen.getByRole("button", { name: "batchActions" }))
      .not.toBeDisabled();
    expect(screen.getByRole("button", { name: "dragBlockFor:Opening" }))
      .not.toBeDisabled();
    expect(screen.getByRole("button", { name: "collapseBlock:Opening" }))
      .not.toBeDisabled();
  });

  it("flushes pending block edits before creating a new block", async () => {
    const user = userEvent.setup();
    const savedBlock: PromptBlock = {
      ...promptBlock,
      title: "Edited before add",
    };
    const newBlock: PromptBlock = {
      ...promptBlock,
      id: "block-2",
      title: "newBlockTitle",
      content: " ",
      order_no: 1,
    };
    promptApiMocks.updateBlock.mockResolvedValueOnce(savedBlock);
    promptApiMocks.createBlock.mockResolvedValueOnce(newBlock);

    render(<PromptCanvas template={makeTemplate([promptBlock])} />);

    fireEvent.click(screen.getByRole("button", { name: "expandBlock:Opening" }));
    fireEvent.change(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }), {
      target: { value: "Edited before add" },
    });

    expect(promptApiMocks.updateBlock).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }));

    await waitFor(() => {
      expect(promptApiMocks.createBlock).toHaveBeenCalledTimes(1);
    });
    expect(promptApiMocks.updateBlock).toHaveBeenCalledWith(promptBlock.id, {
      title: "Edited before add",
    });
    expect(promptApiMocks.updateBlock.mock.invocationCallOrder[0])
      .toBeLessThan(promptApiMocks.createBlock.mock.invocationCallOrder[0]);
    expect(promptApiMocks.createBlock).toHaveBeenCalledWith("template-1", {
      title: "newBlockTitle",
      content: " ",
      order_no: 1,
    });
    expect(await screen.findByDisplayValue("Edited before add")).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "fields.titleFor:newBlockTitle" }))
      .toBeInTheDocument();
  });

  it("does not create a block when pending edits fail before add", async () => {
    const user = userEvent.setup();
    promptApiMocks.updateBlock.mockRejectedValueOnce(new Error("title rejected"));

    render(<PromptCanvas template={makeTemplate([promptBlock])} />);

    fireEvent.click(screen.getByRole("button", { name: "expandBlock:Opening" }));
    fireEvent.change(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }), {
      target: { value: "Rejected before add" },
    });

    await user.click(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }));

    const alert = await screen.findByRole("alert", { name: "saveFailed" });
    expect(alert).toHaveAccessibleDescription("title rejected");
    expect(promptApiMocks.createBlock).not.toHaveBeenCalled();
    expect(screen.queryByRole("alert", { name: "addBlockFailed" }))
      .not.toBeInTheDocument();
  });

  it("ignores stale add-block responses after switching templates", async () => {
    const user = userEvent.setup();
    const firstCreateRequest = createDeferred<PromptBlock>();
    const secondCreateRequest = createDeferred<PromptBlock>();
    const staleCreatedBlock: PromptBlock = {
      ...promptBlock,
      id: "stale-block",
      title: "Stale block",
      order_no: 1,
    };
    const secondTemplateBlock: PromptBlock = {
      ...promptBlock,
      id: "block-2",
      template_id: "template-2",
      title: "Second opening",
    };
    const currentCreatedBlock: PromptBlock = {
      ...secondTemplateBlock,
      id: "block-3",
      title: "Current block",
      content: " ",
      order_no: 1,
    };
    promptApiMocks.createBlock
      .mockReturnValueOnce(firstCreateRequest.promise)
      .mockReturnValueOnce(secondCreateRequest.promise);

    const { rerender } = render(
      <PromptCanvas template={makeTemplate([promptBlock], "template-1")} />
    );

    await user.click(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }));
    expect(screen.getByRole("button", { name: "addingBlockFor:Warm Chat" }))
      .toBeDisabled();

    rerender(<PromptCanvas template={makeTemplate([secondTemplateBlock], "template-2")} />);

    expect(screen.getByText("Second opening")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }))
      .not.toBeDisabled();

    await user.click(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }));
    expect(promptApiMocks.createBlock).toHaveBeenNthCalledWith(2, "template-2", {
      title: "newBlockTitle",
      content: " ",
      order_no: 1,
    });

    await act(async () => {
      firstCreateRequest.resolve(staleCreatedBlock);
      await firstCreateRequest.promise;
    });

    expect(screen.queryByText("Stale block")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "addingBlockFor:Warm Chat" }))
      .toBeDisabled();

    await act(async () => {
      secondCreateRequest.resolve(currentCreatedBlock);
      await secondCreateRequest.promise;
    });

    expect(await screen.findByText("Current block")).toBeInTheDocument();
    expect(screen.queryByText("Stale block")).not.toBeInTheDocument();
  });

  it("rolls back deletion and shows the concrete delete failure", async () => {
    const user = userEvent.setup();
    const confirmSpy = vi.spyOn(window, "confirm");
    promptApiMocks.deleteBlock.mockRejectedValueOnce(new Error("delete blocked by policy"));

    render(<PromptCanvas template={makeTemplate([promptBlock])} />);

    const blockActionsButton = screen.getByRole("button", {
      name: "blockActionsFor:Opening",
    });
    expect(blockActionsButton).toHaveAttribute("title", "blockActionsFor:Opening");

    await user.click(blockActionsButton);
    const deleteItem = await screen.findByRole("menuitem", {
      name: "deleteBlockFor:Opening",
    });
    expect(deleteItem).toHaveAttribute("title", "deleteBlockFor:Opening");
    await user.click(deleteItem);

    expect(confirmSpy).not.toHaveBeenCalled();
    const dialog = await screen.findByRole("alertdialog", {
      name: "deleteBlockConfirmFor:Opening",
    });
    expect(dialog).toHaveAccessibleDescription("deleteBlockConfirmDescriptionFor:Opening");

    await user.click(screen.getByRole("button", { name: "cancel" }));
    expect(promptApiMocks.deleteBlock).not.toHaveBeenCalled();

    await user.click(blockActionsButton);
    await user.click(await screen.findByRole("menuitem", {
      name: "deleteBlockFor:Opening",
    }));
    await user.click(await screen.findByRole("button", { name: "delete" }));

    const alert = await screen.findByRole("alert", { name: "deleteBlockFailed" });
    expect(alert).toHaveAccessibleDescription("delete blocked by policy");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(screen.getByText("Opening")).toBeInTheDocument();
    expect(promptApiMocks.deleteBlock).toHaveBeenCalledWith(promptBlock.id);
  });

  it("ignores stale delete failures after switching templates", async () => {
    const user = userEvent.setup();
    const deleteRequest = createDeferred<void>();
    const secondTemplateBlock: PromptBlock = {
      ...promptBlock,
      id: "block-2",
      template_id: "template-2",
      title: "Second opening",
    };
    promptApiMocks.deleteBlock.mockReturnValueOnce(deleteRequest.promise);

    const { rerender } = render(
      <PromptCanvas template={makeTemplate([promptBlock], "template-1")} />
    );

    await user.click(screen.getByRole("button", { name: "blockActionsFor:Opening" }));
    await user.click(await screen.findByRole("menuitem", {
      name: "deleteBlockFor:Opening",
    }));
    await user.click(await screen.findByRole("button", { name: "delete" }));

    await waitFor(() => {
      expect(promptApiMocks.deleteBlock).toHaveBeenCalledWith(promptBlock.id);
    });
    expect(screen.getByRole("status", { name: "deletingBlockFor:Opening" }))
      .toBeInTheDocument();

    rerender(<PromptCanvas template={makeTemplate([secondTemplateBlock], "template-2")} />);

    expect(screen.getByText("Second opening")).toBeInTheDocument();
    expect(screen.queryByRole("status", { name: "deletingBlockFor:Opening" }))
      .not.toBeInTheDocument();

    await act(async () => {
      deleteRequest.reject(new Error("old template delete failed"));
      await deleteRequest.promise.catch(() => undefined);
    });

    expect(screen.getByText("Second opening")).toBeInTheDocument();
    expect(screen.queryByRole("alert", { name: "deleteBlockFailed" }))
      .not.toBeInTheDocument();
  });

  it("cancels pending block edits when the block is deleted", async () => {
    vi.useFakeTimers();
    const confirmSpy = vi.spyOn(window, "confirm");
    promptApiMocks.deleteBlock.mockResolvedValueOnce(undefined);

    render(<PromptCanvas template={makeTemplate([promptBlock])} />);

    fireEvent.click(screen.getByRole("button", { name: "expandBlock:Opening" }));
    fireEvent.change(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }), {
      target: { value: "Pending delete title" },
    });

    expect(promptApiMocks.updateBlock).not.toHaveBeenCalled();

    fireEvent.pointerDown(screen.getByRole("button", {
      name: "blockActionsFor:Pending delete title",
    }), { button: 0, ctrlKey: false });
    fireEvent.click(screen.getByRole("menuitem", {
      name: "deleteBlockFor:Pending delete title",
    }));
    fireEvent.click(screen.getByRole("button", { name: "delete" }));

    await act(async () => {
      await Promise.resolve();
    });

    expect(confirmSpy).not.toHaveBeenCalled();
    expect(promptApiMocks.deleteBlock).toHaveBeenCalledWith(promptBlock.id);
    expect(screen.queryByText("Pending delete title")).not.toBeInTheDocument();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(600);
    });

    expect(promptApiMocks.updateBlock).not.toHaveBeenCalled();
    expect(screen.queryByRole("alert", { name: "saveFailed" })).not.toBeInTheDocument();
  });

  it("flushes pending edits on other blocks before deleting a block", async () => {
    const user = userEvent.setup();
    const secondBlock: PromptBlock = {
      ...promptBlock,
      id: "block-2",
      title: "Style",
      content: "Keep replies concise.",
      order_no: 1,
    };
    const savedOpening: PromptBlock = {
      ...promptBlock,
      title: "Edited before delete",
    };
    promptApiMocks.updateBlock.mockResolvedValueOnce(savedOpening);
    promptApiMocks.deleteBlock.mockResolvedValueOnce(undefined);

    render(<PromptCanvas template={makeTemplate([promptBlock, secondBlock])} />);

    await user.click(screen.getByRole("button", { name: "expandBlock:Opening" }));
    fireEvent.change(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }), {
      target: { value: "Edited before delete" },
    });

    expect(promptApiMocks.updateBlock).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "blockActionsFor:Style" }));
    await user.click(await screen.findByRole("menuitem", {
      name: "deleteBlockFor:Style",
    }));
    await user.click(await screen.findByRole("button", { name: "delete" }));

    await waitFor(() => {
      expect(promptApiMocks.deleteBlock).toHaveBeenCalledTimes(1);
    });
    expect(promptApiMocks.updateBlock).toHaveBeenCalledWith(promptBlock.id, {
      title: "Edited before delete",
    });
    expect(promptApiMocks.updateBlock.mock.invocationCallOrder[0])
      .toBeLessThan(promptApiMocks.deleteBlock.mock.invocationCallOrder[0]);
    expect(promptApiMocks.deleteBlock).toHaveBeenCalledWith(secondBlock.id);
    expect(await screen.findByDisplayValue("Edited before delete")).toBeInTheDocument();
    expect(screen.queryByText("Style")).not.toBeInTheDocument();
  });

  it("does not delete a block when another pending edit fails before delete", async () => {
    vi.useFakeTimers();
    const secondBlock: PromptBlock = {
      ...promptBlock,
      id: "block-2",
      title: "Style",
      content: "Keep replies concise.",
      order_no: 1,
    };
    const updateRequest = createDeferred<PromptBlock>();
    promptApiMocks.updateBlock.mockReturnValueOnce(updateRequest.promise);

    render(<PromptCanvas template={makeTemplate([promptBlock, secondBlock])} />);

    fireEvent.click(screen.getByRole("button", { name: "expandBlock:Opening" }));
    fireEvent.change(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }), {
      target: { value: "Rejected before delete" },
    });

    fireEvent.pointerDown(screen.getByRole("button", {
      name: "blockActionsFor:Style",
    }), { button: 0, ctrlKey: false });
    fireEvent.click(screen.getByRole("menuitem", {
      name: "deleteBlockFor:Style",
    }));
    fireEvent.click(screen.getByRole("button", { name: "delete" }));

    expect(promptApiMocks.updateBlock).toHaveBeenCalledWith(promptBlock.id, {
      title: "Rejected before delete",
    });
    expect(promptApiMocks.deleteBlock).not.toHaveBeenCalled();

    await act(async () => {
      updateRequest.reject(new Error("opening title rejected"));
      await updateRequest.promise.catch(() => undefined);
    });

    const alert = screen.getByRole("alert", { name: "saveFailed" });
    expect(alert).toHaveAccessibleDescription("opening title rejected");
    expect(promptApiMocks.deleteBlock).not.toHaveBeenCalled();
    expect(screen.getByText("Style")).toBeInTheDocument();
    expect(screen.queryByRole("alert", { name: "deleteBlockFailed" }))
      .not.toBeInTheDocument();
  });

  it("freezes structure controls as soon as delete confirmation starts flushing edits", async () => {
    const user = userEvent.setup();
    const secondBlock: PromptBlock = {
      ...promptBlock,
      id: "block-2",
      title: "Style",
      content: "Keep replies concise.",
      order_no: 1,
    };
    const updateRequest = createDeferred<PromptBlock>();
    const deleteRequest = createDeferred<void>();
    promptApiMocks.updateBlock.mockReturnValueOnce(updateRequest.promise);
    promptApiMocks.deleteBlock.mockReturnValueOnce(deleteRequest.promise);

    render(<PromptCanvas template={makeTemplate([promptBlock, secondBlock])} />);

    await user.click(screen.getByRole("button", { name: "expandBlock:Opening" }));
    fireEvent.change(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }), {
      target: { value: "Edited before delete" },
    });

    await user.click(screen.getByRole("button", { name: "blockActionsFor:Style" }));
    await user.click(await screen.findByRole("menuitem", {
      name: "deleteBlockFor:Style",
    }));
    await user.click(await screen.findByRole("button", { name: "delete" }));

    await waitFor(() => {
      expect(promptApiMocks.updateBlock).toHaveBeenCalledWith(promptBlock.id, {
        title: "Edited before delete",
      });
    });
    expect(promptApiMocks.deleteBlock).not.toHaveBeenCalled();

    const deleteStatus = await screen.findByRole("status", {
      name: "deletingBlockFor:Style",
    });
    expect(deleteStatus).toHaveAttribute("aria-busy", "true");
    expect(screen.getByRole("button", { name: "batchActions" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "dragBlockFor:Edited before delete" }))
      .toBeDisabled();
    expect(screen.getByRole("switch", { name: "blockInclusion:Edited before delete" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "blockActionsFor:Edited before delete" }))
      .toBeDisabled();

    fireEvent.click(screen.getByTestId("test-reorder-blocks"));
    expect(promptApiMocks.reorderBlocks).not.toHaveBeenCalled();

    await act(async () => {
      updateRequest.resolve({
        ...promptBlock,
        title: "Edited before delete",
      });
      await updateRequest.promise;
    });

    await waitFor(() => {
      expect(promptApiMocks.deleteBlock).toHaveBeenCalledWith(secondBlock.id);
    });

    await act(async () => {
      deleteRequest.resolve();
      await deleteRequest.promise;
    });

    await waitFor(() => {
      expect(screen.queryByRole("status", { name: "deletingBlockFor:Style" }))
        .not.toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: "batchActions" }))
      .not.toBeDisabled();
    expect(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }))
      .not.toBeDisabled();
    expect(screen.getByRole("button", { name: "dragBlockFor:Edited before delete" }))
      .not.toBeDisabled();
  });

  it("freezes block editing controls while a delete request is in flight", async () => {
    const secondBlock: PromptBlock = {
      ...promptBlock,
      id: "block-2",
      title: "Style",
      content: "Keep replies concise.",
      order_no: 1,
    };
    const deleteRequest = createDeferred<void>();
    promptApiMocks.deleteBlock.mockReturnValueOnce(deleteRequest.promise);

    render(<PromptCanvas template={makeTemplate([promptBlock, secondBlock])} />);

    fireEvent.click(screen.getByRole("button", { name: "expandBlock:Opening" }));
    await userEvent.click(screen.getByRole("button", { name: "blockActionsFor:Style" }));
    await userEvent.click(await screen.findByRole("menuitem", {
      name: "deleteBlockFor:Style",
    }));
    await userEvent.click(await screen.findByRole("button", { name: "delete" }));

    await waitFor(() => {
      expect(promptApiMocks.deleteBlock).toHaveBeenCalledWith(secondBlock.id);
    });
    const deleteStatus = screen.getByRole("status", {
      name: "deletingBlockFor:Style",
    });
    expect(deleteStatus).toHaveAttribute("aria-busy", "true");
    expect(deleteStatus).toHaveTextContent("deletingBlock");
    expect(screen.getByRole("button", { name: "batchActions" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "dragBlockFor:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("switch", { name: "blockInclusion:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "blockActionsFor:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("combobox", { name: "fields.roleFor:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("textbox", { name: "fields.contentFor:Opening" }))
      .toBeDisabled();

    fireEvent.click(screen.getByRole("switch", { name: "blockInclusion:Opening" }));
    fireEvent.change(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }), {
      target: { value: "Ignored during delete" },
    });

    expect(promptApiMocks.updateBlock).not.toHaveBeenCalled();

    await act(async () => {
      deleteRequest.resolve();
      await deleteRequest.promise;
    });

    expect(screen.getByRole("button", { name: "batchActions" }))
      .not.toBeDisabled();
    expect(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }))
      .not.toBeDisabled();
    expect(screen.getByRole("button", { name: "dragBlockFor:Opening" }))
      .not.toBeDisabled();
  });

  it("shows reordering feedback and blocks duplicate reorder requests", async () => {
    const secondBlock: PromptBlock = {
      ...promptBlock,
      id: "block-2",
      title: "Style",
      content: "Keep replies concise.",
      order_no: 1,
    };
    const reorderRequest = createDeferred<PromptBlock[]>();
    const reorderedBlocks = [
      { ...secondBlock, order_no: 0 },
      { ...promptBlock, order_no: 1 },
    ];
    promptApiMocks.reorderBlocks.mockReturnValueOnce(reorderRequest.promise);

    render(<PromptCanvas template={makeTemplate([promptBlock, secondBlock])} />);

    await act(async () => {
      fireEvent.click(screen.getByTestId("test-reorder-blocks"));
      await Promise.resolve();
    });

    await waitFor(() => {
      expect(promptApiMocks.reorderBlocks).toHaveBeenCalledWith("template-1", [
        "block-2",
        "block-1",
      ]);
    });
    const reorderStatus = screen.getByRole("status", {
      name: "reorderingBlocksFor:Warm Chat",
    });
    expect(reorderStatus).toHaveAttribute("aria-busy", "true");
    expect(screen.getByRole("button", { name: "reorderingBlockFor:Opening" }))
      .toHaveAttribute("aria-busy", "true");
    expect(screen.getByRole("button", { name: "reorderingBlockFor:Opening" }))
      .toBeDisabled();

    fireEvent.click(screen.getByTestId("test-reorder-blocks"));

    expect(promptApiMocks.reorderBlocks).toHaveBeenCalledTimes(1);

    await act(async () => {
      reorderRequest.resolve(reorderedBlocks);
      await reorderRequest.promise;
    });

    await waitFor(() => {
      expect(screen.queryByRole("status", { name: "reorderingBlocksFor:Warm Chat" }))
        .not.toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: "dragBlockFor:Opening" }))
      .not.toBeDisabled();
    expect(screen.getByRole("button", { name: "dragBlockFor:Opening" }))
      .toHaveAttribute("aria-busy", "false");
  });

  it("flushes pending block edits before saving a new block order", async () => {
    const secondBlock: PromptBlock = {
      ...promptBlock,
      id: "block-2",
      title: "Style",
      content: "Keep replies concise.",
      order_no: 1,
    };
    const savedFirstBlock = {
      ...promptBlock,
      title: "Edited opening",
      order_no: 1,
    };
    promptApiMocks.updateBlock.mockResolvedValueOnce(savedFirstBlock);
    promptApiMocks.reorderBlocks.mockResolvedValueOnce([
      { ...secondBlock, order_no: 0 },
      savedFirstBlock,
    ]);

    render(<PromptCanvas template={makeTemplate([promptBlock, secondBlock])} />);

    fireEvent.click(screen.getByRole("button", { name: "expandBlock:Opening" }));
    fireEvent.change(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }), {
      target: { value: "Edited opening" },
    });

    fireEvent.click(screen.getByTestId("test-reorder-blocks"));

    await waitFor(() => {
      expect(promptApiMocks.reorderBlocks).toHaveBeenCalledWith("template-1", [
        "block-2",
        "block-1",
      ]);
    });
    expect(promptApiMocks.updateBlock).toHaveBeenCalledWith(promptBlock.id, {
      title: "Edited opening",
    });
    expect(promptApiMocks.updateBlock.mock.invocationCallOrder[0])
      .toBeLessThan(promptApiMocks.reorderBlocks.mock.invocationCallOrder[0]);

    expect(await screen.findByRole("button", {
      name: "dragBlockFor:Edited opening",
    })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "dragBlockFor:Opening" }))
      .not.toBeInTheDocument();
  });

  it("freezes block editing controls while a reorder save is in flight", async () => {
    const secondBlock: PromptBlock = {
      ...promptBlock,
      id: "block-2",
      title: "Style",
      content: "Keep replies concise.",
      order_no: 1,
    };
    const reorderRequest = createDeferred<PromptBlock[]>();
    promptApiMocks.reorderBlocks.mockReturnValueOnce(reorderRequest.promise);

    render(<PromptCanvas template={makeTemplate([promptBlock, secondBlock])} />);

    fireEvent.click(screen.getByRole("button", { name: "expandBlock:Opening" }));
    await act(async () => {
      fireEvent.click(screen.getByTestId("test-reorder-blocks"));
      await Promise.resolve();
    });

    await screen.findByRole("status", { name: "reorderingBlocksFor:Warm Chat" });
    expect(screen.getByRole("button", { name: "batchActions" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "batchActions" }))
      .toHaveAttribute("aria-busy", "false");
    expect(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }))
      .toHaveAttribute("aria-busy", "false");
    expect(screen.getByRole("switch", { name: "blockInclusion:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "blockActionsFor:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("combobox", { name: "fields.roleFor:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("textbox", { name: "fields.contentFor:Opening" }))
      .toBeDisabled();

    fireEvent.click(screen.getByRole("switch", { name: "blockInclusion:Opening" }));
    fireEvent.change(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }), {
      target: { value: "Ignored title" },
    });

    expect(promptApiMocks.updateBlock).not.toHaveBeenCalled();

    await act(async () => {
      reorderRequest.resolve([
        { ...secondBlock, order_no: 0 },
        { ...promptBlock, order_no: 1 },
      ]);
      await reorderRequest.promise;
    });

    await waitFor(() => {
      expect(screen.queryByRole("status", { name: "reorderingBlocksFor:Warm Chat" }))
        .not.toBeInTheDocument();
    });
    expect(screen.getByRole("switch", { name: "blockInclusion:Opening" }))
      .not.toBeDisabled();
    expect(screen.getByRole("button", { name: "blockActionsFor:Opening" }))
      .not.toBeDisabled();
    expect(screen.getByRole("button", { name: "batchActions" }))
      .not.toBeDisabled();
    expect(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }))
      .not.toBeDisabled();
  });

  it("rolls back batch updates and shows the concrete failure", async () => {
    const user = userEvent.setup();
    const onRefresh = vi.fn();
    promptApiMocks.updateBlock.mockRejectedValueOnce(new Error("batch update offline"));

    render(<PromptCanvas template={makeTemplate([promptBlock])} onRefresh={onRefresh} />);

    const batchActionsButton = screen.getByRole("button", { name: "batchActions" });
    expect(batchActionsButton).toHaveAttribute("title", "batchActions");

    await user.click(batchActionsButton);
    const enableAllItem = await screen.findByRole("menuitem", {
      name: "enableAllBlocks",
    });
    expect(enableAllItem).toHaveAttribute("title", "enableAllBlocks");
    expect(screen.getByRole("menuitem", { name: "disableAllBlocks" }))
      .toHaveAttribute("title", "allBlocksAlreadyDisabled");
    await user.click(enableAllItem);

    let alert: HTMLElement | null = null;
    await waitFor(() => {
      alert = screen.getByRole("alert", { name: "batchUpdateFailed" });
      expect(alert).toHaveAccessibleDescription("batch update offline");
    });
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(onRefresh).toHaveBeenCalled();
    expect(promptApiMocks.updateBlock).toHaveBeenCalledWith(promptBlock.id, {
      enabled: true,
    });
  });

  it("marks batch updates busy and blocks duplicate batch actions", async () => {
    const user = userEvent.setup();
    const updateRequest = createDeferred<PromptBlock>();
    promptApiMocks.updateBlock.mockReturnValueOnce(updateRequest.promise);

    render(<PromptCanvas template={makeTemplate([promptBlock])} />);

    const batchActionsButton = screen.getByRole("button", { name: "batchActions" });
    await user.click(batchActionsButton);
    const enableAllItem = await screen.findByRole("menuitem", {
      name: "enableAllBlocks",
    });
    expect(enableAllItem).toHaveAttribute("title", "enableAllBlocks");
    await user.click(enableAllItem);

    expect(batchActionsButton).toHaveAttribute("aria-busy", "true");
    expect(batchActionsButton).toHaveAccessibleName("updatingBlocks");
    expect(batchActionsButton).toHaveAttribute("title", "updatingBlocks");
    expect(batchActionsButton).toBeDisabled();

    await user.click(batchActionsButton);

    expect(promptApiMocks.updateBlock).toHaveBeenCalledTimes(1);

    await act(async () => {
      updateRequest.resolve({
        ...promptBlock,
        enabled: true,
      });
      await updateRequest.promise;
    });

    await waitFor(() => {
      expect(batchActionsButton).not.toBeDisabled();
    });
    expect(batchActionsButton).toHaveAttribute("aria-busy", "false");
    expect(batchActionsButton).toHaveAccessibleName("batchActions");
    expect(batchActionsButton).toHaveAttribute("title", "batchActions");
  });

  it("freezes block editing controls while a batch update is in flight", async () => {
    const user = userEvent.setup();
    const updateRequest = createDeferred<PromptBlock>();
    promptApiMocks.updateBlock.mockReturnValueOnce(updateRequest.promise);

    render(<PromptCanvas template={makeTemplate([promptBlock])} />);

    fireEvent.click(screen.getByRole("button", { name: "expandBlock:Opening" }));
    await user.click(screen.getByRole("button", { name: "batchActions" }));
    await user.click(await screen.findByRole("menuitem", {
      name: "enableAllBlocks",
    }));

    expect(screen.getByRole("button", { name: "updatingBlocks" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }))
      .toHaveAttribute("aria-busy", "false");
    expect(screen.getByRole("button", { name: "dragBlockFor:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "dragBlockFor:Opening" }))
      .toHaveAttribute("aria-busy", "false");
    expect(screen.getByRole("switch", { name: "blockInclusion:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("button", { name: "blockActionsFor:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("combobox", { name: "fields.roleFor:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }))
      .toBeDisabled();
    expect(screen.getByRole("textbox", { name: "fields.contentFor:Opening" }))
      .toBeDisabled();

    fireEvent.change(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }), {
      target: { value: "Ignored during batch" },
    });

    expect(promptApiMocks.updateBlock).toHaveBeenCalledTimes(1);

    await act(async () => {
      updateRequest.resolve({
        ...promptBlock,
        enabled: true,
      });
      await updateRequest.promise;
    });

    expect(screen.getByRole("button", { name: "batchActions" }))
      .not.toBeDisabled();
    expect(screen.getByRole("button", { name: "addBlockFor:Warm Chat" }))
      .not.toBeDisabled();
    expect(screen.getByRole("button", { name: "dragBlockFor:Opening" }))
      .not.toBeDisabled();
  });

  it("shows per-block save feedback during batch updates", async () => {
    const user = userEvent.setup();
    const secondBlock: PromptBlock = {
      ...promptBlock,
      id: "block-2",
      title: "Style",
      content: "Keep replies concise.",
      order_no: 1,
    };
    const firstUpdate = createDeferred<PromptBlock>();
    const secondUpdate = createDeferred<PromptBlock>();
    promptApiMocks.updateBlock
      .mockReturnValueOnce(firstUpdate.promise)
      .mockReturnValueOnce(secondUpdate.promise);

    render(<PromptCanvas template={makeTemplate([promptBlock, secondBlock])} />);

    await user.click(screen.getByRole("button", { name: "batchActions" }));
    await user.click(await screen.findByRole("menuitem", {
      name: "enableAllBlocks",
    }));

    expect(screen.getByRole("status", { name: "savingBlockFor:Opening" }))
      .toBeInTheDocument();
    expect(screen.getByRole("status", { name: "savingBlockFor:Style" }))
      .toBeInTheDocument();

    await act(async () => {
      firstUpdate.resolve({
        ...promptBlock,
        enabled: true,
      });
      secondUpdate.resolve({
        ...secondBlock,
        enabled: true,
      });
      await Promise.all([firstUpdate.promise, secondUpdate.promise]);
    });

    expect(screen.getByRole("status", { name: "savedBlockFor:Opening" }))
      .toBeInTheDocument();
    expect(screen.getByRole("status", { name: "savedBlockFor:Style" }))
      .toBeInTheDocument();
  });

  it("saves pending block edits together with batch inclusion toggles", async () => {
    const user = userEvent.setup();
    promptApiMocks.updateBlock.mockImplementation(async (_blockId, data) => ({
      ...promptBlock,
      ...data,
    }));

    render(<PromptCanvas template={makeTemplate([promptBlock])} />);

    fireEvent.click(screen.getByRole("button", { name: "expandBlock:Opening" }));
    fireEvent.change(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }), {
      target: { value: "Batch title" },
    });

    expect(promptApiMocks.updateBlock).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "batchActions" }));
    await user.click(await screen.findByRole("menuitem", {
      name: "enableAllBlocks",
    }));

    expect(promptApiMocks.updateBlock).toHaveBeenCalledTimes(1);
    expect(promptApiMocks.updateBlock).toHaveBeenCalledWith(promptBlock.id, {
      title: "Batch title",
      enabled: true,
    });
    expect(screen.getByRole("switch", { name: "blockInclusion:Batch title" }))
      .toHaveAttribute("aria-checked", "true");

    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 600));
    });

    expect(promptApiMocks.updateBlock).toHaveBeenCalledTimes(1);
  });

  it("uses returned blocks after batch inclusion saves pending edits", async () => {
    const user = userEvent.setup();
    promptApiMocks.updateBlock.mockResolvedValueOnce({
      ...promptBlock,
      title: "Server title",
      enabled: true,
    });

    render(<PromptCanvas template={makeTemplate([promptBlock])} />);

    fireEvent.click(screen.getByRole("button", { name: "expandBlock:Opening" }));
    fireEvent.change(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }), {
      target: { value: "Client title" },
    });

    await user.click(screen.getByRole("button", { name: "batchActions" }));
    await user.click(await screen.findByRole("menuitem", {
      name: "enableAllBlocks",
    }));

    expect(promptApiMocks.updateBlock).toHaveBeenCalledWith(promptBlock.id, {
      title: "Client title",
      enabled: true,
    });
    expect(await screen.findByDisplayValue("Server title")).toBeInTheDocument();
    expect(screen.queryByDisplayValue("Client title")).not.toBeInTheDocument();
  });

  it("disables no-op batch toggle menu items", async () => {
    const user = userEvent.setup();

    const enabledBlock: PromptBlock = {
      ...promptBlock,
      enabled: true,
    };

    const { rerender } = render(<PromptCanvas template={makeTemplate([promptBlock])} />);

    await user.click(screen.getByRole("button", { name: "batchActions" }));

    const disabledDisableAllItem = await screen.findByRole("menuitem", {
      name: "disableAllBlocks",
    });
    expect(disabledDisableAllItem).toHaveAttribute("aria-disabled", "true");
    expect(disabledDisableAllItem).toHaveAttribute("title", "allBlocksAlreadyDisabled");
    expect(screen.getByRole("menuitem", { name: "enableAllBlocks" }))
      .not.toHaveAttribute("aria-disabled", "true");
    expect(screen.getByRole("menuitem", { name: "enableAllBlocks" }))
      .toHaveAttribute("title", "enableAllBlocks");
    await user.click(disabledDisableAllItem);
    expect(promptApiMocks.updateBlock).not.toHaveBeenCalled();

    await user.keyboard("{Escape}");

    rerender(<PromptCanvas template={makeTemplate([enabledBlock])} />);

    await user.click(screen.getByRole("button", { name: "batchActions" }));

    const disabledEnableAllItem = await screen.findByRole("menuitem", {
      name: "enableAllBlocks",
    });
    expect(disabledEnableAllItem).toHaveAttribute("aria-disabled", "true");
    expect(disabledEnableAllItem).toHaveAttribute("title", "allBlocksAlreadyEnabled");
    expect(screen.getByRole("menuitem", { name: "disableAllBlocks" }))
      .not.toHaveAttribute("aria-disabled", "true");
    expect(screen.getByRole("menuitem", { name: "disableAllBlocks" }))
      .toHaveAttribute("title", "disableAllBlocks");
    await user.click(disabledEnableAllItem);
    expect(promptApiMocks.updateBlock).not.toHaveBeenCalled();
  });

  it("names and disables no-op expand and collapse all block controls", async () => {
    const user = userEvent.setup();

    render(<PromptCanvas template={makeTemplate([promptBlock])} />);

    const expandAllButton = screen.getByRole("button", { name: "expandAllBlocks" });
    const collapseAllButton = screen.getByRole("button", { name: "collapseAllBlocks" });

    expect(expandAllButton).toHaveAttribute("title", "expandAllBlocks");
    expect(expandAllButton).not.toBeDisabled();
    expect(collapseAllButton).toHaveAttribute("title", "allBlocksAlreadyCollapsed");
    expect(collapseAllButton).toBeDisabled();

    await user.click(expandAllButton);

    expect(expandAllButton).toBeDisabled();
    expect(expandAllButton).toHaveAttribute("title", "allBlocksAlreadyExpanded");
    expect(collapseAllButton).not.toBeDisabled();
    expect(collapseAllButton).toHaveAttribute("title", "collapseAllBlocks");

    await user.click(collapseAllButton);

    expect(expandAllButton).not.toBeDisabled();
    expect(expandAllButton).toHaveAttribute("title", "expandAllBlocks");
    expect(collapseAllButton).toBeDisabled();
    expect(collapseAllButton).toHaveAttribute("title", "allBlocksAlreadyCollapsed");
  });

  it("keeps flushed edits as the rollback baseline for later save failures", async () => {
    const canvasRef = createRef<PromptCanvasRef>();
    promptApiMocks.updateBlock
      .mockResolvedValueOnce({
        ...promptBlock,
        title: "Committed title",
      })
      .mockRejectedValueOnce(new Error("toggle offline"));

    render(<PromptCanvas ref={canvasRef} template={makeTemplate([promptBlock])} />);

    fireEvent.click(screen.getByRole("button", { name: "expandBlock:Opening" }));
    fireEvent.change(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }), {
      target: { value: "Committed title" },
    });

    await act(async () => {
      await canvasRef.current?.flushPendingSaves();
    });

    expect(screen.getByDisplayValue("Committed title")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("switch", {
      name: "blockInclusion:Committed title",
    }));

    const alert = await screen.findByRole("alert", { name: "saveFailed" });
    expect(alert).toHaveAccessibleDescription("toggle offline");
    expect(screen.getByDisplayValue("Committed title")).toBeInTheDocument();
    expect(screen.queryByDisplayValue("Opening")).not.toBeInTheDocument();
  });

  it("flushes pending title edits through the ref and exposes failures", async () => {
    const user = userEvent.setup();
    const canvasRef = createRef<PromptCanvasRef>();
    promptApiMocks.updateBlock.mockRejectedValueOnce(new Error("autosave offline"));

    render(<PromptCanvas ref={canvasRef} template={makeTemplate([promptBlock])} />);

    await user.click(screen.getByText("Opening"));
    const titleInput = screen.getByRole("textbox", { name: "fields.titleFor:Opening" });
    await user.clear(titleInput);
    await user.type(titleInput, "Broken title");

    let flushError: unknown;
    await act(async () => {
      try {
        await canvasRef.current?.flushPendingSaves();
      } catch (error) {
        flushError = error;
      }
    });

    expect(flushError).toBeInstanceOf(Error);
    expect((flushError as Error).message).toBe("autosave offline");
    const alert = await screen.findByRole("alert", { name: "saveFailed" });
    expect(alert).toHaveAccessibleDescription("autosave offline");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(screen.getByText("Opening")).toBeInTheDocument();
    expect(promptApiMocks.updateBlock).toHaveBeenCalledWith(promptBlock.id, {
      title: "Broken title",
    });
  });
});
