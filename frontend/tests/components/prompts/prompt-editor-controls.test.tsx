import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { EditorHeader } from "@/components/prompts/editor-header";
import { InlineBlockCard } from "@/components/prompts/inline-block-card";
import type { PromptBlock, TemplateWithBlocks } from "@/hooks/use-prompts";

vi.mock("next-intl", () => ({
  useTranslations: () => {
    const t = (key: string, values?: Record<string, unknown>) => {
      if (
        typeof values?.name === "string" &&
        typeof values?.count === "number" &&
        typeof values?.names === "string"
      ) {
        return `${key}:${values.name}:${values.count}:${values.names}`;
      }
      if (typeof values?.name === "string") {
        return `${key}:${values.name}`;
      }
      if (typeof values?.title === "string") {
        return `${key}:${values.title}`;
      }
      return key;
    };
    t.rich = (key: string) => key;
    t.raw = () => ({ chat: "Chat", diary: "Diary", moment: "Moment" });
    return t;
  },
  useLocale: () => "zh-CN",
}));

vi.mock("@/hooks/use-model-presets", () => ({
  filterPresetsByType: (presets: Array<Record<string, unknown>>) => presets,
  useModelPresets: () => ({
    presets: [
      {
        id: "preset-1",
        name: "Warm Model",
        model_name: "gpt-test",
        preset_type: "text",
      },
    ],
  }),
}));

vi.mock("@dnd-kit/sortable", () => ({
  useSortable: () => ({
    attributes: {},
    listeners: {},
    setNodeRef: vi.fn(),
    transform: null,
    transition: undefined,
    isDragging: false,
  }),
}));

vi.mock("@dnd-kit/utilities", () => ({
  CSS: {
    Transform: {
      toString: () => undefined,
    },
  },
}));

const template: TemplateWithBlocks = {
  id: "template-1",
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
  blocks: [],
};

