import { afterEach, describe, it, expect, vi } from "vitest";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { EmptyBlocksState, PromptPreview } from "@/components/prompts/prompt-preview";
import type { RenderPreviewResult } from "@/hooks/use-prompts";

vi.mock("next-intl", () => ({
  useTranslations: () => {
    const t = (key: string, values?: Record<string, unknown>) => {
      if (typeof values?.role === "string" && typeof values?.title === "string") {
        return `${key}:${values.role}:${values.title}`;
      }
      if (typeof values?.key === "string" && typeof values?.value === "string") {
        return `${key}:${values.key}:${values.value}`;
      }
      if (
        typeof values?.name === "string" &&
        (typeof values?.count === "string" || typeof values?.count === "number")
      ) {
        return `${key}:${values.name}:${values.count}`;
      }
      if (typeof values?.name === "string") {
        return `${key}:${values.name}`;
      }
      if (typeof values?.title === "string") {
        return `${key}:${values.title}`;
      }
      return key;
    };
    return t;
  },
}));

describe("PromptPreview", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("highlights unresolved variables in preview blocks and shows shared stats", () => {
    const blockTitle = "A very long preview block title for inspecting rendered output";
    const previewResult: RenderPreviewResult = {
      total_chars: 34,
      total_token_estimate: 8,
      rendered_blocks: [
        {
          block_id: "block-1",
          role: "system",
          title: blockTitle,
          content: "Today 2026-03-05 / {{chat.current_input}}",
          segments: [
            { kind: "text", text: "Today ", full_key: null },
            { kind: "resolved_variable", text: "2026-03-05", full_key: "system.date" },
            { kind: "text", text: " / ", full_key: null },
            {
              kind: "unresolved_variable",
              text: "{{chat.current_input}}",
              full_key: "chat.current_input",
            },
          ],
        },
      ],
    };

    render(<PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />);

    const resolved = screen.getByText("2026-03-05");
    const unresolved = screen.getByText("{{chat.current_input}}");
    const resolvedStatus = screen.getByText("resolvedVariableStatus");
    const unresolvedStatus = screen.getByText("unresolvedVariableStatus");
    const unresolvedKey = screen.getByText("chat.current_input");

    expect(resolved.closest("span")?.className).toContain("bg-primary/15");
    expect(resolved.closest("span")).toHaveAttribute(
      "aria-label",
      "resolvedVariableLabel:system.date:2026-03-05",
    );
    expect(resolved.closest("span")).toHaveAttribute(
      "title",
      "resolvedVariableLabel:system.date:2026-03-05",
    );
    expect(unresolved.closest("span")?.className).toContain("bg-amber-500/15");
    expect(unresolved.closest("span")).toHaveAttribute(
      "aria-label",
      "unresolvedVariableLabel:chat.current_input:{{chat.current_input}}",
    );
    expect(unresolved.closest("span")).toHaveAttribute(
      "title",
      "unresolvedVariableLabel:chat.current_input:{{chat.current_input}}",
    );
    expect(resolvedStatus).toHaveAttribute("aria-hidden", "true");
    expect(resolvedStatus.className).toContain("border-primary/30");
    expect(unresolvedStatus).toHaveAttribute("aria-hidden", "true");
    expect(unresolvedStatus.className).toContain("border-amber-500/40");
    expect(unresolvedKey.className).toContain("border-amber-500/30");
    expect(unresolvedKey).toHaveAttribute("aria-hidden", "true");
    expect(unresolvedKey).toHaveAttribute("title", "chat.current_input");
    expect(screen.getByRole("region", { name: "previewRegionFor:Warm Chat" }))
      .toBeInTheDocument();
    expect(screen.getByRole("list", { name: "previewBlocksFor:Warm Chat" }))
      .toBeInTheDocument();
    const previewBlock = screen.getByRole("listitem", {
      name: `previewBlockLabel:roleOptions.system:${blockTitle}`,
    });
    expect(previewBlock).toHaveAttribute(
      "title",
      `previewBlockLabel:roleOptions.system:${blockTitle}`,
    );
    const visibleBlockTitle = screen.getByText(blockTitle);
    expect(visibleBlockTitle).toHaveAttribute("title", blockTitle);
    expect(visibleBlockTitle.className).toContain("truncate");
    expect(screen.getByText("roleOptions.system")).toBeInTheDocument();
    const totalChars = screen.getByTestId("prompt-preview-total-chars");
    expect(totalChars).toHaveTextContent("34");
    expect(totalChars).toHaveAttribute("aria-label", "stats.totalCharsFor:Warm Chat:34");
    expect(totalChars).toHaveAttribute("title", "stats.totalCharsFor:Warm Chat:34");
    const totalTokens = screen.getByTestId("prompt-preview-total-tokens");
    expect(totalTokens).toHaveTextContent("8");
    expect(totalTokens).toHaveAttribute("aria-label", "stats.totalTokensFor:Warm Chat:8");
    expect(totalTokens).toHaveAttribute("title", "stats.totalTokensFor:Warm Chat:8");
    const totalBlocks = screen.getByTestId("prompt-preview-total-blocks");
    expect(totalBlocks).toHaveTextContent("1");
    expect(totalBlocks).toHaveAttribute("aria-label", "stats.totalBlocksFor:Warm Chat:1");
    expect(totalBlocks).toHaveAttribute("title", "stats.totalBlocksFor:Warm Chat:1");
    expect(screen.queryByTestId("prompt-preview-empty-blocks")).not.toBeInTheDocument();
    const resolvedVariables = screen.getByTestId("prompt-preview-resolved-variables");
    expect(resolvedVariables).toHaveTextContent("1");
    expect(resolvedVariables).toHaveAttribute(
      "aria-label",
      "stats.resolvedVariablesFor:Warm Chat:1",
    );
    expect(resolvedVariables).toHaveAttribute(
      "title",
      "stats.resolvedVariablesFor:Warm Chat:1",
    );
    const unresolvedVariables = screen.getByTestId("prompt-preview-unresolved-variables");
    expect(unresolvedVariables).toHaveTextContent("1");
    expect(unresolvedVariables).toHaveAttribute(
      "aria-label",
      "stats.unresolvedVariablesFor:Warm Chat:1",
    );
    expect(unresolvedVariables).toHaveAttribute(
      "title",
      "stats.unresolvedVariablesFor:Warm Chat:1",
    );
    expect(unresolvedVariables.className).toContain("border-amber-500/40");
    const unresolvedWarning = screen.getByTestId("prompt-preview-unresolved-warning");
    expect(unresolvedWarning).toHaveTextContent("unresolvedVariablesWarningFor:Warm Chat:1");
    expect(unresolvedWarning).toHaveAttribute(
      "title",
      "unresolvedVariablesWarningFor:Warm Chat:1",
    );
  });

  it("matches unresolved variable warnings to preview copy availability", () => {
    const previewResult: RenderPreviewResult = {
      total_chars: 31,
      total_token_estimate: 7,
      rendered_blocks: [
        {
          block_id: "block-unresolved-copy-state",
          role: "system",
          title: "Unresolved copy state",
          content: "Waiting on {{chat.current_input}}",
          segments: [
            { kind: "text", text: "Waiting on ", full_key: null },
            {
              kind: "unresolved_variable",
              text: "{{chat.current_input}}",
              full_key: "chat.current_input",
            },
          ],
        },
      ],
    };

    const { rerender } = render(
      <PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />,
    );

    const warning = screen.getByTestId("prompt-preview-unresolved-warning");
    expect(warning).toHaveTextContent("unresolvedVariablesWarningFor:Warm Chat:1");
    expect(warning).toHaveAttribute("title", "unresolvedVariablesWarningFor:Warm Chat:1");

    rerender(
      <PromptPreview previewResult={previewResult} loading templateName="Warm Chat" />,
    );

    expect(screen.getByTestId("prompt-preview-unresolved-warning"))
      .toHaveTextContent("unresolvedVariablesRefreshingWarningFor:Warm Chat:1");
    expect(screen.getByTestId("prompt-preview-unresolved-warning")).toHaveAttribute(
      "title",
      "unresolvedVariablesRefreshingWarningFor:Warm Chat:1",
    );

    rerender(
      <PromptPreview
        previewResult={previewResult}
        loading={false}
        error="Render failed"
        templateName="Warm Chat"
      />,
    );

    expect(screen.getByTestId("prompt-preview-unresolved-warning"))
      .toHaveTextContent("unresolvedVariablesStaleWarningFor:Warm Chat:1");
    expect(screen.getByTestId("prompt-preview-unresolved-warning")).toHaveAttribute(
      "title",
      "unresolvedVariablesStaleWarningFor:Warm Chat:1",
    );
  });

  it("announces loading while rendering an empty preview", () => {
    render(<PromptPreview previewResult={null} loading={true} templateName="Warm Chat" />);

    expect(screen.getByRole("status", { name: "previewLoadingFor:Warm Chat" }))
      .toHaveAttribute("title", "previewLoadingFor:Warm Chat");
    const pendingStatus = screen.getByRole("status", {
      name: "previewPendingTitleFor:Warm Chat",
    });
    expect(pendingStatus).toHaveAccessibleDescription("previewPendingDescription");
    expect(pendingStatus.closest("[aria-busy='true']")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "previewRegionFor:Warm Chat" }))
      .toHaveAttribute("aria-busy", "true");
  });

  it("explains when the rendered preview contains no blocks", () => {
    const previewResult: RenderPreviewResult = {
      total_chars: 0,
      total_token_estimate: 0,
      rendered_blocks: [],
    };

    render(<PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />);

    const emptyPreview = screen.getByRole("status", {
      name: "previewEmptyTitleFor:Warm Chat",
    });
    expect(emptyPreview).toHaveAccessibleDescription("previewEmptyDescription");
    expect(screen.getByTestId("prompt-preview-total-chars")).toHaveAttribute(
      "title",
      "stats.totalCharsFor:Warm Chat:0",
    );
    expect(screen.getByTestId("prompt-preview-total-chars")).toHaveTextContent("0");
    expect(screen.getByTestId("prompt-preview-total-tokens")).toHaveAttribute(
      "title",
      "stats.totalTokensFor:Warm Chat:0",
    );
    expect(screen.getByTestId("prompt-preview-total-tokens")).toHaveTextContent("0");
    expect(screen.getByTestId("prompt-preview-total-blocks")).toHaveAttribute(
      "title",
      "stats.totalBlocksFor:Warm Chat:0",
    );
    expect(screen.getByTestId("prompt-preview-total-blocks")).toHaveTextContent("0");
    expect(screen.queryByTestId("prompt-preview-empty-blocks")).not.toBeInTheDocument();
    expect(screen.getByTestId("prompt-preview-resolved-variables")).toHaveAttribute(
      "title",
      "stats.resolvedVariablesFor:Warm Chat:0",
    );
    expect(screen.getByTestId("prompt-preview-resolved-variables")).toHaveTextContent("0");
    expect(screen.getByTestId("prompt-preview-unresolved-variables")).toHaveAttribute(
      "title",
      "stats.unresolvedVariablesFor:Warm Chat:0",
    );
    expect(screen.getByTestId("prompt-preview-unresolved-variables")).toHaveTextContent("0");
    expect(screen.queryByTestId("prompt-preview-unresolved-warning")).not.toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "previewBlocksFor:Warm Chat" }))
      .not.toBeInTheDocument();
  });

  it("disables preview copy actions and explains blocks with no rendered content", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn();
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    const previewResult: RenderPreviewResult = {
      total_chars: 4,
      total_token_estimate: 0,
      rendered_blocks: [
        {
          block_id: "block-empty-copy",
          role: "system",
          title: "Empty block",
          content: " \n  ",
          segments: [],
        },
      ],
    };

    render(<PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />);

    const copyAllButton = screen.getByRole("button", {
      name: "copyPreviewEmptyFor:Warm Chat",
    });
    expect(copyAllButton).toBeDisabled();
    expect(copyAllButton).toHaveTextContent("copyPreviewEmpty");
    expect(copyAllButton).toHaveAttribute("title", "copyPreviewEmptyFor:Warm Chat");
    const emptyBlocks = screen.getByTestId("prompt-preview-empty-blocks");
    expect(emptyBlocks).toHaveTextContent("1");
    expect(emptyBlocks).toHaveAttribute("aria-label", "stats.emptyBlocksFor:Warm Chat:1");
    expect(emptyBlocks).toHaveAttribute("title", "stats.emptyBlocksFor:Warm Chat:1");
    const blockCopyButton = screen.getByRole("button", {
      name: "copyPreviewBlockEmptyFor:Empty block",
    });
    expect(blockCopyButton).toBeDisabled();
    expect(blockCopyButton).toHaveTextContent("copyPreviewBlockEmpty");
    expect(blockCopyButton).toHaveAttribute(
      "title",
      "copyPreviewBlockEmptyFor:Empty block",
    );
    const emptyContent = screen.getByText("previewBlockEmptyContent");
    expect(emptyContent).toHaveAttribute(
      "aria-label",
      "previewBlockEmptyContentFor:Empty block",
    );
    expect(emptyContent).toHaveAttribute("title", "previewBlockEmptyContentFor:Empty block");

    await user.click(copyAllButton);
    await user.click(blockCopyButton);

    expect(writeText).not.toHaveBeenCalled();
    expect(screen.queryByText("copyPreviewCopiedFor:Warm Chat")).not.toBeInTheDocument();
    expect(screen.queryByText("copyPreviewBlockCopiedFor:Empty block")).not.toBeInTheDocument();
  });

  it("keeps refresh state named while showing the last rendered preview", () => {
    const previewResult: RenderPreviewResult = {
      total_chars: 12,
      total_token_estimate: 3,
      rendered_blocks: [
        {
          block_id: "block-1",
          role: "user",
          title: "User block",
          content: "Hello",
          segments: [],
        },
      ],
    };

    render(
      <PromptPreview
        previewResult={previewResult}
        loading={true}
        error="Render failed"
        templateName="Warm Chat"
      />,
    );

    expect(screen.getByRole("status", { name: "previewLoadingFor:Warm Chat" }))
      .toBeInTheDocument();
    const alert = screen.getByRole("alert", { name: "previewFailed" });
    expect(alert).toHaveAccessibleDescription("Render failed");
    expect(alert).toHaveTextContent("Render failed");
    expect(screen.getByTestId("prompt-preview-total-chars").closest("[aria-busy='true']")).toBeInTheDocument();
  });

  it("blocks stale preview copy actions while the preview is refreshing", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    const previewResult: RenderPreviewResult = {
      total_chars: 12,
      total_token_estimate: 3,
      rendered_blocks: [
        {
          block_id: "block-refresh-copy",
          role: "system",
          title: "Refreshing block",
          content: "Last rendered content",
          segments: [],
        },
      ],
    };

    render(<PromptPreview previewResult={previewResult} loading templateName="Warm Chat" />);

    const copyAllButton = screen.getByRole("button", {
      name: "copyPreviewRefreshingFor:Warm Chat",
    });
    expect(copyAllButton).toBeDisabled();
    expect(copyAllButton).toHaveTextContent("copyPreviewRefreshing");
    expect(copyAllButton).toHaveAttribute("title", "copyPreviewRefreshingFor:Warm Chat");
    const blockCopyButton = screen.getByRole("button", {
      name: "copyPreviewBlockRefreshingFor:Refreshing block",
    });
    expect(blockCopyButton).toBeDisabled();
    expect(blockCopyButton).toHaveTextContent("copyPreviewBlockRefreshing");
    expect(blockCopyButton).toHaveAttribute(
      "title",
      "copyPreviewBlockRefreshingFor:Refreshing block",
    );

    await user.click(copyAllButton);
    await user.click(blockCopyButton);

    expect(writeText).not.toHaveBeenCalled();
  });

  it("copies the raw rendered block content without diagnostic chip text", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    const blockTitle = "Copyable block";
    const previewResult: RenderPreviewResult = {
      total_chars: 42,
      total_token_estimate: 9,
      rendered_blocks: [
        {
          block_id: "block-copy",
          role: "assistant",
          title: blockTitle,
          content: "Resolved 2026-03-05 and unresolved {{chat.current_input}}",
          segments: [
            { kind: "text", text: "Resolved ", full_key: null },
            { kind: "resolved_variable", text: "2026-03-05", full_key: "system.date" },
            { kind: "text", text: " and unresolved ", full_key: null },
            {
              kind: "unresolved_variable",
              text: "{{chat.current_input}}",
              full_key: "chat.current_input",
            },
          ],
        },
      ],
    };

    const { rerender } = render(
      <PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />,
    );

    const copyButton = screen.getByRole("button", {
      name: `copyPreviewBlockFor:${blockTitle}`,
    });
    await user.click(copyButton);

    expect(writeText).toHaveBeenCalledWith(
      "Resolved 2026-03-05 and unresolved {{chat.current_input}}",
    );
    expect(writeText).not.toHaveBeenCalledWith(expect.stringContaining("resolvedVariableStatus"));
    expect(copyButton).toHaveTextContent("copyPreviewBlockCopied");
    expect(copyButton).toHaveAttribute("title", `copyPreviewBlockCopiedFor:${blockTitle}`);
    const blockCopyStatus = screen.getByText(`copyPreviewBlockCopiedFor:${blockTitle}`);
    expect(blockCopyStatus).toHaveAttribute("role", "status");

    rerender(
      <PromptPreview
        previewResult={{
          ...previewResult,
          total_chars: 50,
          rendered_blocks: [
            {
              ...previewResult.rendered_blocks[0],
              content: "Updated rendered content",
            },
          ],
        }}
        loading={false}
        templateName="Warm Chat"
      />,
    );

    expect(screen.getByRole("button", { name: `copyPreviewBlockFor:${blockTitle}` }))
      .toHaveTextContent("copyPreviewBlock");
  });

  it("copies the full rendered preview content in block order", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    const previewResult: RenderPreviewResult = {
      total_chars: 75,
      total_token_estimate: 15,
      rendered_blocks: [
        {
          block_id: "block-copy-all-1",
          role: "system",
          title: "System context",
          content: "System line with 2026-03-05",
          segments: [
            { kind: "text", text: "System line with ", full_key: null },
            { kind: "resolved_variable", text: "2026-03-05", full_key: "system.date" },
          ],
        },
        {
          block_id: "block-copy-all-2",
          role: "assistant",
          title: "Whitespace note",
          content: " \n  ",
          segments: [],
        },
        {
          block_id: "block-copy-all-3",
          role: "user",
          title: "User input",
          content: "User line with {{chat.current_input}}",
          segments: [
            { kind: "text", text: "User line with ", full_key: null },
            {
              kind: "unresolved_variable",
              text: "{{chat.current_input}}",
              full_key: "chat.current_input",
            },
          ],
        },
      ],
    };

    render(<PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />);

    const emptyBlocks = screen.getByTestId("prompt-preview-empty-blocks");
    expect(emptyBlocks).toHaveTextContent("1");
    expect(emptyBlocks).toHaveAttribute("aria-label", "stats.emptyBlocksFor:Warm Chat:1");
    expect(emptyBlocks).toHaveAttribute("title", "stats.emptyBlocksFor:Warm Chat:1");
    const copyAllButton = screen.getByRole("button", {
      name: "copyPreviewWithSkippedEmptyFor:Warm Chat:1",
    });
    expect(copyAllButton).toHaveTextContent("copyPreviewWithSkippedEmpty");
    expect(copyAllButton).toHaveAttribute(
      "title",
      "copyPreviewWithSkippedEmptyFor:Warm Chat:1",
    );
    await user.click(copyAllButton);

    expect(writeText).toHaveBeenCalledWith(
      "System line with 2026-03-05\n\nUser line with {{chat.current_input}}",
    );
    expect(writeText).not.toHaveBeenCalledWith(expect.stringContaining("resolvedVariableStatus"));
    expect(writeText).not.toHaveBeenCalledWith(expect.stringContaining("System context"));
    expect(writeText).not.toHaveBeenCalledWith(expect.stringContaining("Whitespace note"));
    expect(writeText).not.toHaveBeenCalledWith(expect.stringContaining(" \n  "));
    expect(copyAllButton).toHaveTextContent("copyPreviewCopiedWithSkippedEmpty");
    expect(copyAllButton).toHaveAttribute(
      "title",
      "copyPreviewCopiedWithSkippedEmptyFor:Warm Chat:1",
    );
    const copyAllStatus = screen.getByText(
      "copyPreviewCopiedWithSkippedEmptyFor:Warm Chat:1",
    );
    expect(copyAllStatus).toHaveAttribute("role", "status");
  });

  it("clears copied feedback after the confirmation window", async () => {
    vi.useFakeTimers();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    const previewResult: RenderPreviewResult = {
      total_chars: 17,
      total_token_estimate: 4,
      rendered_blocks: [
        {
          block_id: "block-copy-reset",
          role: "system",
          title: "Reset block",
          content: "Reset block text",
          segments: [],
        },
      ],
    };

    render(<PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />);

    fireEvent.click(screen.getByRole("button", { name: "copyPreviewFor:Warm Chat" }));
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByRole("button", { name: "copyPreviewCopiedFor:Warm Chat" }))
      .toHaveTextContent("copyPreviewCopied");
    expect(screen.getByText("copyPreviewCopiedFor:Warm Chat")).toBeInTheDocument();

    await act(async () => {
      vi.advanceTimersByTime(2500);
    });

    expect(screen.queryByText("copyPreviewCopiedFor:Warm Chat")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "copyPreviewFor:Warm Chat" }))
      .toHaveTextContent("copyPreview");

    fireEvent.click(screen.getByRole("button", { name: "copyPreviewBlockFor:Reset block" }));
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByRole("button", { name: "copyPreviewBlockCopiedFor:Reset block" }))
      .toHaveTextContent("copyPreviewBlockCopied");
    expect(screen.getByText("copyPreviewBlockCopiedFor:Reset block")).toBeInTheDocument();

    await act(async () => {
      vi.advanceTimersByTime(2500);
    });

    expect(screen.queryByText("copyPreviewBlockCopiedFor:Reset block")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "copyPreviewBlockFor:Reset block" }))
      .toHaveTextContent("copyPreviewBlock");
  });

  it("surfaces full preview copy failures", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockRejectedValue(new Error("clipboard blocked"));
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    const previewResult: RenderPreviewResult = {
      total_chars: 11,
      total_token_estimate: 2,
      rendered_blocks: [
        {
          block_id: "block-copy-all-error",
          role: "system",
          title: "System",
          content: "Hello world",
          segments: [],
        },
      ],
    };

    render(<PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />);

    await user.click(screen.getByRole("button", { name: "copyPreviewFor:Warm Chat" }));

    expect(writeText).toHaveBeenCalledWith("Hello world");
    expect(screen.getByRole("alert")).toHaveTextContent("clipboard blocked");
    expect(screen.getByRole("button", { name: "copyPreviewFor:Warm Chat" }))
      .toHaveTextContent("copyPreview");
  });

  it("marks copy actions busy while clipboard writes are pending", async () => {
    const user = userEvent.setup();
    let resolveFullCopy: (() => void) | undefined;
    let resolveBlockCopy: (() => void) | undefined;
    const fullCopy = new Promise<void>((resolve) => {
      resolveFullCopy = resolve;
    });
    const blockCopy = new Promise<void>((resolve) => {
      resolveBlockCopy = resolve;
    });
    const writeText = vi
      .fn()
      .mockReturnValueOnce(fullCopy)
      .mockReturnValueOnce(blockCopy);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    const previewResult: RenderPreviewResult = {
      total_chars: 17,
      total_token_estimate: 4,
      rendered_blocks: [
        {
          block_id: "block-copy-pending",
          role: "system",
          title: "Pending block",
          content: "Pending block text",
          segments: [],
        },
      ],
    };

    render(<PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />);

    await user.click(screen.getByRole("button", { name: "copyPreviewFor:Warm Chat" }));
    const pendingCopyAllButton = screen.getByRole("button", {
      name: "copyPreviewPendingFor:Warm Chat",
    });
    expect(pendingCopyAllButton).toBeDisabled();
    expect(pendingCopyAllButton).toHaveAttribute("aria-busy", "true");
    expect(pendingCopyAllButton).toHaveTextContent("copyPreviewPending");
    expect(screen.getByRole("status")).toHaveTextContent("copyPreviewPendingFor:Warm Chat");
    const blockedBlockButton = screen.getByRole("button", {
      name: "copyPreviewBlockBlockedByCopyFor:Pending block",
    });
    expect(blockedBlockButton).toBeDisabled();
    expect(blockedBlockButton).toHaveAttribute("aria-busy", "false");
    expect(blockedBlockButton).toHaveTextContent("copyPreviewBlock");
    await user.click(blockedBlockButton);
    expect(writeText).toHaveBeenCalledTimes(1);

    await act(async () => {
      resolveFullCopy?.();
      await fullCopy;
    });
    await waitFor(() => {
      expect(screen.getByText("copyPreviewCopiedFor:Warm Chat")).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: "copyPreviewBlockFor:Pending block" }));
    const pendingBlockCopyButton = screen.getByRole("button", {
      name: "copyPreviewBlockPendingFor:Pending block",
    });
    expect(pendingBlockCopyButton).toBeDisabled();
    expect(pendingBlockCopyButton).toHaveAttribute("aria-busy", "true");
    expect(pendingBlockCopyButton).toHaveTextContent("copyPreviewBlockPending");
    expect(screen.getByText("copyPreviewBlockPendingFor:Pending block")).toBeInTheDocument();
    const blockedFullCopyButton = screen.getByRole("button", {
      name: "copyPreviewBlockedByCopyFor:Warm Chat",
    });
    expect(blockedFullCopyButton).toBeDisabled();
    expect(blockedFullCopyButton).toHaveAttribute("aria-busy", "false");
    expect(blockedFullCopyButton).toHaveTextContent("copyPreview");
    await user.click(blockedFullCopyButton);
    expect(writeText).toHaveBeenCalledTimes(2);

    await act(async () => {
      resolveBlockCopy?.();
      await blockCopy;
    });
    await waitFor(() => {
      expect(screen.getByText("copyPreviewBlockCopiedFor:Pending block")).toBeInTheDocument();
    });
  });

  it("keeps copy feedback scoped to the latest copy action", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    const previewResult: RenderPreviewResult = {
      total_chars: 28,
      total_token_estimate: 6,
      rendered_blocks: [
        {
          block_id: "block-scope-1",
          role: "system",
          title: "Scope block one",
          content: "First scoped block",
          segments: [],
        },
        {
          block_id: "block-scope-2",
          role: "user",
          title: "Scope block two",
          content: "Second scoped block",
          segments: [],
        },
      ],
    };

    render(<PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />);

    await user.click(screen.getByRole("button", { name: "copyPreviewFor:Warm Chat" }));
    expect(screen.getByText("copyPreviewCopiedFor:Warm Chat")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "copyPreviewBlockFor:Scope block one" }));
    expect(screen.queryByText("copyPreviewCopiedFor:Warm Chat")).not.toBeInTheDocument();
    expect(screen.getByText("copyPreviewBlockCopiedFor:Scope block one")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "copyPreviewFor:Warm Chat" }));
    expect(screen.getByText("copyPreviewCopiedFor:Warm Chat")).toBeInTheDocument();
    expect(screen.queryByText("copyPreviewBlockCopiedFor:Scope block one"))
      .not.toBeInTheDocument();
    expect(writeText).toHaveBeenLastCalledWith("First scoped block\n\nSecond scoped block");
  });

  it("clears stale copy feedback when the template identity changes", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    const previewResult: RenderPreviewResult = {
      total_chars: 33,
      total_token_estimate: 7,
      rendered_blocks: [
        {
          block_id: "block-template-scope",
          role: "system",
          title: "Scoped template block",
          content: "Template scoped content",
          segments: [],
        },
      ],
    };

    const { rerender } = render(
      <PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />,
    );

    await user.click(screen.getByRole("button", { name: "copyPreviewFor:Warm Chat" }));
    expect(screen.getByText("copyPreviewCopiedFor:Warm Chat")).toBeInTheDocument();

    rerender(
      <PromptPreview previewResult={previewResult} loading={false} templateName="Focus Chat" />,
    );

    expect(screen.queryByText("copyPreviewCopiedFor:Warm Chat")).not.toBeInTheDocument();
    expect(screen.queryByText("copyPreviewCopiedFor:Focus Chat")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "copyPreviewFor:Focus Chat" }))
      .toHaveTextContent("copyPreview");

    await user.click(screen.getByRole("button", { name: "copyPreviewBlockFor:Scoped template block" }));
    expect(screen.getByText("copyPreviewBlockCopiedFor:Scoped template block"))
      .toBeInTheDocument();

    rerender(
      <PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />,
    );

    expect(screen.queryByText("copyPreviewBlockCopiedFor:Scoped template block"))
      .not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "copyPreviewBlockFor:Scoped template block" }))
      .toHaveTextContent("copyPreviewBlock");
  });

  it("clears pending copy feedback when the preview starts refreshing", async () => {
    const user = userEvent.setup();
    let resolveFullCopy: (() => void) | undefined;
    const fullCopy = new Promise<void>((resolve) => {
      resolveFullCopy = resolve;
    });
    const writeText = vi.fn().mockReturnValueOnce(fullCopy);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    const previewResult: RenderPreviewResult = {
      total_chars: 22,
      total_token_estimate: 5,
      rendered_blocks: [
        {
          block_id: "block-refresh-scope",
          role: "system",
          title: "Refresh scoped block",
          content: "Refresh scoped content",
          segments: [],
        },
      ],
    };

    const { rerender } = render(
      <PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />,
    );

    await user.click(screen.getByRole("button", { name: "copyPreviewFor:Warm Chat" }));
    expect(screen.getByRole("button", { name: "copyPreviewPendingFor:Warm Chat" }))
      .toHaveTextContent("copyPreviewPending");
    expect(screen.getByText("copyPreviewPendingFor:Warm Chat")).toBeInTheDocument();

    rerender(
      <PromptPreview previewResult={previewResult} loading={true} templateName="Warm Chat" />,
    );

    expect(screen.queryByText("copyPreviewPendingFor:Warm Chat")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "copyPreviewRefreshingFor:Warm Chat" }))
      .toHaveTextContent("copyPreviewRefreshing");

    await act(async () => {
      resolveFullCopy?.();
      await fullCopy;
    });

    expect(screen.queryByText("copyPreviewCopiedFor:Warm Chat")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "copyPreviewRefreshingFor:Warm Chat" }))
      .toHaveTextContent("copyPreviewRefreshing");
  });

  it("clears pending copy feedback when a preview refresh fails", async () => {
    const user = userEvent.setup();
    let resolveFullCopy: (() => void) | undefined;
    const fullCopy = new Promise<void>((resolve) => {
      resolveFullCopy = resolve;
    });
    const writeText = vi.fn().mockReturnValueOnce(fullCopy);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    const previewResult: RenderPreviewResult = {
      total_chars: 20,
      total_token_estimate: 4,
      rendered_blocks: [
        {
          block_id: "block-error-scope",
          role: "system",
          title: "Error scoped block",
          content: "Error scoped content",
          segments: [],
        },
      ],
    };

    const { rerender } = render(
      <PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />,
    );

    await user.click(screen.getByRole("button", { name: "copyPreviewFor:Warm Chat" }));
    expect(screen.getByText("copyPreviewPendingFor:Warm Chat")).toBeInTheDocument();

    rerender(
      <PromptPreview
        previewResult={previewResult}
        loading={false}
        error="Render failed"
        templateName="Warm Chat"
      />,
    );

    expect(screen.getByRole("alert", { name: "previewFailed" }))
      .toHaveAccessibleDescription("Render failed");
    expect(screen.queryByText("copyPreviewPendingFor:Warm Chat")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "copyPreviewStaleFor:Warm Chat" }))
      .toHaveTextContent("copyPreviewStale");

    await act(async () => {
      resolveFullCopy?.();
      await fullCopy;
    });

    expect(screen.queryByText("copyPreviewCopiedFor:Warm Chat")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "copyPreviewStaleFor:Warm Chat" }))
      .toHaveTextContent("copyPreviewStale");
  });

  it("pauses preview copy actions when a refresh error makes rendered output stale", () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    const previewResult: RenderPreviewResult = {
      total_chars: 23,
      total_token_estimate: 5,
      rendered_blocks: [
        {
          block_id: "block-stale-preview",
          role: "system",
          title: "Stale block",
          content: "Previously rendered text",
          segments: [],
        },
      ],
    };

    render(
      <PromptPreview
        previewResult={previewResult}
        loading={false}
        error="Render failed"
        templateName="Warm Chat"
      />,
    );

    expect(screen.getByRole("alert", { name: "previewFailed" }))
      .toHaveAccessibleDescription("Render failed");
    expect(screen.getByText("Previously rendered text")).toBeInTheDocument();

    const copyAllButton = screen.getByRole("button", {
      name: "copyPreviewStaleFor:Warm Chat",
    });
    expect(copyAllButton).toBeDisabled();
    expect(copyAllButton).toHaveTextContent("copyPreviewStale");
    expect(copyAllButton).toHaveAttribute("aria-busy", "false");
    expect(copyAllButton).toHaveAttribute("title", "copyPreviewStaleFor:Warm Chat");

    const blockCopyButton = screen.getByRole("button", {
      name: "copyPreviewBlockStaleFor:Stale block",
    });
    expect(blockCopyButton).toBeDisabled();
    expect(blockCopyButton).toHaveTextContent("copyPreviewBlockStale");
    expect(blockCopyButton).toHaveAttribute("aria-busy", "false");
    expect(blockCopyButton).toHaveAttribute("title", "copyPreviewBlockStaleFor:Stale block");
    expect(writeText).not.toHaveBeenCalled();
  });

  it("clears stale copy feedback before same-scope retries settle", async () => {
    const user = userEvent.setup();
    let resolveFullRetry: (() => void) | undefined;
    let resolveBlockRetry: (() => void) | undefined;
    const fullRetry = new Promise<void>((resolve) => {
      resolveFullRetry = resolve;
    });
    const blockRetry = new Promise<void>((resolve) => {
      resolveBlockRetry = resolve;
    });
    const writeText = vi
      .fn()
      .mockRejectedValueOnce(new Error("full clipboard blocked"))
      .mockReturnValueOnce(fullRetry)
      .mockRejectedValueOnce(new Error("block clipboard blocked"))
      .mockReturnValueOnce(blockRetry);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    const previewResult: RenderPreviewResult = {
      total_chars: 11,
      total_token_estimate: 2,
      rendered_blocks: [
        {
          block_id: "block-copy-retry",
          role: "system",
          title: "Retry block",
          content: "Retry text",
          segments: [],
        },
      ],
    };

    render(<PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />);

    const copyAllButton = screen.getByRole("button", { name: "copyPreviewFor:Warm Chat" });
    await user.click(copyAllButton);
    expect(screen.getByRole("alert")).toHaveTextContent("full clipboard blocked");

    await user.click(copyAllButton);
    expect(screen.queryByText("full clipboard blocked")).not.toBeInTheDocument();
    resolveFullRetry?.();
    await waitFor(() => {
      expect(screen.getByText("copyPreviewCopiedFor:Warm Chat")).toBeInTheDocument();
    });

    const blockCopyButton = screen.getByRole("button", {
      name: "copyPreviewBlockFor:Retry block",
    });
    await user.click(blockCopyButton);
    expect(screen.getByRole("alert")).toHaveTextContent("block clipboard blocked");

    await user.click(blockCopyButton);
    expect(screen.queryByText("block clipboard blocked")).not.toBeInTheDocument();
    resolveBlockRetry?.();
    await waitFor(() => {
      expect(screen.getByText("copyPreviewBlockCopiedFor:Retry block")).toBeInTheDocument();
    });
  });

  it("does not start overlapping copy actions while a clipboard write is pending", async () => {
    const user = userEvent.setup();
    let resolveFullCopy: (() => void) | undefined;
    let resolveBlockCopy: (() => void) | undefined;
    const slowFullCopy = new Promise<void>((resolve) => {
      resolveFullCopy = resolve;
    });
    const slowBlockCopy = new Promise<void>((resolve) => {
      resolveBlockCopy = resolve;
    });
    const writeText = vi
      .fn()
      .mockReturnValueOnce(slowFullCopy)
      .mockReturnValueOnce(slowBlockCopy);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    const previewResult: RenderPreviewResult = {
      total_chars: 20,
      total_token_estimate: 4,
      rendered_blocks: [
        {
          block_id: "block-copy-race",
          role: "system",
          title: "Race block",
          content: "Race block text",
          segments: [],
        },
      ],
    };

    render(<PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />);

    await user.click(screen.getByRole("button", { name: "copyPreviewFor:Warm Chat" }));
    const blockedBlockButton = screen.getByRole("button", {
      name: "copyPreviewBlockBlockedByCopyFor:Race block",
    });
    expect(blockedBlockButton).toBeDisabled();
    await user.click(blockedBlockButton);
    expect(writeText).toHaveBeenCalledTimes(1);

    await act(async () => {
      resolveFullCopy?.();
      await slowFullCopy;
    });

    await waitFor(() => {
      expect(screen.getByText("copyPreviewCopiedFor:Warm Chat")).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: "copyPreviewBlockFor:Race block" }));
    const blockedFullCopyButton = screen.getByRole("button", {
      name: "copyPreviewBlockedByCopyFor:Warm Chat",
    });
    expect(blockedFullCopyButton).toBeDisabled();
    await user.click(blockedFullCopyButton);
    expect(writeText).toHaveBeenCalledTimes(2);

    await act(async () => {
      resolveBlockCopy?.();
      await slowBlockCopy;
    });

    await waitFor(() => {
      expect(screen.getByText("copyPreviewBlockCopiedFor:Race block")).toBeInTheDocument();
    });
    expect(writeText).toHaveBeenNthCalledWith(1, "Race block text");
    expect(writeText).toHaveBeenNthCalledWith(2, "Race block text");
  });

  it("surfaces preview block copy failures", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockRejectedValue(new Error("clipboard denied"));
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    const previewResult: RenderPreviewResult = {
      total_chars: 5,
      total_token_estimate: 1,
      rendered_blocks: [
        {
          block_id: "block-copy-error",
          role: "user",
          title: "Copy error block",
          content: "Hello",
          segments: [],
        },
      ],
    };

    render(<PromptPreview previewResult={previewResult} loading={false} templateName="Warm Chat" />);

    await user.click(screen.getByRole("button", { name: "copyPreviewBlockFor:Copy error block" }));

    expect(writeText).toHaveBeenCalledWith("Hello");
    expect(screen.getByRole("alert")).toHaveTextContent("clipboard denied");
    expect(screen.getByRole("button", { name: "copyPreviewBlockFor:Copy error block" }))
      .toHaveTextContent("copyPreviewBlock");
  });

  it("names preview errors before a rendered preview exists", () => {
    render(
      <PromptPreview
        previewResult={null}
        loading={false}
        error="Variables unavailable"
        templateName="Warm Chat"
      />,
    );

    const alert = screen.getByRole("alert", { name: "previewFailed" });
    expect(alert).toHaveAccessibleDescription("Variables unavailable");
    expect(alert).toHaveTextContent("Variables unavailable");
    expect(screen.getByRole("status", { name: "previewPendingTitleFor:Warm Chat" }))
      .toHaveAccessibleDescription("previewPendingDescription");
  });

  it("names the empty-state add action", async () => {
    const user = userEvent.setup();
    const onAdd = vi.fn();

    render(<EmptyBlocksState onAdd={onAdd} templateName="Warm Chat" />);

    const emptyStatus = screen.getByRole("status", { name: "emptyTitleFor:Warm Chat" });
    expect(emptyStatus).toHaveAccessibleDescription("emptyDescriptionFor:Warm Chat");
    const button = screen.getByRole("button", { name: "addFirstBlockFor:Warm Chat" });
    expect(button).toHaveAttribute("type", "button");
    expect(button).toHaveAttribute("title", "addFirstBlockFor:Warm Chat");

    await user.click(button);
    expect(onAdd).toHaveBeenCalledTimes(1);
  });

  it("marks the empty-state add action busy", () => {
    render(<EmptyBlocksState onAdd={vi.fn()} actionBusy templateName="Warm Chat" />);

    const button = screen.getByRole("button", { name: "addingBlockFor:Warm Chat" });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute("aria-busy", "true");
    expect(button).toHaveAttribute("title", "addingBlockFor:Warm Chat");
  });

  it("keeps read-only empty block states informative without an add action", () => {
    render(<EmptyBlocksState readOnly templateName="Warm Chat" />);

    const emptyStatus = screen.getByRole("status", { name: "emptyTitleFor:Warm Chat" });
    expect(emptyStatus).toHaveAccessibleDescription("emptyReadOnlyDescriptionFor:Warm Chat");
    expect(screen.queryByRole("button", { name: "addFirstBlockFor:Warm Chat" }))
      .not.toBeInTheDocument();
  });
});
