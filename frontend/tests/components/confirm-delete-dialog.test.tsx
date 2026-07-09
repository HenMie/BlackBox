import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ConfirmDeleteDialog } from "@/components/confirm-delete-dialog";
import enMessages from "../../messages/en.json";
import zhMessages from "../../messages/zh-CN.json";

vi.mock("next-intl", () => ({
  useTranslations: (namespace: string) => (key: string, values?: { name?: string }) =>
    values?.name ? `${namespace}.${key}.${values.name}` : `${namespace}.${key}`,
}));

describe("ConfirmDeleteDialog", () => {
  it("requires the exact character name before confirming deletion", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();

    render(
      <ConfirmDeleteDialog
        open={true}
        onOpenChange={vi.fn()}
        name="Avery"
        onConfirm={onConfirm}
      />,
    );

    expect(
      screen.getByRole("alertdialog", { name: "character.deleteCharacterFor.Avery" }),
    ).toBeInTheDocument();
    const confirmButton = screen.getByRole("button", { name: "character.confirmDeleteFor.Avery" });
    expect(confirmButton).toBeDisabled();
    expect(confirmButton).toHaveAttribute("type", "button");
    expect(confirmButton).toHaveAttribute("title", "character.confirmDeleteFor.Avery");

    await user.type(screen.getByLabelText("character.typeNameToConfirm.Avery"), "Aver");
    expect(confirmButton).toBeDisabled();

    await user.type(screen.getByLabelText("character.typeNameToConfirm.Avery"), "y");
    expect(confirmButton).not.toBeDisabled();

    await user.click(confirmButton);
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });

  it("names loading controls while deletion is pending", () => {
    render(
      <ConfirmDeleteDialog
        open={true}
        onOpenChange={vi.fn()}
        name="Avery"
        onConfirm={vi.fn()}
        loading={true}
      />,
    );

    const cancelButton = screen.getByRole("button", { name: "common.cancel" });
    expect(cancelButton).toBeDisabled();
    expect(cancelButton).toHaveAttribute("type", "button");
    expect(cancelButton).toHaveAttribute("title", "common.cancel");

    const confirmButton = screen.getByRole("button", { name: "common.deleting" });
    expect(confirmButton).toBeDisabled();
    expect(confirmButton).toHaveAttribute("type", "button");
    expect(confirmButton).toHaveAttribute("aria-busy", "true");
    expect(confirmButton).toHaveAttribute("title", "common.deleting");
  });

  it("locks the confirmation dialog while deletion is pending", async () => {
    const user = userEvent.setup();
    const onOpenChange = vi.fn();

    render(
      <ConfirmDeleteDialog
        open={true}
        onOpenChange={onOpenChange}
        name="Avery"
        onConfirm={vi.fn()}
        loading={true}
      />,
    );

    const nameInput = screen.getByLabelText("character.typeNameToConfirm.Avery");
    expect(nameInput).toBeDisabled();

    await user.keyboard("{Escape}");

    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(onOpenChange).not.toHaveBeenCalledWith(false);
  });

  it("keeps target-specific delete confirmation labels in every locale", () => {
    expect(enMessages.character.deleteCharacterFor).toContain("{name}");
    expect(zhMessages.character.deleteCharacterFor).toContain("{name}");
    expect(enMessages.character.confirmDeleteFor).toContain("{name}");
    expect(zhMessages.character.confirmDeleteFor).toContain("{name}");
  });
});
