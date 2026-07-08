import { describe, it, expect, vi, beforeEach } from "vitest";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import type { ComponentProps } from "react";
import userEvent from "@testing-library/user-event";
import { PromptManagementDialog } from "@/components/prompt-management-dialog";

// Mock next-intl
vi.mock("next-intl", () => ({
  useTranslations: (ns: string) => {
    const fn = (key: string) => `${ns}.${key}`;
    fn.raw = () => ({ chat: "Chat", diary: "Diary", moment: "Moment" });
    return fn;
  },
}));

// Mock framer-motion
vi.mock("framer-motion", () => ({
  AnimatePresence: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  motion: {
    div: ({ children, ...props }: React.HTMLAttributes<HTMLDivElement>) => <div {...props}>{children}</div>,
  },
}));

// Mock scheme-impact-warning
vi.mock("@/components/scheme-impact-warning", () => ({
  SchemeImpactWarning: () => null,
}));

// Mock editor-header
vi.mock("@/components/prompts/editor-header", () => ({
  EditorHeader: ({
    boundCharacters,
    onDuplicate,
    duplicateBusy,
    onTemplateUpdate,
  }: {
    boundCharacters: Array<{ id: string; name: string; avatar_url: string | null }>;
    onDuplicate: () => void;
    duplicateBusy?: boolean;
    onTemplateUpdate: (fields: Record<string, unknown>) => void;
  }) => (
    <div data-testid="editor-header" data-bound-count={boundCharacters.length}>
      {boundCharacters.map((character) => (
        <span key={character.id}>{character.name}</span>
      ))}
      <button type="button" onClick={() => onTemplateUpdate({ temperature: 0.4 })}>
        update-template
      </button>
      <button
        type="button"
        onClick={onDuplicate}
        disabled={duplicateBusy}
        aria-busy={duplicateBusy}
        aria-label={duplicateBusy ? "duplicating-template" : "duplicate-template"}
      >
        {duplicateBusy ? "duplicating-template" : "duplicate-template"}
      </button>
    </div>
  ),
}));

// Mock prompt-canvas
vi.mock("@/components/prompts/prompt-canvas", () => {
  const FakeCanvas = () => <div data-testid="prompt-canvas" />;
  FakeCanvas.displayName = "PromptCanvas";
  return { default: FakeCanvas, PromptCanvas: FakeCanvas };
});

// Mock hooks
const usePromptSchemesMock = vi.hoisted(() => vi.fn());
const createPromptSchemeMock = vi.hoisted(() => vi.fn());
const deletePromptSchemeMock = vi.hoisted(() => vi.fn());
const createTemplateMock = vi.hoisted(() => vi.fn());
const duplicateTemplateMock = vi.hoisted(() => vi.fn());
const refreshTemplateMock = vi.hoisted(() => vi.fn());
const updateTemplateMock = vi.hoisted(() => vi.fn());
const useTemplateMock = vi.hoisted(() => vi.fn());
const fetchBoundCharactersMock = vi.hoisted(() => vi.fn());

const mockSchemes = [
  {
    id: "scheme-1",
    user_id: "u1",
    name: "Default Chat",
    scope: "chat" as const,
    template_id: "tpl-1",
    model_preset_id: null,
    temperature: 0.7,
    top_p: 1,
    max_tokens: 4096,
    reasoning_effort: null,
    enable_thinking: false,
    is_default: true,
    bound_character_count: 2,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  },
  {
    id: "scheme-2",
    user_id: "u1",
    name: "Custom Chat",
    scope: "chat" as const,
    template_id: "tpl-2",
    model_preset_id: null,
    temperature: 0.9,
    top_p: 1,
    max_tokens: 2048,
    reasoning_effort: null,
    enable_thinking: false,
    is_default: false,
    bound_character_count: 0,
    created_at: "2026-01-02T00:00:00Z",
    updated_at: "2026-01-02T00:00:00Z",
  },
];

const mockRefresh = vi.fn();

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

vi.mock("@/hooks/use-prompt-schemes", () => ({
  usePromptSchemes: usePromptSchemesMock,
  createPromptScheme: createPromptSchemeMock,
  deletePromptScheme: deletePromptSchemeMock,
  fetchSchemeBoundCharacters: vi.fn().mockResolvedValue([]),
}));

const mockTemplate = {
  id: "tpl-1",
  user_id: "u1",
  character_id: null,
  name: "Default Template",
  scope: "chat",
  is_default: true,
  model_preset_id: null,
  temperature: 0.7,
  top_p: 1,
  max_tokens: 4096,
  reasoning_effort: null,
  enable_thinking: false,
  bound_character_count: 0,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  blocks: [],
};

