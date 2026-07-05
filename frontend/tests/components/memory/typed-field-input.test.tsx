import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { TypedFieldInput } from "@/components/memory/typed-field-input";
import type { TableSchemeColumnDef } from "@/hooks/use-table-scheme";

function makeColumn(overrides: Partial<TableSchemeColumnDef> = {}): TableSchemeColumnDef {
  return {
    key: "mood",
    name: "Mood",
    description: "",
    examples: [],
    ...overrides,
  };
}

describe("TypedFieldInput", () => {
  it("names text inputs from the memory field label", () => {
    render(
      <TypedFieldInput
        column={makeColumn()}
        value=""
        onChange={vi.fn()}
        ariaLabel="Mood"
      />,
    );

    expect(screen.getByRole("textbox", { name: "Mood" })).toHaveAttribute("title", "Mood");
  });

  it("names boolean selects from the memory field label", () => {
    render(
      <TypedFieldInput
        column={makeColumn({ key: "archived", name: "Archived", ui_type: "boolean" })}
        value=""
        onChange={vi.fn()}
        ariaLabel="Archived"
      />,
    );

    expect(
      screen.getByRole("combobox", { name: "Archived" }),
    ).toHaveAttribute("title", "Archived");
  });

  it("names select triggers and custom value inputs separately", () => {
    render(
      <TypedFieldInput
        column={makeColumn({
          name: "Status",
          ui_type: "select",
          examples: ["open", "closed"],
        })}
        value="custom"
        onChange={vi.fn()}
        ariaLabel="Status"
      />,
    );

    expect(screen.getByRole("combobox", { name: "Status" })).toHaveAttribute(
      "title",
      "Status",
    );
    expect(screen.getByRole("textbox", { name: "Status customValue" })).toHaveAttribute(
      "title",
      "Status customValue",
    );
  });
});
