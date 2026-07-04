import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryFormBase } from "@/components/memory/memory-form-base";

describe("MemoryFormBase", () => {
  it("uses non-submit buttons for save and cancel actions", () => {
    render(
      <MemoryFormBase onSave={vi.fn()} onCancel={vi.fn()} saving={false}>
        <div>content</div>
      </MemoryFormBase>,
    );

    expect(screen.getByRole("button", { name: "save" })).toHaveAttribute(
      "type",
      "button",
    );
    expect(screen.getByRole("button", { name: "cancel" })).toHaveAttribute(
      "type",
      "button",
    );
  });
});
