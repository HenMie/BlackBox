import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { ConversationProfileEditor } from "@/components/chat/conversation-profile-editor";

const mockUpdate = vi.fn();

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((promiseResolve) => {
    resolve = promiseResolve;
  });
  return { promise, resolve };
}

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
      {
        id: "profile-2",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
        username: "Second profile",
        avatar_url: null,
        persona: "Second persona",
        signature: null,
        birthday: null,
        is_default: false,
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

  it("does not close the current editor when a previous profile save finishes", async () => {
    const user = userEvent.setup();
    const updateRequest = createDeferred<void>();
    const onOpenChange = vi.fn();
    const onSaved = vi.fn();
    mockUpdate.mockReturnValueOnce(updateRequest.promise);

    const { rerender } = render(
      <ConversationProfileEditor
        profileId="profile-1"
        open
        onOpenChange={onOpenChange}
        onSaved={onSaved}
      />,
    );

    await user.click(screen.getByRole("button", { name: "save" }));

    rerender(
      <ConversationProfileEditor
        profileId="profile-2"
        open
        onOpenChange={onOpenChange}
        onSaved={onSaved}
      />,
    );

    updateRequest.resolve(undefined);
    await updateRequest.promise;

    await waitFor(() => {
      expect(mockUpdate).toHaveBeenCalledWith(
        "profile-1",
        expect.objectContaining({ username: "Archive profile" }),
      );
    });
    expect(onSaved).not.toHaveBeenCalled();
    expect(onOpenChange).not.toHaveBeenCalledWith(false);
    expect(screen.getByRole("button", { name: "save" })).toBeInTheDocument();
  });
});
