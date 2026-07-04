import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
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
    expect(screen.getByRole("textbox", { name: "persona" })).toHaveValue(
      "Keeps a tidy archive.",
    );
    expect(screen.getByRole("textbox", { name: "signature" })).toHaveValue(
      "Warm and concise.",
    );
    expect(screen.getByLabelText("birthday")).toHaveValue("2024-02-03");
  });
});
