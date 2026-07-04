import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PromptSidebar } from "@/components/prompts/prompt-sidebar";
import type { PromptTemplate } from "@/hooks/use-prompts";

vi.mock("next-intl", () => ({
  useTranslations: (namespace: string) => {
    const t = (key: string, values?: Record<string, unknown>) => {
      if (typeof values?.name === "string") {
        return `${namespace}.${key}:${values.name}`;
      }
      return `${namespace}.${key}`;
    };
    t.raw = () => ({ chat: "Chat", diary: "Diary", moment: "Moment" });
    return t;
  },
}));

function buildTemplate(overrides: Partial<PromptTemplate>): PromptTemplate {
  return {
    id: "template-1",
    user_id: "user-1",
    character_id: null,
    name: "Default Chat",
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
    ...overrides,
  };
}

describe("PromptSidebar", () => {
  it("names template selection and action controls", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    const onDuplicate = vi.fn();
    const onDelete = vi.fn();

    render(
      <PromptSidebar
        templates={[
          buildTemplate({ id: "default-template", name: "Default Chat" }),
          buildTemplate({
            id: "custom-template",
            name: "Custom Chat",
            is_default: false,
          }),
        ]}
        selectedId="default-template"
        onSelect={onSelect}
        onCreate={vi.fn()}
        onDelete={onDelete}
        onDuplicate={onDuplicate}
        loading={false}
      />
    );

    const customSelect = screen.getByRole("button", {
      name: "prompts.sidebar.selectTemplateFor:Custom Chat",
    });
    expect(customSelect).toHaveAttribute(
      "title",
      "prompts.sidebar.selectTemplateFor:Custom Chat",
    );

    await user.click(customSelect);

    expect(onSelect).toHaveBeenCalledWith("custom-template");

    const actionsButton = screen.getByRole("button", {
      name: "prompts.sidebar.templateActionsFor:Custom Chat",
    });
    expect(actionsButton).toHaveAttribute(
      "title",
      "prompts.sidebar.templateActionsFor:Custom Chat",
    );

    await user.click(actionsButton);
    await user.click(screen.getByRole("menuitem", { name: "prompts.duplicate" }));

    expect(onDuplicate).toHaveBeenCalledWith("custom-template");

    await user.click(actionsButton);
    await user.click(screen.getByRole("menuitem", { name: "common.delete" }));

    expect(onDelete).toHaveBeenCalledWith("custom-template");
  });
});
