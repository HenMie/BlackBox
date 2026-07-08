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
    expect(screen.getByRole("button", { name: "save" })).toHaveAttribute(
      "title",
      "save",
    );
    expect(screen.getByRole("button", { name: "cancel" })).toHaveAttribute(
      "type",
      "button",
    );
    expect(screen.getByRole("button", { name: "cancel" })).toHaveAttribute(
      "title",
      "cancel",
    );
  });

  it("announces save errors as alerts", () => {
    render(
      <MemoryFormBase
        onSave={vi.fn()}
        onCancel={vi.fn()}
        saving={false}
        error="save failed"
      >
        <div>content</div>
      </MemoryFormBase>,
    );

    expect(screen.getByRole("alert", { name: "memorySaveFailed" })).toHaveAccessibleDescription(
      "save failed",
    );
  });

  it("announces save progress while saving", () => {
    render(
      <MemoryFormBase onSave={vi.fn()} onCancel={vi.fn()} saving>
        <div>content</div>
      </MemoryFormBase>,
    );

    const savingButton = screen.getByRole("button", { name: "saving" });
    expect(savingButton).toBeDisabled();
    expect(savingButton).toHaveAttribute("title", "saving");
    expect(savingButton).toHaveAttribute("aria-busy", "true");
    expect(savingButton).toHaveAttribute("aria-live", "polite");
    expect(savingButton).toHaveAttribute("aria-atomic", "true");
    expect(savingButton.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });
});
