import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { EditorHeader } from "@/components/prompts/editor-header";
import type { TemplateWithBlocks } from "@/hooks/use-prompts";

vi.mock("next-intl", () => ({
  useTranslations: () => {
    const t = (key: string, values?: Record<string, unknown>) =>
      typeof values?.name === "string" ? `${key}:${values.name}` : key;
    t.raw = () => ({ chat: "Chat", diary: "Diary", moment: "Moment" });
    return t;
  },
}));

const template: TemplateWithBlocks = {
  id: "template-1",
  user_id: "user-1",
  character_id: null,
  name: "Warm Chat",
  scope: "chat",
  is_default: false,
  bound_character_count: 0,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  blocks: [],
};

function renderHeader(overrides: Partial<React.ComponentProps<typeof EditorHeader>> = {}) {
  const props = {
    template,
    boundCharacters: [],
    onNameChange: vi.fn(),
    onScopeChange: vi.fn(),
    onDuplicate: vi.fn(),
    ...overrides,
  };
  render(<EditorHeader {...props} />);
  return props;
}

describe("prompt editor controls", () => {
  it("keeps only prompt composition controls in the header", () => {
    renderHeader();

    expect(screen.getAllByRole("combobox")).toHaveLength(1);
    expect(screen.getByRole("combobox", { name: "scopeFor:Warm Chat" })).toBeInTheDocument();
    expect(screen.queryByRole("slider")).not.toBeInTheDocument();
    expect(screen.queryByRole("spinbutton")).not.toBeInTheDocument();
    expect(screen.queryByRole("switch")).not.toBeInTheDocument();
  });

  it("disables composition changes for a read-only template", () => {
    renderHeader({ readOnly: true, template: { ...template, is_default: true } });
    expect(screen.getByRole("combobox", { name: "scopeFor:Warm Chat" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "editTemplateNameFor:Warm Chat" })).not.toBeInTheDocument();
  });

  it("renames a template through the inline title editor", async () => {
    const user = userEvent.setup();
    const props = renderHeader();

    await user.click(screen.getByRole("button", { name: "editTemplateNameFor:Warm Chat" }));
    const input = screen.getByRole("textbox", { name: "templateNameFor:Warm Chat" });
    await user.clear(input);
    await user.type(input, "Evening Chat{Enter}");

    expect(props.onNameChange).toHaveBeenCalledWith("Evening Chat");
  });

  it("exposes duplicate progress and prevents another submission", () => {
    renderHeader({ duplicateBusy: true });
    const button = screen.getByRole("button", { name: "duplicatingTemplate" });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute("aria-busy", "true");
  });
});
