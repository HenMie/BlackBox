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

    fireEvent.change(screen.getByRole("textbox", { name: "key - first" }), {
      target: { value: "renamed" },
    });

    expect(onChange).toHaveBeenCalledWith({ renamed: "1", second: "2" });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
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
    expect(screen.getByRole("alert")).toHaveTextContent("duplicatePropertyKey");
  });
});
