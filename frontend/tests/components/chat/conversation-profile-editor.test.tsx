import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { ConversationProfileEditor } from "@/components/chat/conversation-profile-editor";

const mockUpdate = vi.fn();

let mockProfiles = [
  {
    id: "profile-1",
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    username: "Archive profile",
    avatar_url: null,
    persona: "Initial persona",
    signature: null,
    birthday: null,
    is_default: true,
  },
];

vi.mock("next-intl", () => ({
  useTranslations: (namespace: string) => (key: string) => `${namespace}.${key}`,
}));

vi.mock("@/hooks/use-user-profiles", () => ({
  useUserProfiles: () => ({
    profiles: mockProfiles,
    update: mockUpdate,
  }),
}));

vi.mock("@/components/settings/user-profile-editor-dialog", () => ({
  EMPTY_USER_PROFILE_FORM: {
    username: "",
    avatar_url: "",
    persona: "",
    signature: "",
    birthday: "",
  },
  UserProfileEditorDialog: ({
    open,
    statusMessage,
    onSave,
  }: {
    open: boolean;
    statusMessage?: { type: "success" | "error"; text: string } | null;
    onSave: () => void;
  }) =>
    open ? (
      <div>
        {statusMessage ? <p>{statusMessage.text}</p> : null}
        <button type="button" onClick={onSave}>
          save
        </button>
      </div>
    ) : null,
}));

describe("ConversationProfileEditor", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockProfiles = [
      {
        id: "profile-1",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
        username: "Archive profile",
        avatar_url: null,
        persona: "Initial persona",
        signature: null,
        birthday: null,
        is_default: true,
      },
    ];
  });

  it("shows an explicit error message when saving fails", async () => {
    const user = userEvent.setup();
    const onOpenChange = vi.fn();
    mockUpdate.mockRejectedValueOnce(new Error("profile update failed"));

    render(
      <ConversationProfileEditor
        profileId="profile-1"
        open
        onOpenChange={onOpenChange}
      />,
    );

    await user.click(screen.getByRole("button", { name: "save" }));

    await waitFor(() => {
      expect(screen.getByText("profile update failed")).toBeInTheDocument();
    });
    expect(onOpenChange).not.toHaveBeenCalled();
  });
});
