import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ConversationProfileSelector } from "@/components/chat/conversation-profile-selector";

const mockUpdateConversation = vi.fn();
let mockProfiles: Array<{ id: string; username: string; avatar_url: string | null; is_default?: boolean }> = [];

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((promiseResolve, promiseReject) => {
    resolve = promiseResolve;
    reject = promiseReject;
  });
  return { promise, resolve, reject };
}

vi.mock("@/hooks/use-user-profiles", () => ({
  useUserProfiles: () => ({ profiles: mockProfiles, loading: false, refresh: vi.fn() }),
}));

vi.mock("@/stores/chat-store", () => ({
  useChatStore: (selector: (s: { updateConversation: typeof mockUpdateConversation }) => unknown) =>
    selector({ updateConversation: mockUpdateConversation }),
}));

describe("ConversationProfileSelector", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockProfiles = [
      { id: "profile-1", username: "工作模式", avatar_url: null, is_default: true },
      { id: "profile-2", username: "长期关系记录档案（超长名称测试）", avatar_url: null },
    ];
    mockUpdateConversation.mockResolvedValue(undefined);
  });

  it("renders a compact trigger with current profile label", () => {
    render(
      <ConversationProfileSelector
        conversationId="conv-1"
        currentProfileId="profile-1"
        currentProfileName="工作模式"
      />,
    );

    const trigger = screen.getByRole("button", { name: /工作模式/i });
    expect(trigger).toBeInTheDocument();
    expect(trigger).toHaveAttribute("title", "changeProfile: 工作模式");
    expect(trigger.className).toContain("max-w-[7.5rem]");
    expect(trigger.className).toContain("rounded-full");
  });

  it("shows fallback label when no profile is bound", () => {
    render(
      <ConversationProfileSelector
        conversationId="conv-1"
        currentProfileId={null}
        currentProfileName={null}
      />,
    );

    expect(screen.getByRole("button", { name: "changeProfile: noProfileBound" })).toHaveAttribute(
      "title",
      "changeProfile: noProfileBound",
    );
  });

  it("opens the popover and updates the conversation when selecting a different profile", async () => {
    const user = userEvent.setup();

    render(
      <ConversationProfileSelector
        conversationId="conv-1"
        currentProfileId="profile-1"
        currentProfileName="工作模式"
      />,
    );

    await user.click(screen.getByRole("button", { name: /工作模式/i }));
    const dialog = await screen.findByRole("dialog", { name: "selectProfile" });
    const option = within(dialog).getByRole("button", { name: /长期关系记录档案（超长名称测试）/i });
    expect(option).toHaveAttribute("title", "长期关系记录档案（超长名称测试）");
    await user.click(option);

    expect(mockUpdateConversation).toHaveBeenCalledWith("conv-1", {
      user_profile_id: "profile-2",
    });
  });

  it("keeps the popover open and shows the concrete profile switch failure", async () => {
    const user = userEvent.setup();
    mockUpdateConversation.mockRejectedValueOnce(new Error("profile switch denied"));

    render(
      <ConversationProfileSelector
        conversationId="conv-1"
        currentProfileId="profile-1"
        currentProfileName="工作模式"
      />,
    );

    await user.click(screen.getByRole("button", { name: /工作模式/i }));
    const dialog = await screen.findByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: /长期关系记录档案（超长名称测试）/i }));

    await waitFor(() => {
      const alert = within(dialog).getByRole("alert", { name: "profileChangeFailed" });
      const error = within(alert).getByText("profile switch denied");
      expect(alert).toHaveAttribute("aria-describedby", error.id);
      expect(alert).toHaveTextContent("profile switch denied");
    });
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("marks profile switching busy and blocks duplicate submissions", async () => {
    const user = userEvent.setup();
    const updateRequest = createDeferred<void>();
    const onEditProfile = vi.fn();
    mockUpdateConversation.mockReturnValueOnce(updateRequest.promise);

    render(
      <ConversationProfileSelector
        conversationId="conv-1"
        currentProfileId="profile-1"
        currentProfileName="工作模式"
        onEditProfile={onEditProfile}
      />,
    );

    await user.click(screen.getByRole("button", { name: /工作模式/i }));
    const dialog = await screen.findByRole("dialog");
    const option = within(dialog).getByRole("button", { name: /长期关系记录档案（超长名称测试）/i });
    await user.click(option);

    await waitFor(() => {
      const status = within(dialog).getByRole("status", { name: "changingProfile" });
      expect(status).toHaveAttribute("aria-busy", "true");
      expect(status).toHaveTextContent("changingProfile");
      expect(screen.getByRole("button", { name: "changingProfile" })).toHaveAttribute(
        "title",
        "changingProfile",
      );
      expect(option).toBeDisabled();
      expect(within(dialog).getByRole("button", { name: "editCurrentProfile" })).toBeDisabled();
      expect(within(dialog).getByRole("link", { name: "createProfile" })).toHaveAttribute(
        "aria-disabled",
        "true",
      );
    });
    await user.click(option);
    expect(mockUpdateConversation).toHaveBeenCalledTimes(1);
    await user.keyboard("{Escape}");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "editCurrentProfile" }));
    expect(onEditProfile).not.toHaveBeenCalled();
    await user.click(within(dialog).getByRole("link", { name: "createProfile" }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    updateRequest.resolve(undefined);

    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
  });

  it("keeps the current popover open when a previous conversation profile switch finishes", async () => {
    const user = userEvent.setup();
    const updateRequest = createDeferred<void>();
    mockUpdateConversation.mockReturnValueOnce(updateRequest.promise);

    const { rerender } = render(
      <ConversationProfileSelector
        conversationId="conv-1"
        currentProfileId="profile-1"
        currentProfileName="工作模式"
      />,
    );

    await user.click(screen.getByRole("button", { name: /工作模式/i }));
    const dialog = await screen.findByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: /长期关系记录档案（超长名称测试）/i }));

    await waitFor(() => {
      expect(within(dialog).getByRole("status")).toHaveTextContent("changingProfile");
    });

    rerender(
      <ConversationProfileSelector
        conversationId="conv-2"
        currentProfileId="profile-1"
        currentProfileName="工作模式"
      />,
    );

    await waitFor(() => {
      expect(within(screen.getByRole("dialog")).queryByRole("status")).not.toBeInTheDocument();
    });

    updateRequest.resolve(undefined);
    await updateRequest.promise;

    await waitFor(() => {
      expect(mockUpdateConversation).toHaveBeenCalledWith("conv-1", {
        user_profile_id: "profile-2",
      });
    });
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("shows edit action only when a current profile is bound", async () => {
    const user = userEvent.setup();

    const { rerender } = render(
      <ConversationProfileSelector
        conversationId="conv-1"
        currentProfileId="profile-1"
        currentProfileName="工作模式"
      />,
    );

    await user.click(screen.getByRole("button", { name: /工作模式/i }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByRole("button", { name: "editCurrentProfile" })).toHaveAttribute(
      "title",
      "editCurrentProfile",
    );
    const createLink = within(dialog).getByRole("link", { name: "createProfile" });
    expect(createLink).toHaveAttribute(
      "href",
      "/settings?panel=profile",
    );
    expect(createLink).toHaveAttribute("title", "createProfile");

    await user.click(document.body);

    rerender(
      <ConversationProfileSelector
        conversationId="conv-1"
        currentProfileId={null}
        currentProfileName={null}
      />,
    );

    await user.click(screen.getByRole("button", { name: "changeProfile: noProfileBound" }));
    const noProfileDialog = await screen.findByRole("dialog");
    expect(within(noProfileDialog).queryByRole("button", { name: "editCurrentProfile" })).not.toBeInTheDocument();
  });

  it("calls onEditProfile with current profile id after closing the popover", async () => {
    const user = userEvent.setup();
    const onEditProfile = vi.fn();

    render(
      <ConversationProfileSelector
        conversationId="conv-1"
        currentProfileId="profile-1"
        currentProfileName="工作模式"
        onEditProfile={onEditProfile}
      />,
    );

    await user.click(screen.getByRole("button", { name: /工作模式/i }));
    await user.click(await screen.findByRole("button", { name: "editCurrentProfile" }));

    expect(onEditProfile).toHaveBeenCalledWith("profile-1");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("marks the current profile inside the popover", async () => {
    const user = userEvent.setup();

    render(
      <ConversationProfileSelector
        conversationId="conv-1"
        currentProfileId="profile-1"
        currentProfileName="工作模式"
      />,
    );

    await user.click(screen.getByRole("button", { name: /工作模式/i }));

    const dialog = await screen.findByRole("dialog");
    const currentOption = within(dialog).getByRole("button", { name: /工作模式/i });
    expect(currentOption).toHaveAttribute("aria-pressed", "true");
    expect(currentOption).toHaveAttribute("title", "工作模式");
    expect(currentOption.className).toContain("box-border");
  });
});
