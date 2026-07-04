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

    expect(screen.getAllByRole("textbox", { name: "key" })).toHaveLength(2);
    expect(screen.getAllByRole("textbox", { name: "value" })).toHaveLength(2);

    fireEvent.change(screen.getAllByRole("textbox", { name: "key" })[0], {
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

    fireEvent.change(screen.getAllByRole("textbox", { name: "key" })[0], {
      target: { value: "second" },
    });

    expect(onChange).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("duplicatePropertyKey");
  });
});
