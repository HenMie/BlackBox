import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  EMPTY_USER_PROFILE_FORM,
  UserProfileEditorDialog,
} from "@/components/settings/user-profile-editor-dialog";

vi.mock("@/components/avatar-uploader", () => ({
  AvatarUploader: () => <div data-testid="avatar-uploader" />,
}));

describe("UserProfileEditorDialog", () => {
  it("names profile editor fields", () => {
    render(
      <UserProfileEditorDialog
        open={true}
        editing={false}
        form={{
          ...EMPTY_USER_PROFILE_FORM,
          username: "Avery",
          persona: "Keeps a tidy archive.",
          signature: "Warm and concise.",
          birthday: "2024-02-03",
        }}
        saving={false}
        onOpenChange={vi.fn()}
        onSave={vi.fn()}
        setForm={vi.fn()}
      />,
    );

    expect(screen.getByRole("textbox", { name: "username" })).toHaveValue("Avery");
    expect(screen.getByRole("textbox", { name: "username" })).toHaveAttribute("title", "username");
    expect(screen.getByRole("textbox", { name: "persona" })).toHaveValue(
      "Keeps a tidy archive.",
    );
    expect(screen.getByRole("textbox", { name: "persona" })).toHaveAttribute("title", "persona");
    expect(screen.getByRole("textbox", { name: "signature" })).toHaveValue(
      "Warm and concise.",
    );
    expect(screen.getByRole("textbox", { name: "signature" })).toHaveAttribute("title", "signature");
    expect(screen.getByLabelText("birthday")).toHaveValue("2024-02-03");
    expect(screen.getByLabelText("birthday")).toHaveAttribute("title", "birthday");
  });

  it("uses assertive alerts for save errors and polite status for success", () => {
    const props = {
      open: true,
      editing: true,
      form: {
        ...EMPTY_USER_PROFILE_FORM,
        username: "Avery",
      },
      saving: false,
      onOpenChange: vi.fn(),
      onSave: vi.fn(),
      setForm: vi.fn(),
    };

    const { rerender } = render(
      <UserProfileEditorDialog
        {...props}
        statusMessage={{ type: "error", title: "saveFailed", text: "profile save failed" }}
      />,
    );

    const alert = screen.getByRole("alert", { name: "saveFailed" });
    expect(alert).toHaveAccessibleDescription("profile save failed");
    expect(alert).toHaveAttribute("aria-live", "assertive");

    rerender(
      <UserProfileEditorDialog
        {...props}
        statusMessage={{ type: "success", text: "profile saved" }}
      />,
    );

    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("profile saved");
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("marks save controls as explicit buttons with pending state", () => {
    render(
      <UserProfileEditorDialog
        open={true}
        editing={true}
        form={{
          ...EMPTY_USER_PROFILE_FORM,
          username: "Avery",
        }}
        saving={true}
        onOpenChange={vi.fn()}
        onSave={vi.fn()}
        setForm={vi.fn()}
      />,
    );

    const cancelButton = screen.getByRole("button", { name: "cancel" });
    expect(cancelButton).toHaveAttribute("type", "button");
    expect(cancelButton).toHaveAttribute("aria-label", "cancel");
    expect(cancelButton).toHaveAttribute("title", "cancel");
    const saveButton = screen.getByRole("button", { name: "saving" });
    expect(saveButton).toHaveAttribute("type", "button");
    expect(saveButton).toHaveAttribute("aria-busy", "true");
    expect(saveButton).toHaveAttribute("aria-live", "polite");
    expect(saveButton).toHaveAttribute("aria-atomic", "true");
    expect(saveButton).toHaveAttribute("aria-label", "saving");
    expect(saveButton).toHaveAttribute("title", "saving");
    expect(saveButton.querySelector(".animate-spin")).toHaveAttribute("aria-hidden", "true");
  });

  it("keeps profile editor close affordances disabled while saving", async () => {
    const user = userEvent.setup();
    const onOpenChange = vi.fn();

    render(
      <UserProfileEditorDialog
        open={true}
        editing={true}
        form={{
          ...EMPTY_USER_PROFILE_FORM,
          username: "Avery",
        }}
        saving={true}
        onOpenChange={onOpenChange}
        onSave={vi.fn()}
        setForm={vi.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "cancel" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "close" })).not.toBeInTheDocument();

    await user.keyboard("{Escape}");

    expect(onOpenChange).not.toHaveBeenCalledWith(false);
  });
});
