import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { UserProfilesPanel } from "@/components/settings/user-profiles-panel";

const mocks = vi.hoisted(() => ({
  profiles: [] as Array<Record<string, unknown>>,
  loading: false,
  error: null as string | null,
  create: vi.fn(),
  update: vi.fn(),
  remove: vi.fn(),
  setDefault: vi.fn(),
  loadConversations: vi.fn().mockResolvedValue(undefined),
  conversations: [] as Array<Record<string, unknown>>,
}));

vi.mock("next-intl", () => ({
  useTranslations: (namespace: string) => (key: string, values?: Record<string, unknown>) => {
    if (values && "count" in values) {
      return `${namespace}.${key}.${String(values.count)}`;
    }
    if (values && "name" in values) {
      return `${namespace}.${key}.${String(values.name)}`;
    }
    return `${namespace}.${key}`;
  },
}));

vi.mock("@/hooks/use-user-profiles", () => ({
  useUserProfiles: () => ({
    profiles: mocks.profiles,
    loading: mocks.loading,
    error: mocks.error,
    create: mocks.create,
    update: mocks.update,
    remove: mocks.remove,
    setDefault: mocks.setDefault,
  }),
}));

vi.mock("@/stores/chat-store", () => ({
  useChatStore: (selector: (state: Record<string, unknown>) => unknown) =>
    selector({
      conversations: mocks.conversations,
      loadConversations: mocks.loadConversations,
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
  UserProfileEditorDialog: () => null,
}));

describe("UserProfilesPanel", () => {
  beforeEach(() => {
    mocks.profiles = [];
    mocks.loading = false;
    mocks.error = null;
    mocks.conversations = [];
    mocks.create.mockReset();
    mocks.update.mockReset();
    mocks.remove.mockReset();
    mocks.setDefault.mockReset();
    mocks.loadConversations.mockClear();
  });

  it("shows a guided empty state and create action", async () => {
    const user = userEvent.setup();

    render(<UserProfilesPanel />);

    expect(screen.getByText("userProfile.noProfiles")).toBeInTheDocument();
    const addButtons = screen.getAllByRole("button", { name: "userProfile.addProfile" });
    expect(addButtons.length).toBeGreaterThanOrEqual(2);

    await user.click(addButtons[1]);
    expect(mocks.loadConversations).toHaveBeenCalledWith("all");
  });

  it("keeps birthday in the detail section and disables delete for bound profiles", () => {
    mocks.profiles = [
      {
        id: "profile-1",
        username: "Avery",
        avatar_url: null,
        persona: "Archivist persona",
        signature: "Keeps every thread tidy.",
        birthday: "2024-02-03",
        is_default: false,
      },
      {
        id: "profile-2",
        username: "Morgan",
        avatar_url: null,
        persona: null,
        signature: null,
        birthday: null,
        is_default: true,
      },
    ];
    mocks.conversations = [
      { id: "conv-1", user_profile_id: "profile-1" },
    ];

    render(<UserProfilesPanel />);

    expect(screen.getByText("2024-02-03")).toBeInTheDocument();
    expect(screen.getByText("userProfile.boundCount.1")).toBeInTheDocument();
    expect(screen.getAllByText("2024-02-03")).toHaveLength(1);

    const deleteButton = screen.getByRole("button", { name: "userProfile.cannotDeleteBound.1" });
    expect(deleteButton).toBeDisabled();
  });
});