const block: PromptBlock = {
  id: "block-1",
  template_id: "template-1",
  role: "system",
  title: "Opening",
  content: "Set a warm tone.",
  enabled: true,
  order_no: 0,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

describe("prompt editor controls", () => {
  it("names editor header select controls", () => {
    render(
      <EditorHeader
        template={template}
        boundCharacters={[]}
        onNameChange={vi.fn()}
        onScopeChange={vi.fn()}
        onDuplicate={vi.fn()}
        onTemplateUpdate={vi.fn()}
      />,
    );

    expect(screen.getByRole("combobox", { name: "scopeFor:Warm Chat" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "scopeFor:Warm Chat" })).toHaveAttribute(
      "title",
      "scopeFor:Warm Chat",
    );
    expect(screen.getByRole("combobox", { name: "editor.modelPresetFor:Warm Chat" }))
      .toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "editor.modelPresetFor:Warm Chat" }))
      .toHaveAttribute(
        "title",
        "editor.modelPresetFor:Warm Chat",
      );
    expect(screen.getByRole("combobox", { name: "editor.reasoningEffortFor:Warm Chat" }))
      .toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "editor.reasoningEffortFor:Warm Chat" }))
      .toHaveAttribute(
        "title",
        "editor.reasoningEffortFor:Warm Chat",
      );
    expect(screen.getByRole("slider", { name: "editor.temperatureFor:Warm Chat" }))
      .toBeInTheDocument();
    expect(screen.getByRole("slider", { name: "editor.temperatureFor:Warm Chat" }))
      .toHaveAttribute(
        "title",
        "editor.temperatureFor:Warm Chat",
      );
    expect(screen.getByRole("slider", { name: "editor.topPFor:Warm Chat" })).toBeInTheDocument();
    expect(screen.getByRole("slider", { name: "editor.topPFor:Warm Chat" })).toHaveAttribute(
      "title",
      "editor.topPFor:Warm Chat",
    );
    expect(screen.getByRole("spinbutton", { name: "editor.maxTokensFor:Warm Chat" }))
      .toBeInTheDocument();
    expect(screen.getByRole("spinbutton", { name: "editor.maxTokensFor:Warm Chat" }))
      .toHaveAttribute(
        "title",
        "editor.maxTokensFor:Warm Chat",
      );
    expect(screen.getByRole("switch", { name: "editor.enableThinkingFor:Warm Chat" }))
      .toHaveAttribute(
      "title",
      "editor.enableThinkingFor:Warm Chat",
    );
  });

  it("disables template settings controls when the template is read only", () => {
    render(
      <EditorHeader
        template={{ ...template, is_default: true }}
        boundCharacters={[]}
        readOnly
        onNameChange={vi.fn()}
        onScopeChange={vi.fn()}
        onDuplicate={vi.fn()}
        onTemplateUpdate={vi.fn()}
      />,
    );

    expect(screen.getByRole("combobox", { name: "scopeFor:Warm Chat" })).toBeDisabled();
    expect(screen.getByRole("combobox", { name: "editor.modelPresetFor:Warm Chat" }))
      .toBeDisabled();
    expect(screen.getByRole("combobox", { name: "editor.reasoningEffortFor:Warm Chat" }))
      .toBeDisabled();
    expect(screen.getByRole("slider", { name: "editor.temperatureFor:Warm Chat" }))
      .toBeDisabled();
    expect(screen.getByRole("slider", { name: "editor.topPFor:Warm Chat" })).toBeDisabled();
    expect(screen.getByRole("spinbutton", { name: "editor.maxTokensFor:Warm Chat" }))
      .toBeDisabled();
    expect(screen.getByRole("switch", { name: "editor.enableThinkingFor:Warm Chat" }))
      .toBeDisabled();
  });

  it("names the inline template title editor and opens it from the keyboard", async () => {
    const user = userEvent.setup();

    render(
      <EditorHeader
        template={template}
        boundCharacters={[]}
        onNameChange={vi.fn()}
        onScopeChange={vi.fn()}
        onDuplicate={vi.fn()}
        onTemplateUpdate={vi.fn()}
      />,
    );

    const editNameButton = screen.getByRole("button", {
      name: "editTemplateNameFor:Warm Chat",
    });
    expect(editNameButton).toHaveAttribute("title", "editTemplateNameFor:Warm Chat");
    expect(editNameButton).toHaveAttribute("type", "button");

    editNameButton.focus();
    await user.keyboard("{Enter}");

    expect(screen.getByRole("textbox", { name: "templateNameFor:Warm Chat" })).toHaveAttribute(
      "title",
      "templateNameFor:Warm Chat",
    );
  });

  it("names collapsed bound character avatars", () => {
    render(
      <EditorHeader
        template={template}
        boundCharacters={[
          { id: "char-1", name: "Mei", avatar_url: null },
          { id: "char-2", name: "Noa", avatar_url: null },
          { id: "char-3", name: "Sol", avatar_url: null },
          { id: "char-4", name: "Yu", avatar_url: null },
          { id: "char-5", name: "Rin", avatar_url: null },
        ]}
        onNameChange={vi.fn()}
        onScopeChange={vi.fn()}
        onDuplicate={vi.fn()}
        onTemplateUpdate={vi.fn()}
      />,
    );

    const moreCharacters = screen.getByRole("img", {
      name: "moreBoundCharactersFor:Warm Chat:2:Yu, Rin",
    });
    expect(moreCharacters).toHaveTextContent("+2");
    expect(moreCharacters).toHaveAttribute(
      "title",
      "moreBoundCharactersFor:Warm Chat:2:Yu, Rin",
    );
  });

  it("names duplicate template action and exposes the duplicate busy state", async () => {
    const user = userEvent.setup();
    const onDuplicate = vi.fn();

    const { rerender } = render(
      <EditorHeader
        template={template}
        boundCharacters={[]}
        onNameChange={vi.fn()}
        onScopeChange={vi.fn()}
        onDuplicate={onDuplicate}
        onTemplateUpdate={vi.fn()}
      />,
    );

    const duplicateButton = screen.getByRole("button", {
      name: "duplicateTemplateFor:Warm Chat",
    });
    expect(duplicateButton).toHaveAttribute("title", "duplicateTemplateFor:Warm Chat");

    await user.click(duplicateButton);
    expect(onDuplicate).toHaveBeenCalledTimes(1);

    rerender(
      <EditorHeader
        template={template}
        boundCharacters={[]}
        onNameChange={vi.fn()}
        onScopeChange={vi.fn()}
        onDuplicate={onDuplicate}
        duplicateBusy
        onTemplateUpdate={vi.fn()}
      />,
    );

    const busyDuplicateButton = screen.getByRole("button", {
      name: "duplicatingTemplate",
    });
    expect(busyDuplicateButton).toBeDisabled();
    expect(busyDuplicateButton).toHaveAttribute("aria-busy", "true");
    expect(busyDuplicateButton).toHaveAttribute("title", "duplicatingTemplate");
  });

  it("shows local template setting drafts before debounced save completes", () => {
    vi.useFakeTimers();
    const onTemplateUpdate = vi.fn();

    try {
      render(
        <EditorHeader
          template={template}
          boundCharacters={[]}
          onNameChange={vi.fn()}
          onScopeChange={vi.fn()}
          onDuplicate={vi.fn()}
          onTemplateUpdate={onTemplateUpdate}
        />,
      );

      const temperature = screen.getByRole("slider", {
        name: "editor.temperatureFor:Warm Chat",
      });
      fireEvent.change(temperature, { target: { value: "1.2" } });

      expect(temperature).toHaveValue("1.2");
      expect(screen.getByText("1.2")).toBeInTheDocument();
      expect(onTemplateUpdate).not.toHaveBeenCalled();

      act(() => {
        vi.advanceTimersByTime(300);
      });

      expect(onTemplateUpdate).toHaveBeenCalledWith({ temperature: 1.2 });

      const maxTokens = screen.getByRole("spinbutton", {
        name: "editor.maxTokensFor:Warm Chat",
      });
      fireEvent.change(maxTokens, { target: { value: "" } });

      expect(maxTokens).toHaveValue(null);

      act(() => {
        vi.advanceTimersByTime(300);
      });

      expect(onTemplateUpdate).toHaveBeenCalledTimes(1);

      fireEvent.change(maxTokens, { target: { value: "2048" } });
      expect(maxTokens).toHaveValue(2048);

      act(() => {
        vi.advanceTimersByTime(300);
      });

      expect(onTemplateUpdate).toHaveBeenLastCalledWith({ max_tokens: 2048 });
    } finally {
      vi.useRealTimers();
    }
  });

  it("drops pending setting drafts after the template source changes", () => {
    vi.useFakeTimers();
    const onTemplateUpdate = vi.fn();

    try {
      const { rerender } = render(
        <EditorHeader
          template={template}
          boundCharacters={[]}
          onNameChange={vi.fn()}
          onScopeChange={vi.fn()}
          onDuplicate={vi.fn()}
          onTemplateUpdate={onTemplateUpdate}
        />,
      );

      fireEvent.change(
        screen.getByRole("slider", {
          name: "editor.temperatureFor:Warm Chat",
        }),
        { target: { value: "1.2" } },
      );

      rerender(
        <EditorHeader
          template={{
            ...template,
            id: "template-2",
            name: "Cool Chat",
            temperature: 0.4,
          }}
          boundCharacters={[]}
          onNameChange={vi.fn()}
          onScopeChange={vi.fn()}
          onDuplicate={vi.fn()}
          onTemplateUpdate={onTemplateUpdate}
        />,
      );

      expect(
        screen.getByRole("slider", {
          name: "editor.temperatureFor:Cool Chat",
        }),
      ).toHaveValue("0.4");

      act(() => {
        vi.advanceTimersByTime(300);
      });

      expect(onTemplateUpdate).not.toHaveBeenCalled();
    } finally {
      vi.useRealTimers();
    }
  });

  it("batches multiple setting drafts into one debounced save", () => {
    vi.useFakeTimers();
    const onTemplateUpdate = vi.fn();

    try {
      render(
        <EditorHeader
          template={template}
          boundCharacters={[]}
          onNameChange={vi.fn()}
          onScopeChange={vi.fn()}
          onDuplicate={vi.fn()}
          onTemplateUpdate={onTemplateUpdate}
        />,
      );

      fireEvent.change(
        screen.getByRole("slider", {
          name: "editor.temperatureFor:Warm Chat",
        }),
        { target: { value: "1.2" } },
      );
      fireEvent.change(
        screen.getByRole("spinbutton", {
          name: "editor.maxTokensFor:Warm Chat",
        }),
        { target: { value: "2048" } },
      );

      act(() => {
        vi.advanceTimersByTime(300);
      });

      expect(onTemplateUpdate).toHaveBeenCalledTimes(1);
      expect(onTemplateUpdate).toHaveBeenCalledWith({
        temperature: 1.2,
        max_tokens: 2048,
      });
    } finally {
      vi.useRealTimers();
    }
  });

  it("keeps other pending setting drafts when max tokens becomes invalid", () => {
    vi.useFakeTimers();
    const onTemplateUpdate = vi.fn();

    try {
      render(
        <EditorHeader
          template={template}
          boundCharacters={[]}
          onNameChange={vi.fn()}
          onScopeChange={vi.fn()}
          onDuplicate={vi.fn()}
          onTemplateUpdate={onTemplateUpdate}
        />,
      );

      fireEvent.change(
        screen.getByRole("slider", {
          name: "editor.temperatureFor:Warm Chat",
        }),
        { target: { value: "1.2" } },
      );
      fireEvent.change(
        screen.getByRole("spinbutton", {
          name: "editor.maxTokensFor:Warm Chat",
        }),
        { target: { value: "" } },
      );

      act(() => {
        vi.advanceTimersByTime(300);
      });

      expect(onTemplateUpdate).toHaveBeenCalledTimes(1);
      expect(onTemplateUpdate).toHaveBeenCalledWith({ temperature: 1.2 });
    } finally {
      vi.useRealTimers();
    }
  });

  it("shows an accessible max token validation message while the draft is invalid", () => {
    vi.useFakeTimers();
    const onTemplateUpdate = vi.fn();

    try {
      render(
        <EditorHeader
          template={template}
          boundCharacters={[]}
          onNameChange={vi.fn()}
          onScopeChange={vi.fn()}
          onDuplicate={vi.fn()}
          onTemplateUpdate={onTemplateUpdate}
        />,
      );

      const maxTokens = screen.getByRole("spinbutton", {
        name: "editor.maxTokensFor:Warm Chat",
      });

      fireEvent.change(maxTokens, { target: { value: "" } });

      const validationMessage = screen.getByText("editor.maxTokensInvalid");
      expect(maxTokens).toHaveAttribute("aria-invalid", "true");
      expect(validationMessage).toHaveAttribute("id");
      expect(maxTokens).toHaveAttribute(
        "aria-describedby",
        validationMessage.getAttribute("id"),
      );

      act(() => {
        vi.advanceTimersByTime(300);
      });

      expect(onTemplateUpdate).not.toHaveBeenCalled();

      fireEvent.change(maxTokens, { target: { value: "2048" } });

      expect(maxTokens).not.toHaveAttribute("aria-invalid");
      expect(maxTokens).not.toHaveAttribute("aria-describedby");
      expect(screen.queryByText("editor.maxTokensInvalid")).not.toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });

  it("names inline block card controls", async () => {
    const user = userEvent.setup();
    const onDelete = vi.fn();
    const { rerender } = render(
      <InlineBlockCard
        block={block}
        expanded
        onToggleExpand={vi.fn()}
        onUpdate={vi.fn()}
        onDelete={onDelete}
        saveStatus="idle"
      />,
    );

    expect(screen.getByRole("combobox", { name: "fields.roleFor:Opening" }))
      .toHaveAttribute("title", "fields.roleFor:Opening");
    expect(screen.getByRole("textbox", { name: "fields.titleFor:Opening" }))
      .toHaveAttribute("title", "fields.titleFor:Opening");
    expect(screen.getByRole("textbox", { name: "fields.contentFor:Opening" }))
      .toHaveAttribute("title", "fields.contentFor:Opening");
    expect(screen.getByRole("button", { name: "variables.insertForBlock:Opening" }))
      .toHaveAttribute("title", "variables.insertForBlock:Opening");
    expect(screen.getByRole("button", { name: "variables.insertForBlock:Opening" }))
      .toHaveTextContent("variables.insertIntoBlockShort:Opening");
    const collapseButton = screen.getByRole("button", { name: "collapseBlock:Opening" });
    expect(collapseButton).toHaveAttribute("title", "collapseBlock:Opening");
    expect(collapseButton).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: "dragBlockFor:Opening" })).toHaveAttribute(
      "title",
      "dragBlockFor:Opening",
    );
    expect(screen.getByRole("button", { name: "dragBlockFor:Opening" })).toHaveAttribute(
      "type",
      "button",
    );
    expect(screen.getByRole("switch", { name: "blockInclusion:Opening" })).toHaveAttribute(
      "title",
      "blockIncludedFor:Opening",
    );
    const blockActionsButton = screen.getByRole("button", {
      name: "blockActionsFor:Opening",
    });
    expect(blockActionsButton).toHaveAttribute(
      "title",
      "blockActionsFor:Opening",
    );
    expect(blockActionsButton).toHaveAttribute(
      "type",
      "button",
    );
    await user.click(blockActionsButton);
    const deleteItem = await screen.findByRole("menuitem", {
      name: "deleteBlockFor:Opening",
    });
    expect(deleteItem).toHaveAttribute("title", "deleteBlockFor:Opening");
    await user.click(deleteItem);
    expect(onDelete).toHaveBeenCalledWith("block-1", "Opening");

    rerender(
      <InlineBlockCard
        block={block}
        expanded={false}
        onToggleExpand={vi.fn()}
        onUpdate={vi.fn()}
        onDelete={onDelete}
        saveStatus="idle"
      />,
    );

    const expandButton = screen.getByRole("button", { name: "expandBlock:Opening" });
    expect(expandButton).toHaveAttribute("title", "expandBlock:Opening");
    expect(expandButton).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByText("roleOptions.system")).toBeInTheDocument();
  });

  it("keeps inline block inclusion switch labels stable while exposing state", () => {
    const { rerender } = render(
      <InlineBlockCard
        block={block}
        expanded={false}
        onToggleExpand={vi.fn()}
        onUpdate={vi.fn()}
        onDelete={vi.fn()}
        saveStatus="idle"
      />,
    );

    const includedSwitch = screen.getByRole("switch", { name: "blockInclusion:Opening" });
    expect(includedSwitch).toHaveAttribute("title", "blockIncludedFor:Opening");
    expect(includedSwitch).toBeChecked();

    rerender(
      <InlineBlockCard
        block={{ ...block, enabled: false }}
        expanded={false}
        onToggleExpand={vi.fn()}
        onUpdate={vi.fn()}
        onDelete={vi.fn()}
        saveStatus="idle"
      />,
    );

    const excludedSwitch = screen.getByRole("switch", { name: "blockInclusion:Opening" });
    expect(excludedSwitch).toHaveAttribute("title", "blockExcludedFor:Opening");
    expect(excludedSwitch).not.toBeChecked();
  });

  it("keeps long inline block titles inspectable when collapsed", () => {
    const longTitle = "A very long inline prompt block title for inspecting row identity";

    render(
      <InlineBlockCard
        block={{ ...block, title: longTitle }}
        expanded={false}
        onToggleExpand={vi.fn()}
        onUpdate={vi.fn()}
        onDelete={vi.fn()}
        saveStatus="idle"
      />,
    );

    const title = screen.getByText(longTitle);
    expect(title).toHaveAttribute("title", longTitle);
    expect(title.className).toContain("truncate");
    expect(screen.getByRole("button", { name: `expandBlock:${longTitle}` }))
      .toHaveAttribute("title", `expandBlock:${longTitle}`);
  });

  it("previews the first non-empty block content line when collapsed", () => {
    const previewLine =
      "This preview starts after blank lines and keeps enough context for the collapsed block row.";

    render(
      <InlineBlockCard
        block={{
          ...block,
          content: `\n   \n  ${previewLine}\nSecond line stays out of the collapsed preview.`,
        }}
        expanded={false}
        onToggleExpand={vi.fn()}
        onUpdate={vi.fn()}
        onDelete={vi.fn()}
        saveStatus="idle"
      />,
    );

    const previewText = screen.getByText(`${previewLine.slice(0, 60)}...`);
    expect(previewText).toHaveAttribute("title", previewLine);
  });

  it("names inline block save status indicators", () => {
    const { rerender } = render(
      <InlineBlockCard
        block={block}
        expanded={false}
        onToggleExpand={vi.fn()}
        onUpdate={vi.fn()}
        onDelete={vi.fn()}
        saveStatus="saving"
      />,
    );

    expect(screen.getByRole("status", { name: "savingBlockFor:Opening" })).toHaveAttribute(
      "title",
      "savingBlockFor:Opening",
    );

    rerender(
      <InlineBlockCard
        block={block}
        expanded={false}
        onToggleExpand={vi.fn()}
        onUpdate={vi.fn()}
        onDelete={vi.fn()}
        saveStatus="saved"
      />,
    );

    expect(screen.getByRole("status", { name: "savedBlockFor:Opening" })).toHaveAttribute(
      "title",
      "savedBlockFor:Opening",
    );

    rerender(
      <InlineBlockCard
        block={block}
        expanded={false}
        onToggleExpand={vi.fn()}
        onUpdate={vi.fn()}
        onDelete={vi.fn()}
        saveStatus="error"
      />,
    );

    expect(screen.getByRole("alert", { name: "saveBlockFailedFor:Opening" })).toHaveAttribute(
      "title",
      "saveBlockFailedFor:Opening",
    );
  });
});
