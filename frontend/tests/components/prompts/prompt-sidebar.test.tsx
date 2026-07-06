import { describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PromptSidebar } from "@/components/prompts/prompt-sidebar";
import type { PromptTemplate } from "@/hooks/use-prompts";

vi.mock("next-intl", () => ({
  useTranslations: (namespace: string) => {
    const t = (key: string, values?: Record<string, unknown>) => {
      if (typeof values?.name === "string" && typeof values?.scope === "string") {
        return `${namespace}.${key}:${values.name}:${values.scope}`;
      }
      if (typeof values?.name === "string" && typeof values?.count === "number") {
        return `${namespace}.${key}:${values.name}:${values.count}`;
      }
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
  it("names loading and empty states with a direct create action", async () => {
    const user = userEvent.setup();
    const onCreate = vi.fn();
    const { rerender } = render(
      <PromptSidebar
        templates={[]}
        selectedId={null}
        onSelect={vi.fn()}
        onCreate={onCreate}
        onDelete={vi.fn()}
        onDuplicate={vi.fn()}
        loading
      />
    );

    const loadingStatus = screen.getByRole("status", {
      name: "prompts.sidebar.loading",
    });
    expect(loadingStatus).toHaveAttribute("aria-busy", "true");
    expect(loadingStatus).toHaveAccessibleDescription(
      "prompts.sidebar.loadingDescription",
    );
    expect(loadingStatus).toHaveTextContent("prompts.sidebar.loading");
    expect(loadingStatus).toHaveTextContent("prompts.sidebar.loadingDescription");

    rerender(
      <PromptSidebar
        templates={[]}
        selectedId={null}
        onSelect={vi.fn()}
        onCreate={onCreate}
        onDelete={vi.fn()}
        onDuplicate={vi.fn()}
        loading={false}
      />
    );

    const emptyStatus = screen.getByRole("status", { name: "prompts.sidebar.empty" });
    expect(emptyStatus).toHaveAccessibleDescription(
      "prompts.sidebar.emptyDescription",
    );
    expect(emptyStatus).toHaveTextContent("prompts.sidebar.empty");
    expect(emptyStatus).toHaveTextContent("prompts.sidebar.emptyDescription");
    expect(
      screen.getByRole("button", { name: "prompts.sidebar.openSidebar" }),
    ).toHaveAttribute("title", "prompts.sidebar.openSidebar");

    const emptyCreateButton = within(emptyStatus).getByRole("button", {
      name: "prompts.sidebar.createTemplate",
    });
    expect(emptyCreateButton).toHaveAttribute(
      "title",
      "prompts.sidebar.createTemplate",
    );
    await user.click(emptyCreateButton);
    expect(onCreate).toHaveBeenCalledTimes(1);

    await user.click(
      screen.getByRole("button", { name: "prompts.sidebar.openSidebar" }),
    );
    const mobileDialog = await screen.findByRole("dialog", {
      name: "prompts.sidebar.title",
    });
    expect(mobileDialog).toHaveAccessibleDescription(
      "prompts.sidebar.sheetDescription",
    );
    expect(
      within(mobileDialog).getByRole("heading", {
        name: "prompts.sidebar.title",
      }),
    ).toBeInTheDocument();
    expect(
      within(mobileDialog).getByRole("status", {
        name: "prompts.sidebar.empty",
      }),
    ).toHaveAccessibleDescription("prompts.sidebar.emptyDescription");
  });

  it("names template selection and action controls", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    const onDuplicate = vi.fn();
    const onDelete = vi.fn();
    const onCreate = vi.fn();

    render(
      <PromptSidebar
        templates={[
          buildTemplate({ id: "default-template", name: "Default Chat" }),
          buildTemplate({
            id: "custom-template",
            name: "Custom Chat",
            is_default: false,
            bound_character_count: 2,
          }),
        ]}
        selectedId="default-template"
        onSelect={onSelect}
        onCreate={onCreate}
        onDelete={onDelete}
        onDuplicate={onDuplicate}
        loading={false}
      />
    );

    const createButton = screen.getByRole("button", {
      name: "prompts.sidebar.createTemplate",
    });
    expect(createButton).toHaveAttribute("title", "prompts.sidebar.createTemplate");
    await user.click(createButton);
    expect(onCreate).toHaveBeenCalledTimes(1);

    const defaultActionsButton = screen.getByRole("button", {
      name: "prompts.sidebar.templateActionsFor:Default Chat",
    });
    await user.click(defaultActionsButton);
    const defaultReadonlyItem = screen.getByRole("menuitem", {
      name: "prompts.sidebar.defaultTemplateReadonlyFor:Default Chat",
    });
    expect(defaultReadonlyItem).toHaveAttribute(
      "title",
      "prompts.sidebar.defaultTemplateReadonlyFor:Default Chat",
    );
    expect(defaultReadonlyItem).toHaveAttribute("aria-disabled", "true");
    expect(
      screen.queryByRole("menuitem", {
        name: "prompts.sidebar.deleteTemplateFor:Default Chat",
      }),
    ).not.toBeInTheDocument();
    await user.click(defaultReadonlyItem);
    expect(onDelete).not.toHaveBeenCalled();

    await user.keyboard("{Escape}");

    const selectedDefault = screen.getByRole("button", {
      name: "prompts.sidebar.selectTemplateFor:Default Chat",
    });
    expect(selectedDefault).toHaveAttribute("aria-current", "true");
    expect(selectedDefault).toHaveAttribute(
      "title",
      "prompts.sidebar.selectedTemplateFor:Default Chat",
    );

    const customSelect = screen.getByRole("button", {
      name: "prompts.sidebar.selectTemplateFor:Custom Chat",
    });
    expect(customSelect).toHaveAttribute(
      "title",
      "prompts.sidebar.selectTemplateFor:Custom Chat",
    );
    expect(
      screen.getByLabelText("prompts.sidebar.defaultTemplateFor:Default Chat"),
    ).toHaveAttribute("title", "prompts.sidebar.defaultTemplateFor:Default Chat");
    expect(
      screen.getByLabelText("prompts.sidebar.templateScopeFor:Default Chat:prompts.scopes.chat"),
    ).toHaveAttribute(
      "title",
      "prompts.sidebar.templateScopeFor:Default Chat:prompts.scopes.chat",
    );
    expect(
      screen.getByLabelText("prompts.sidebar.templateScopeFor:Custom Chat:prompts.scopes.chat"),
    ).toHaveAttribute(
      "title",
      "prompts.sidebar.templateScopeFor:Custom Chat:prompts.scopes.chat",
    );
    expect(
      screen.getByLabelText("prompts.sidebar.boundCharactersFor:Custom Chat:2"),
    ).toHaveAttribute("title", "prompts.sidebar.boundCharactersFor:Custom Chat:2");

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
    const duplicateItem = screen.getByRole("menuitem", {
      name: "prompts.sidebar.duplicateTemplateFor:Custom Chat",
    });
    expect(duplicateItem).toHaveAttribute(
      "title",
      "prompts.sidebar.duplicateTemplateFor:Custom Chat",
    );
    await user.click(duplicateItem);

    expect(onDuplicate).toHaveBeenCalledWith("custom-template");

    await user.click(actionsButton);
    const deleteItem = screen.getByRole("menuitem", {
      name: "prompts.sidebar.deleteTemplateFor:Custom Chat",
    });
    expect(deleteItem).toHaveAttribute(
      "title",
      "prompts.sidebar.deleteTemplateFor:Custom Chat",
    );
    await user.click(deleteItem);

    expect(onDelete).toHaveBeenCalledWith("custom-template");
  });
});