vi.mock("@/hooks/use-prompts", () => ({
  useTemplate: useTemplateMock,
  updateTemplate: updateTemplateMock,
  duplicateTemplate: duplicateTemplateMock,
  fetchBoundCharacters: fetchBoundCharactersMock,
  createTemplate: createTemplateMock,
}));

// Mock model presets (used by EditorHeader)
vi.mock("@/hooks/use-model-presets", () => ({
  useModelPresets: () => ({ presets: [], loading: false }),
  filterPresetsByType: () => [],
}));

describe("PromptManagementDialog", () => {
  const onOpenChange = vi.fn();
  const onChatSchemeChange = vi.fn();
  const onDiarySchemeChange = vi.fn();
  const onMomentSchemeChange = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
    usePromptSchemesMock.mockReturnValue({
      schemes: mockSchemes,
      loading: false,
      error: null,
      refresh: mockRefresh,
    });
    createTemplateMock.mockResolvedValue({ id: "tpl-new", name: "New" });
    duplicateTemplateMock.mockReset().mockResolvedValue(undefined);
    fetchBoundCharactersMock.mockResolvedValue([]);
    refreshTemplateMock.mockReset().mockResolvedValue(undefined);
    updateTemplateMock.mockReset().mockResolvedValue(undefined);
    useTemplateMock.mockReturnValue({
      template: mockTemplate,
      loading: false,
      error: null,
      refresh: refreshTemplateMock,
    });
    createPromptSchemeMock.mockResolvedValue({
      ...mockSchemes[1],
      id: "scheme-new",
      name: "New Scheme",
      template_id: "tpl-new",
    });
    deletePromptSchemeMock.mockResolvedValue(undefined);
  });

  async function renderDialog(
    props: Partial<ComponentProps<typeof PromptManagementDialog>> = {},
  ) {
    const result = render(
      <PromptManagementDialog
        open={true}
        onOpenChange={onOpenChange}
        {...props}
      />
    );

    await waitFor(() => {
      expect(screen.getByText("promptManagement.scopeChat")).toBeInTheDocument();
    });

    return result;
  }

  it("renders tabs for all three scopes when open", async () => {
    await renderDialog({
      chatSchemeId: "scheme-1",
      onChatSchemeChange,
      onDiarySchemeChange,
      onMomentSchemeChange,
      characterId: "char-1",
    });

    expect(screen.getByText("promptManagement.scopeChat")).toBeInTheDocument();
    expect(screen.getByText("promptManagement.scopeDiary")).toBeInTheDocument();
    expect(screen.getByText("promptManagement.scopeMoment")).toBeInTheDocument();
  });

  it("shows template editor when a scheme with template is selected", async () => {
    await renderDialog({
      chatSchemeId: "scheme-1",
      onChatSchemeChange,
      onDiarySchemeChange,
      onMomentSchemeChange,
      characterId: "char-1",
    });

    await waitFor(() => {
      expect(screen.getByTestId("editor-header")).toBeInTheDocument();
      expect(screen.getByTestId("prompt-canvas")).toBeInTheDocument();
    });
  });

  it("switches between tabs", async () => {
    const user = userEvent.setup();

    await renderDialog({
      chatSchemeId: "scheme-1",
      diarySchemeId: null,
      momentSchemeId: null,
      onChatSchemeChange,
      onDiarySchemeChange,
      onMomentSchemeChange,
      characterId: "char-1",
    });

    // Click diary tab
    await user.click(screen.getByText("promptManagement.scopeDiary"));

    // Diary tab content should be visible
    await waitFor(() => {
      expect(screen.getByText("promptManagement.scopeDiary")).toBeInTheDocument();
    });
  });

  it("renders in global mode without character props", async () => {
    await renderDialog();

    // Should render tabs
    expect(screen.getByText("promptManagement.scopeChat")).toBeInTheDocument();
  });

  it("shows create scheme button", async () => {
    await renderDialog({
      chatSchemeId: "scheme-1",
      onChatSchemeChange,
      characterId: "char-1",
    });

    expect(screen.getByRole("combobox", { name: "promptManagement.selectScheme" })).toBeInTheDocument();
    const createButton = screen.getByRole("button", {
      name: "promptManagement.createScheme",
    });
    expect(createButton).toHaveAttribute("title", "promptManagement.createScheme");
  });

  it("names the initial scheme loading state", async () => {
    usePromptSchemesMock.mockReturnValue({
      schemes: [],
      loading: true,
      error: null,
      refresh: mockRefresh,
    });

    await renderDialog({
      chatSchemeId: null,
      onChatSchemeChange,
      characterId: "char-1",
    });

    const loadingStatus = screen.getByRole("status", {
      name: "promptManagement.schemeLoading",
    });
    expect(loadingStatus).toHaveAccessibleDescription(
      "promptManagement.schemeLoadingDescription",
    );
    expect(screen.getByRole("combobox", { name: "promptManagement.selectScheme" })).toBeDisabled();
  });

  it("guides users to create the first scheme when none exist", async () => {
    const user = userEvent.setup();
    usePromptSchemesMock.mockReturnValue({
      schemes: [],
      loading: false,
      error: null,
      refresh: mockRefresh,
    });

    await renderDialog({
      chatSchemeId: null,
      onChatSchemeChange,
      characterId: "char-1",
    });

    const emptyStatus = screen.getByRole("status", {
      name: "promptManagement.schemeEmptyTitle",
    });
    expect(emptyStatus).toHaveAccessibleDescription(
      "promptManagement.schemeEmptyDescription",
    );

    const createButton = within(emptyStatus).getByRole("button", {
      name: "promptManagement.createScheme",
    });
    expect(createButton).toHaveAttribute("title", "promptManagement.createScheme");

    await user.click(createButton);

    expect(screen.getByRole("textbox", { name: "character.schemeName" })).toBeInTheDocument();
  });

  it("explains an unselected scheme when schemes are available", async () => {
    await renderDialog({
      chatSchemeId: null,
      onChatSchemeChange,
      characterId: "char-1",
    });

    const selectStatus = screen.getByRole("status", {
      name: "promptManagement.selectSchemeHint",
    });
    expect(selectStatus).toHaveAccessibleDescription(
      "promptManagement.selectSchemeDescription",
    );
  });

  it("explains when a selected scheme has no linked template", async () => {
    usePromptSchemesMock.mockReturnValue({
      schemes: [{ ...mockSchemes[1], id: "scheme-without-template", template_id: null }],
      loading: false,
      error: null,
      refresh: mockRefresh,
    });

    await renderDialog({
      chatSchemeId: "scheme-without-template",
      onChatSchemeChange,
      characterId: "char-1",
    });

    const noTemplateStatus = screen.getByRole("status", {
      name: "promptManagement.noTemplate",
    });
    expect(noTemplateStatus).toHaveAccessibleDescription(
      "promptManagement.noTemplateDescription",
    );
    expect(screen.queryByTestId("prompt-canvas")).not.toBeInTheDocument();
  });

  it("recovers global selection when the locally selected scheme disappears", async () => {
    usePromptSchemesMock.mockReturnValue({
      schemes: mockSchemes,
      loading: false,
      error: null,
      refresh: mockRefresh,
    });

    const { rerender } = await renderDialog();

    await waitFor(() => {
      expect(useTemplateMock).toHaveBeenCalledWith("tpl-1");
    });

    usePromptSchemesMock.mockReturnValue({
      schemes: [mockSchemes[1]],
      loading: false,
      error: null,
      refresh: mockRefresh,
    });

    rerender(<PromptManagementDialog open={true} onOpenChange={onOpenChange} />);

    await waitFor(() => {
      expect(useTemplateMock).toHaveBeenCalledWith("tpl-2");
    });
    expect(
      screen.queryByRole("status", { name: "promptManagement.noTemplate" }),
    ).not.toBeInTheDocument();
    expect(screen.getByTestId("prompt-canvas")).toBeInTheDocument();
  });

  it("confirms scheme deletion in-product and blocks duplicate deletes while pending", async () => {
    const user = userEvent.setup();
    const deleteRequest = createDeferred<void>();
    deletePromptSchemeMock.mockReturnValueOnce(deleteRequest.promise);

    await renderDialog({
      chatSchemeId: "scheme-2",
      onChatSchemeChange,
      characterId: "char-1",
    });

    const deleteButton = screen.getByRole("button", {
      name: "promptManagement.deleteSchemeFor",
    });
    expect(deleteButton).toHaveAttribute("title", "promptManagement.deleteSchemeFor");

    await user.click(deleteButton);

    const confirmDialog = await screen.findByRole("alertdialog", {
      name: "promptManagement.deleteSchemeDialogTitle",
    });
    expect(confirmDialog).toHaveAccessibleDescription(
      "promptManagement.deleteSchemeDialogDescription",
    );
    expect(deletePromptSchemeMock).not.toHaveBeenCalled();

    await user.click(
      within(confirmDialog).getByRole("button", {
        name: "promptManagement.deleteSchemeFor",
      }),
    );

    expect(deletePromptSchemeMock).toHaveBeenCalledWith("scheme-2");
    expect(deletePromptSchemeMock).toHaveBeenCalledTimes(1);
    const busyDeleteButton = await screen.findByRole("button", {
      name: "promptManagement.deletingSchemeFor",
    });
    expect(busyDeleteButton).toHaveAttribute("aria-busy", "true");
    expect(busyDeleteButton).toHaveAttribute("title", "promptManagement.deletingSchemeFor");
    expect(busyDeleteButton).toBeDisabled();

    await user.click(busyDeleteButton);

    expect(deletePromptSchemeMock).toHaveBeenCalledTimes(1);

    await act(async () => {
      deleteRequest.resolve();
      await deleteRequest.promise;
    });

    await waitFor(() => {
      expect(mockRefresh).toHaveBeenCalledTimes(1);
    });
    expect(onChatSchemeChange).toHaveBeenCalledWith(null);
  });

  it("cancels scheme deletion without calling the delete API", async () => {
    const user = userEvent.setup();

    await renderDialog({
      chatSchemeId: "scheme-2",
      onChatSchemeChange,
      characterId: "char-1",
    });

    await user.click(
      screen.getByRole("button", { name: "promptManagement.deleteSchemeFor" }),
    );

    const confirmDialog = await screen.findByRole("alertdialog", {
      name: "promptManagement.deleteSchemeDialogTitle",
    });

    await user.click(within(confirmDialog).getByRole("button", { name: "common.cancel" }));

    await waitFor(() => {
      expect(
        screen.queryByRole("alertdialog", {
          name: "promptManagement.deleteSchemeDialogTitle",
        }),
      ).not.toBeInTheDocument();
    });
    expect(deletePromptSchemeMock).not.toHaveBeenCalled();
    expect(onChatSchemeChange).not.toHaveBeenCalled();
  });

  it("ignores stale delete failures after the selected scheme changes", async () => {
    const user = userEvent.setup();
    const deleteRequest = createDeferred<void>();
    deletePromptSchemeMock.mockReturnValueOnce(deleteRequest.promise);

    const { rerender } = await renderDialog({
      chatSchemeId: "scheme-2",
      onChatSchemeChange,
      characterId: "char-1",
    });

    await user.click(
      screen.getByRole("button", { name: "promptManagement.deleteSchemeFor" }),
    );
    await user.click(
      within(
        await screen.findByRole("alertdialog", {
          name: "promptManagement.deleteSchemeDialogTitle",
        }),
      ).getByRole("button", { name: "promptManagement.deleteSchemeFor" }),
    );

    rerender(
      <PromptManagementDialog
        open={true}
        onOpenChange={onOpenChange}
        chatSchemeId="scheme-1"
        onChatSchemeChange={onChatSchemeChange}
        characterId="char-1"
      />,
    );

    await act(async () => {
      deleteRequest.reject(new Error("delete service offline"));
      try {
        await deleteRequest.promise;
      } catch {
        // The component owns the visible error; the rejected test promise is expected here.
      }
    });

    expect(screen.queryByText("delete service offline")).not.toBeInTheDocument();
    expect(onChatSchemeChange).not.toHaveBeenCalledWith(null);
  });

  it("keeps the selected scheme after delete failures and names the recovery state", async () => {
    const user = userEvent.setup();
    deletePromptSchemeMock.mockRejectedValueOnce(new Error("delete service offline"));

    await renderDialog({
      chatSchemeId: "scheme-2",
      onChatSchemeChange,
      characterId: "char-1",
    });

    await user.click(
      screen.getByRole("button", { name: "promptManagement.deleteSchemeFor" }),
    );
    await user.click(
      within(
        await screen.findByRole("alertdialog", {
          name: "promptManagement.deleteSchemeDialogTitle",
        }),
      ).getByRole("button", { name: "promptManagement.deleteSchemeFor" }),
    );

    const alert = await screen.findByRole("alert", {
      name: "promptManagement.deleteSchemeFailed",
    });
    expect(alert).toHaveAccessibleDescription("delete service offline");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(deletePromptSchemeMock).toHaveBeenCalledWith("scheme-2");
    expect(mockRefresh).not.toHaveBeenCalled();
    expect(onChatSchemeChange).not.toHaveBeenCalledWith(null);
  });

  it("clears delete errors when the user selects another scheme", async () => {
    const user = userEvent.setup();
    deletePromptSchemeMock.mockRejectedValueOnce(new Error("delete service offline"));

    await renderDialog();

    await user.click(screen.getByRole("combobox", { name: "promptManagement.selectScheme" }));
    await user.click(await screen.findByRole("option", { name: "Custom Chat" }));

    await user.click(
      await screen.findByRole("button", { name: "promptManagement.deleteSchemeFor" }),
    );
    await user.click(
      within(
        await screen.findByRole("alertdialog", {
          name: "promptManagement.deleteSchemeDialogTitle",
        }),
      ).getByRole("button", { name: "promptManagement.deleteSchemeFor" }),
    );

    expect(
      await screen.findByRole("alert", {
        name: "promptManagement.deleteSchemeFailed",
      }),
    ).toHaveAccessibleDescription("delete service offline");

    await user.click(screen.getByRole("combobox", { name: "promptManagement.selectScheme" }));
    await user.click(await screen.findByRole("option", { name: /Default Chat/ }));

    expect(
      screen.queryByRole("alert", {
        name: "promptManagement.deleteSchemeFailed",
      }),
    ).not.toBeInTheDocument();
  });

  it("shows a retryable scheme load failure without hiding existing schemes", async () => {
    const user = userEvent.setup();
    usePromptSchemesMock.mockReturnValue({
      schemes: mockSchemes,
      loading: false,
      error: "scheme store offline",
      refresh: mockRefresh,
    });

    await renderDialog({
      chatSchemeId: "scheme-1",
      onChatSchemeChange,
      characterId: "char-1",
    });

    const alert = screen.getByRole("alert", {
      name: "promptManagement.schemeLoadFailed",
    });
    expect(alert).toHaveAccessibleDescription("scheme store offline");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(screen.getByText("Default Chat")).toBeInTheDocument();

    const retryButton = within(alert).getByRole("button", {
      name: "promptManagement.retryLoad",
    });
    expect(retryButton).toHaveAttribute("title", "promptManagement.retryLoad");

    await user.click(retryButton);

    expect(mockRefresh).toHaveBeenCalledTimes(1);
  });

  it("shows a retryable template load failure when the selected template cannot load", async () => {
    const user = userEvent.setup();
    useTemplateMock.mockReturnValue({
      template: null,
      loading: false,
      error: "template service unavailable",
      refresh: refreshTemplateMock,
    });

    await renderDialog({
      chatSchemeId: "scheme-1",
      onChatSchemeChange,
      characterId: "char-1",
    });

    const alert = screen.getByRole("alert", {
      name: "promptManagement.templateLoadFailed",
    });
    expect(alert).toHaveAccessibleDescription("template service unavailable");
    expect(alert).toHaveAttribute("aria-live", "assertive");

    const retryButton = within(alert).getByRole("button", {
      name: "promptManagement.retryLoad",
    });
    expect(retryButton).toHaveAttribute("title", "promptManagement.retryLoad");

    await user.click(retryButton);

    expect(refreshTemplateMock).toHaveBeenCalledTimes(1);
  });

  it("shows a retryable bound-character load failure without replacing bindings with an empty success state", async () => {
    const user = userEvent.setup();
    fetchBoundCharactersMock
      .mockRejectedValueOnce(new Error("binding lookup offline"))
      .mockResolvedValueOnce([
        { id: "char-1", name: "Mina", avatar_url: null },
      ]);

    await renderDialog({
      chatSchemeId: "scheme-1",
      onChatSchemeChange,
      characterId: "char-1",
    });

    const alert = await screen.findByRole("alert", {
      name: "promptManagement.boundCharactersLoadFailed",
    });
    expect(alert).toHaveAccessibleDescription("binding lookup offline");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(screen.getByTestId("editor-header")).toHaveAttribute("data-bound-count", "0");

    const retryButton = within(alert).getByRole("button", {
      name: "promptManagement.retryLoad",
    });
    expect(retryButton).toHaveAttribute("title", "promptManagement.retryLoad");

    await user.click(retryButton);

    await waitFor(() => {
      expect(screen.getByTestId("editor-header")).toHaveAttribute("data-bound-count", "1");
    });
    expect(screen.getByText("Mina")).toBeInTheDocument();
  });

  it("names template update failures without refreshing stale data", async () => {
    const user = userEvent.setup();
    updateTemplateMock.mockRejectedValueOnce(new Error("template write offline"));

    await renderDialog({
      chatSchemeId: "scheme-1",
      onChatSchemeChange,
      characterId: "char-1",
    });

    await user.click(screen.getByRole("button", { name: "update-template" }));

    const alert = await screen.findByRole("alert", {
      name: "promptManagement.templateUpdateFailed",
    });
    expect(alert).toHaveAccessibleDescription("template write offline");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(updateTemplateMock).toHaveBeenCalledWith("tpl-1", { temperature: 0.4 });
    expect(refreshTemplateMock).not.toHaveBeenCalled();
  });

  it("hides top-level close affordances while template updates are pending", async () => {
    const user = userEvent.setup();
    const updateRequest = createDeferred<unknown>();
    updateTemplateMock.mockReturnValueOnce(updateRequest.promise);

    await renderDialog({
      chatSchemeId: "scheme-1",
      onChatSchemeChange,
      characterId: "char-1",
    });

    expect(screen.getByRole("button", { name: "common.close" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "update-template" }));

    await waitFor(() => {
      expect(updateTemplateMock).toHaveBeenCalledWith("tpl-1", { temperature: 0.4 });
    });
    expect(screen.queryByRole("button", { name: "common.close" })).not.toBeInTheDocument();

    await act(async () => {
      updateRequest.resolve(undefined);
      await updateRequest.promise;
    });

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "common.close" })).toBeInTheDocument();
    });
  });

  it("names duplicate template failures", async () => {
    const user = userEvent.setup();
    duplicateTemplateMock.mockRejectedValueOnce(new Error("duplicate quota reached"));

    await renderDialog({
      chatSchemeId: "scheme-1",
      onChatSchemeChange,
      characterId: "char-1",
    });

    await user.click(screen.getByRole("button", { name: "duplicate-template" }));

    const alert = await screen.findByRole("alert", {
      name: "promptManagement.duplicateTemplateFailed",
    });
    expect(alert).toHaveAccessibleDescription("duplicate quota reached");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(duplicateTemplateMock).toHaveBeenCalledWith("tpl-1");
  });

  it("marks duplicate template requests busy and blocks duplicate submissions", async () => {
    const user = userEvent.setup();
    const duplicateRequest = createDeferred<typeof mockTemplate>();
    duplicateTemplateMock.mockReturnValueOnce(duplicateRequest.promise);

    await renderDialog({
      chatSchemeId: "scheme-1",
      onChatSchemeChange,
      characterId: "char-1",
    });

    await user.click(screen.getByRole("button", { name: "duplicate-template" }));

    const busyDuplicateButton = await screen.findByRole("button", {
      name: "duplicating-template",
    });
    expect(busyDuplicateButton).toHaveAttribute("aria-busy", "true");
    expect(busyDuplicateButton).toBeDisabled();

    await user.click(busyDuplicateButton);
    expect(duplicateTemplateMock).toHaveBeenCalledTimes(1);

    await act(async () => {
      duplicateRequest.resolve({
        ...mockTemplate,
        id: "tpl-copy",
        name: "Default Template (副本)",
        is_default: false,
      });
      await duplicateRequest.promise;
    });

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "duplicate-template" })).not.toBeDisabled();
    });
    expect(createPromptSchemeMock).toHaveBeenCalledWith({
      name: "Default Template (副本)",
      scope: "chat",
      template_id: "tpl-copy",
      model_preset_id: null,
      temperature: 0.7,
      top_p: 1,
      max_tokens: 4096,
      reasoning_effort: null,
      enable_thinking: false,
    });
  });

  it("creates and selects a scheme for duplicated templates", async () => {
    const user = userEvent.setup();
    duplicateTemplateMock.mockResolvedValueOnce({
      ...mockTemplate,
      id: "tpl-copy",
      name: "Default Template (副本)",
      is_default: false,
      temperature: 0.8,
      top_p: 0.95,
      max_tokens: 2048,
      reasoning_effort: "medium",
      enable_thinking: true,
      blocks: [],
    });
    createPromptSchemeMock.mockResolvedValueOnce({
      ...mockSchemes[1],
      id: "scheme-copy",
      name: "Default Template (副本)",
      template_id: "tpl-copy",
      temperature: 0.8,
      top_p: 0.95,
      max_tokens: 2048,
      reasoning_effort: "medium",
      enable_thinking: true,
    });

    await renderDialog({
      chatSchemeId: "scheme-1",
      onChatSchemeChange,
      characterId: "char-1",
    });

    await user.click(screen.getByRole("button", { name: "duplicate-template" }));

    await waitFor(() => {
      expect(createPromptSchemeMock).toHaveBeenCalledWith({
        name: "Default Template (副本)",
        scope: "chat",
        template_id: "tpl-copy",
        model_preset_id: null,
        temperature: 0.8,
        top_p: 0.95,
        max_tokens: 2048,
        reasoning_effort: "medium",
        enable_thinking: true,
      });
    });
    await waitFor(() => {
      expect(mockRefresh).toHaveBeenCalledTimes(1);
    });
    expect(onChatSchemeChange).toHaveBeenCalledWith("scheme-copy");
  });

  it("keeps the create dialog open and shows concrete create failures", async () => {
    const user = userEvent.setup();
    const createRequest = createDeferred<unknown>();
    createTemplateMock.mockReturnValueOnce(createRequest.promise);

    await renderDialog({
      chatSchemeId: "scheme-1",
      onChatSchemeChange,
      characterId: "char-1",
    });

    await user.click(screen.getByRole("button", { name: "promptManagement.createScheme" }));
    await user.type(
      screen.getByRole("textbox", { name: "character.schemeName" }),
      "Focused Chat",
    );
    await user.click(screen.getByRole("button", { name: "character.createScheme" }));

    const creatingButton = await screen.findByRole("button", {
      name: "promptManagement.creatingScheme",
    });
    expect(creatingButton).toHaveAttribute("aria-busy", "true");
    expect(creatingButton).toHaveAttribute("title", "promptManagement.creatingScheme");
    expect(screen.getByRole("textbox", { name: "character.schemeName" })).toBeDisabled();

    createRequest.reject(new Error("template service offline"));

    await waitFor(() => {
      expect(
        screen.getByRole("alert", { name: "promptManagement.createSchemeFailed" }),
      ).toHaveAccessibleDescription("template service offline");
    });
    expect(
      screen.getByRole("alert", { name: "promptManagement.createSchemeFailed" }),
    ).toHaveAttribute("aria-live", "assertive");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(createPromptSchemeMock).not.toHaveBeenCalled();
  });

  it("hides top-level close affordances while template duplication is pending", async () => {
    const user = userEvent.setup();
    const duplicateRequest = createDeferred<typeof mockTemplate>();
    duplicateTemplateMock.mockReturnValueOnce(duplicateRequest.promise);

    await renderDialog({
      chatSchemeId: "scheme-1",
      onChatSchemeChange,
      characterId: "char-1",
    });

    await user.click(screen.getByRole("button", { name: "duplicate-template" }));

    expect(await screen.findByRole("button", { name: "duplicating-template" }))
      .toHaveAttribute("aria-busy", "true");
    expect(screen.queryByRole("button", { name: "common.close" })).not.toBeInTheDocument();

    await act(async () => {
      duplicateRequest.reject(new Error("duplicate quota reached"));
      await expect(duplicateRequest.promise).rejects.toThrow("duplicate quota reached");
    });
    expect(
      await screen.findByRole("alert", {
        name: "promptManagement.duplicateTemplateFailed",
      }),
    ).toHaveAccessibleDescription("duplicate quota reached");
  });

  it("offers cancel before submit and locks pending scheme creation", async () => {
    const user = userEvent.setup();
    const createTemplateRequest = createDeferred<{ id: string }>();
    const createSchemeRequest = createDeferred<{ id: string }>();
    createTemplateMock.mockReturnValueOnce(createTemplateRequest.promise);
    createPromptSchemeMock.mockReturnValueOnce(createSchemeRequest.promise);

    await renderDialog({
      chatSchemeId: "scheme-1",
      onChatSchemeChange,
      characterId: "char-1",
    });

    await user.click(screen.getByRole("button", { name: "promptManagement.createScheme" }));
    let createDialog = screen.getByRole("dialog", { name: "character.schemeCreateTitle" });
    await user.click(within(createDialog).getByRole("button", { name: "common.cancel" }));
    expect(screen.queryByRole("dialog", { name: "character.schemeCreateTitle" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "promptManagement.createScheme" }));
    createDialog = screen.getByRole("dialog", { name: "character.schemeCreateTitle" });
    await user.type(
      within(createDialog).getByRole("textbox", { name: "character.schemeName" }),
      "Focused Chat",
    );
    await user.click(within(createDialog).getByRole("button", { name: "character.createScheme" }));

    const creatingButton = await within(createDialog).findByRole("button", {
      name: "promptManagement.creatingScheme",
    });
    expect(creatingButton).toHaveAttribute("aria-busy", "true");
    expect(within(createDialog).getByRole("button", { name: "common.cancel" })).toBeDisabled();
    expect(within(createDialog).queryByRole("button", { name: "common.close" })).not.toBeInTheDocument();

    await user.keyboard("{Escape}");
    expect(screen.getByRole("dialog", { name: "character.schemeCreateTitle" })).toBeInTheDocument();

    await act(async () => {
      createTemplateRequest.resolve({ id: "tpl-created" });
      await createTemplateRequest.promise;
    });
    await waitFor(() => {
      expect(createPromptSchemeMock).toHaveBeenCalledWith({
        name: "Focused Chat",
        scope: "chat",
        template_id: "tpl-created",
      });
    });
    await act(async () => {
      createSchemeRequest.resolve({ id: "scheme-created" });
      await createSchemeRequest.promise;
    });
    await waitFor(() => {
      expect(mockRefresh).toHaveBeenCalledTimes(1);
      expect(onChatSchemeChange).toHaveBeenCalledWith("scheme-created");
      expect(screen.queryByRole("dialog", { name: "character.schemeCreateTitle" })).not.toBeInTheDocument();
    });
  });

  it("clears scheme creation drafts when the dialog closes before submit", async () => {
    const user = userEvent.setup();

    await renderDialog({
      chatSchemeId: "scheme-1",
      onChatSchemeChange,
      characterId: "char-1",
    });

    await user.click(screen.getByRole("button", { name: "promptManagement.createScheme" }));
    let createDialog = screen.getByRole("dialog", { name: "character.schemeCreateTitle" });
    await user.type(
      within(createDialog).getByRole("textbox", { name: "character.schemeName" }),
      "Draft Chat",
    );
    await user.click(within(createDialog).getByRole("button", { name: "common.close" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: "character.schemeCreateTitle" })).not.toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: "promptManagement.createScheme" }));
    createDialog = screen.getByRole("dialog", { name: "character.schemeCreateTitle" });

    expect(within(createDialog).getByRole("textbox", { name: "character.schemeName" })).toHaveValue("");
    expect(createTemplateMock).not.toHaveBeenCalled();
    expect(createPromptSchemeMock).not.toHaveBeenCalled();
    expect(mockRefresh).not.toHaveBeenCalled();
    expect(onChatSchemeChange).not.toHaveBeenCalled();
  });

  it("keeps scheme creation pending after Escape and shows concrete failures", async () => {
    const user = userEvent.setup();
    const createRequest = createDeferred<{ id: string }>();
    createTemplateMock.mockReturnValueOnce(createRequest.promise);

    await renderDialog({
      chatSchemeId: "scheme-1",
      onChatSchemeChange,
      characterId: "char-1",
    });

    await user.click(screen.getByRole("button", { name: "promptManagement.createScheme" }));
    const createDialog = screen.getByRole("dialog", { name: "character.schemeCreateTitle" });
    await user.type(
      within(createDialog).getByRole("textbox", { name: "character.schemeName" }),
      "Retry Chat",
    );
    await user.click(within(createDialog).getByRole("button", { name: "character.createScheme" }));

    expect(
      await within(createDialog).findByRole("button", { name: "promptManagement.creatingScheme" }),
    ).toHaveAttribute("aria-busy", "true");

    await user.keyboard("{Escape}");
    expect(screen.getByRole("dialog", { name: "character.schemeCreateTitle" })).toBeInTheDocument();

    await act(async () => {
      createRequest.reject(new Error("template service offline"));
      await expect(createRequest.promise).rejects.toThrow("template service offline");
    });

    const alert = await within(createDialog).findByRole("alert", {
      name: "promptManagement.createSchemeFailed",
    });
    expect(alert).toHaveAccessibleDescription("template service offline");
    expect(within(createDialog).getByRole("textbox", { name: "character.schemeName" })).toBeEnabled();
    expect(within(createDialog).getByRole("button", { name: "character.createScheme" })).toBeEnabled();
    expect(createTemplateMock).toHaveBeenCalledWith({
      name: "Retry Chat",
      scope: "chat",
    });
    expect(createPromptSchemeMock).not.toHaveBeenCalled();
  });
});
