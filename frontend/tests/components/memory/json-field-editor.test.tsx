import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { JsonFieldEditor } from "@/components/memory/json-field-editor";

describe("JsonFieldEditor", () => {
  it("renames a property when the new key is unique", () => {
    const onChange = vi.fn();

    render(
      <JsonFieldEditor
        value={{ first: "1", second: "2" }}
        onChange={onChange}
      />,
    );

    expect(screen.getByRole("textbox", { name: "key - first" })).toHaveValue("first");
    expect(screen.getByRole("textbox", { name: "value - first" })).toHaveValue("1");
    expect(screen.getByRole("textbox", { name: "key - second" })).toHaveValue("second");
    expect(screen.getByRole("textbox", { name: "value - second" })).toHaveValue("2");
    expect(
      screen.getByRole("button", { name: "removeProperty - first" }),
    ).toHaveAttribute("title", "removeProperty - first");
    expect(screen.getByRole("button", { name: "addProperty" })).toHaveAttribute(
      "title",
      "addProperty",
    );

    fireEvent.change(screen.getByRole("textbox", { name: "key - first" }), {
      target: { value: "renamed" },
    });

    expect(onChange).toHaveBeenCalledWith({ renamed: "1", second: "2" });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("adds a unique empty property and removes properties immutably", () => {
    const onChange = vi.fn();

    render(
      <JsonFieldEditor
        value={{ "": "draft", key_1: "taken" }}
        onChange={onChange}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "addProperty" }));

    expect(onChange).toHaveBeenCalledWith({
      "": "draft",
      key_1: "taken",
      key_2: "",
    });

    fireEvent.click(screen.getByRole("button", { name: "removeProperty - 1" }));

    expect(onChange).toHaveBeenLastCalledWith({ key_1: "taken" });
  });

  it("blocks duplicate property keys instead of overwriting values", () => {
    const onChange = vi.fn();

    render(
      <JsonFieldEditor
        value={{ first: "1", second: "2" }}
        onChange={onChange}
      />,
    );

    fireEvent.change(screen.getByRole("textbox", { name: "key - first" }), {
      target: { value: "second" },
    });

    expect(onChange).not.toHaveBeenCalled();
    expect(screen.getByRole("alert", { name: "propertyKeyError" })).toHaveAccessibleDescription(
      "duplicatePropertyKey",
    );
  });
});
