import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { TaskForm } from "@/components/memory/forms/task-form";

describe("TaskForm", () => {
  it("names preset and custom status controls separately", () => {
    render(<TaskForm onSave={vi.fn()} />);

    expect(
      screen.getByRole("combobox", { name: "statusPreset" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("textbox", { name: "customStatus" }),
    ).toHaveValue("pending");
  });
});
