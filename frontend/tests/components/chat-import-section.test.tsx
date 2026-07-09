import { describe, expect, it, vi, beforeEach } from "vitest";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ApiError } from "@/lib/api";
import { ChatImportSection } from "@/components/chat-import-section";

const apiMock = vi.hoisted(() => vi.fn());
const refreshProfilesMock = vi.hoisted(() => vi.fn());

let mockProfiles: Array<{
  id: string;
  username: string;
  avatar_url: string | null;
  is_default?: boolean;
}> = [];
let mockProfilesLoading = false;
let mockProfilesError: string | null = null;

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...actual,
    api: apiMock,
  };
});

vi.mock("@/hooks/use-user-profiles", () => ({
  useUserProfiles: () => ({
    profiles: mockProfiles,
    loading: mockProfilesLoading,
    error: mockProfilesError,
    refresh: refreshProfilesMock,
  }),
}));

function renderSection(characterId = "char-1") {
  return render(<ChatImportSection characterId={characterId} />);
}

function getFileInput(container: HTMLElement) {
  const input = container.querySelector('input[type="file"]');
  if (!(input instanceof HTMLInputElement)) {
    throw new Error("Expected file input to exist");
  }
  return input;
}

function uploadChatFile(container: HTMLElement) {
  fireEvent.change(getFileInput(container), {
    target: {
      files: [new File(["{}"], "chat.jsonl", { type: "application/json" })],
    },
  });
}

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("ChatImportSection", () => {
  beforeEach(() => {
    apiMock.mockReset();
    refreshProfilesMock.mockReset();
    mockProfiles = [
      {
        id: "profile-1",
        username: "Default",
        avatar_url: null,
        is_default: true,
      },
    ];
    mockProfilesLoading = false;
    mockProfilesError = null;
  });

  it("announces target conversation loading while the request is pending", async () => {
    const pendingLoad = createDeferred<Array<{ id: string; title: string }>>();
    apiMock.mockReturnValueOnce(pendingLoad.promise);

    renderSection();

    const status = await screen.findByRole("status");
    expect(status).toHaveTextContent("importLoadingConversations");
    expect(status).toHaveAttribute("aria-busy", "true");
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(status).toHaveAttribute("aria-atomic", "true");
    const uploadButton = screen.getByRole("button", { name: "importSelectFile" });
    expect(uploadButton).toBeDisabled();
    expect(uploadButton).toHaveAccessibleDescription("SillyTavern (.jsonl) importLoadingConversations");
    expect(getFileInput(document.body)).toBeDisabled();
    expect(getFileInput(document.body)).toHaveAttribute(
      "aria-label",
      "importSelectFile - SillyTavern (.jsonl) - importLoadingConversations",
    );

    await act(async () => {
      pendingLoad.resolve([{ id: "conv-1", title: "Thread One" }]);
      await pendingLoad.promise;
    });
  });

  it("shows a concrete conversation load failure and lets the user retry", async () => {
    const user = userEvent.setup();
    const retryLoad = createDeferred<Array<{ id: string; title: string }>>();
    apiMock
      .mockRejectedValueOnce(new ApiError(503, "conversation index offline"))
      .mockReturnValueOnce(retryLoad.promise);

    renderSection();

    expect(screen.getByRole("combobox", { name: "importFormat" })).toBeInTheDocument();
    const alert = await screen.findByRole("alert", { name: "importLoadConversationsFailed" });
    expect(alert).toHaveAccessibleDescription("conversation index offline");
    expect(alert).toHaveTextContent("conversation index offline");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(alert).toHaveAttribute("aria-atomic", "true");
    const blockedUploadButton = screen.getByRole("button", { name: "importSelectFile" });
    expect(blockedUploadButton).toBeDisabled();
    expect(blockedUploadButton).toHaveAccessibleDescription("SillyTavern (.jsonl) conversation index offline");
    expect(getFileInput(document.body)).toBeDisabled();
    expect(getFileInput(document.body)).toHaveAttribute(
      "aria-label",
      "importSelectFile - SillyTavern (.jsonl) - conversation index offline",
    );

    const retryButton = screen.getByRole("button", { name: "retryLoad" });
    expect(retryButton).toHaveAttribute("title", "retryLoad");
    await user.click(retryButton);

    const retryingButton = screen.getByRole("button", { name: "importRetryingConversations" });
    expect(retryingButton).toBeDisabled();
    expect(retryingButton).toHaveTextContent("importRetryingConversations");
    expect(retryingButton).toHaveAttribute("title", "importRetryingConversations");
    expect(retryingButton).toHaveAttribute("aria-busy", "true");
    expect(retryingButton).toHaveAttribute("aria-live", "polite");
    expect(retryingButton).toHaveAttribute("aria-atomic", "true");
    expect(retryingButton.querySelector(".animate-spin")).toHaveAttribute("aria-hidden", "true");
    expect(screen.getByRole("alert", { name: "importLoadConversationsFailed" }))
      .toHaveAccessibleDescription("conversation index offline");

    await waitFor(() => {
      expect(apiMock).toHaveBeenCalledTimes(2);
    });

    await act(async () => {
      retryLoad.resolve([{ id: "conv-1", title: "Thread One" }]);
      await retryLoad.promise;
    });

    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "importTarget" })).toBeInTheDocument();
  });

  it("ignores stale conversation loads after switching characters", async () => {
    const user = userEvent.setup();
    const oldLoad = createDeferred<Array<{ id: string; title: string }>>();
    const newLoad = createDeferred<Array<{ id: string; title: string }>>();
    apiMock
      .mockReturnValueOnce(oldLoad.promise)
      .mockReturnValueOnce(newLoad.promise);

    const { rerender } = renderSection("char-old");

    await waitFor(() => {
      expect(apiMock).toHaveBeenCalledWith("/v1/conversations?character_id=char-old");
    });

    rerender(<ChatImportSection characterId="char-new" />);

    await waitFor(() => {
      expect(apiMock).toHaveBeenCalledWith("/v1/conversations?character_id=char-new");
    });

    await act(async () => {
      newLoad.resolve([{ id: "conv-new", title: "New Thread" }]);
      await newLoad.promise;
    });

    await user.click(screen.getByRole("combobox", { name: "importTarget" }));
    expect(await screen.findByText("New Thread")).toBeInTheDocument();

    await act(async () => {
      oldLoad.resolve([{ id: "conv-old", title: "Old Thread" }]);
      await oldLoad.promise;
    });

    expect(screen.queryByText("Old Thread")).not.toBeInTheDocument();
  });

  it("does not reuse the previous character target conversation after switching", async () => {
    const user = userEvent.setup();
    apiMock.mockImplementation((path: string, options?: RequestInit) => {
      if (path === "/v1/conversations?character_id=char-old") {
        return Promise.resolve([{ id: "conv-old", title: "Old Thread" }]);
      }
      if (path === "/v1/conversations?character_id=char-new") {
        return Promise.resolve([]);
      }
      if (path === "/v1/conversations" && options?.method === "POST") {
        return Promise.resolve({ id: "conv-new" });
      }
      if (path === "/v1/conversations/conv-new/import?format=sillytavern") {
        return Promise.resolve({ imported_count: 1, skipped_count: 0 });
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    const { container, rerender } = renderSection("char-old");

    await user.click(await screen.findByRole("combobox", { name: "importTarget" }));
    await user.click(await screen.findByText("Old Thread"));

    rerender(<ChatImportSection characterId="char-new" />);

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent("importNoConversations");
    });

    uploadChatFile(container);

    await waitFor(() => {
      expect(apiMock).toHaveBeenCalledWith("/v1/conversations", {
        method: "POST",
        body: JSON.stringify({
          character_id: "char-new",
          user_profile_id: "profile-1",
        }),
      });
    });
    await waitFor(() => {
      expect(screen.getByText("importSuccess").closest('[role="status"]'))
        .toHaveAttribute("role", "status");
    });
  });

  it("ignores stale import completions after switching characters", async () => {
    const pendingImport = createDeferred<{ imported_count: number; skipped_count: number }>();
    apiMock.mockImplementation((path: string, options?: RequestInit) => {
      if (path === "/v1/conversations?character_id=char-old") {
        return Promise.resolve([]);
      }
      if (path === "/v1/conversations?character_id=char-new") {
        return Promise.resolve([]);
      }
      if (path === "/v1/conversations" && options?.method === "POST") {
        return Promise.resolve({ id: "conv-old-created" });
      }
      if (path === "/v1/conversations/conv-old-created/import?format=sillytavern") {
        return pendingImport.promise;
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    const { container, rerender } = renderSection("char-old");

    await screen.findByText("importNoConversations");

    uploadChatFile(container);

    await waitFor(() => {
      expect(apiMock).toHaveBeenCalledWith(
        "/v1/conversations/conv-old-created/import?format=sillytavern",
        expect.objectContaining({
          method: "POST",
          body: expect.any(FormData),
        }),
      );
    });

    rerender(<ChatImportSection characterId="char-new" />);

    await screen.findByText("importNoConversations");
    expect(screen.getByRole("button", { name: "importSelectFile" })).not.toBeDisabled();

    await act(async () => {
      pendingImport.resolve({ imported_count: 1, skipped_count: 0 });
      await pendingImport.promise;
    });

    expect(screen.queryByText("importSuccess")).not.toBeInTheDocument();
    expect(screen.queryByText("importLoadingConversations")).not.toBeInTheDocument();
  });

  it("blocks new-conversation import before file selection when no user profile is available", async () => {
    mockProfiles = [];
    apiMock.mockResolvedValueOnce([]);
    const { container } = renderSection();

    await waitFor(() => {
      expect(screen.getByText("importNoConversations", { selector: "p" })).toHaveAttribute("role", "status");
    });

    const targetNotice = screen.getByText("importTarget: importNewConversation");
    expect(targetNotice).not.toHaveAttribute("role");
    const uploadButton = screen.getByRole("button", { name: "importSelectFile" });
    expect(uploadButton).toBeDisabled();
    expect(uploadButton).toHaveAccessibleDescription(
      "SillyTavern (.jsonl) importTarget: importNewConversation noProfiles",
    );
    expect(uploadButton).toHaveAttribute(
      "title",
      "importSelectFile - SillyTavern (.jsonl) - importTarget: importNewConversation - noProfiles",
    );
    const noProfilesNotice = screen.getByText("noProfiles", { selector: "p" });
    expect(noProfilesNotice).toHaveAttribute("role", "status");
    expect(noProfilesNotice).toHaveAttribute("aria-live", "polite");
    expect(getFileInput(container)).toBeDisabled();
    expect(getFileInput(container)).toHaveAttribute(
      "aria-label",
      "importSelectFile - SillyTavern (.jsonl) - importTarget: importNewConversation - noProfiles",
    );

    uploadChatFile(container);

    expect(apiMock).toHaveBeenCalledTimes(1);
  });

  it("waits for user profiles before new-conversation import", async () => {
    mockProfiles = [];
    mockProfilesLoading = true;
    apiMock.mockResolvedValueOnce([]);
    const { container } = renderSection();

    await waitFor(() => {
      expect(screen.getByText("importNoConversations", { selector: "p" })).toHaveAttribute("role", "status");
    });

    const targetNotice = screen.getByText("importTarget: importNewConversation");
    expect(targetNotice).not.toHaveAttribute("role");
    const uploadButton = screen.getByRole("button", { name: "importSelectFile" });
    expect(uploadButton).toBeDisabled();
    expect(uploadButton).toHaveAccessibleDescription(
      "SillyTavern (.jsonl) importTarget: importNewConversation importLoadingProfiles",
    );
    expect(uploadButton).toHaveAttribute(
      "title",
      "importSelectFile - SillyTavern (.jsonl) - importTarget: importNewConversation - importLoadingProfiles",
    );
    const profileLoadingNotice = screen.getByText("importLoadingProfiles", { selector: "p" });
    expect(profileLoadingNotice).toHaveAttribute("role", "status");
    expect(profileLoadingNotice).toHaveAttribute("aria-busy", "true");
    expect(profileLoadingNotice).toHaveAttribute("aria-live", "polite");
    expect(getFileInput(container)).toBeDisabled();
    expect(getFileInput(container)).toHaveAttribute(
      "aria-label",
      "importSelectFile - SillyTavern (.jsonl) - importTarget: importNewConversation - importLoadingProfiles",
    );

    uploadChatFile(container);

    expect(apiMock).toHaveBeenCalledTimes(1);
  });

  it("shows which profile will be used when importing into a new conversation", async () => {
    mockProfiles = [
      {
        id: "profile-secondary",
        username: "Secondary",
        avatar_url: null,
        is_default: false,
      },
      {
        id: "profile-default",
        username: "Default Profile",
        avatar_url: null,
        is_default: true,
      },
    ];
    apiMock.mockResolvedValueOnce([]);

    const { container } = renderSection();

    await screen.findByText("importNoConversations");

    const targetNotice = screen.getByText("importTarget: importNewConversation");
    expect(targetNotice).not.toHaveAttribute("role");
    const profileNotice = screen.getByText("importNewConversationProfile: Default Profile");
    expect(profileNotice).not.toHaveAttribute("role");
    expect(screen.getByRole("button", { name: "importSelectFile" }))
      .toHaveAccessibleDescription(
        "SillyTavern (.jsonl) importTarget: importNewConversation importNewConversationProfile: Default Profile",
      );
    expect(getFileInput(container)).toHaveAttribute(
      "aria-label",
      "importSelectFile - SillyTavern (.jsonl) - importTarget: importNewConversation - importNewConversationProfile: Default Profile",
    );
  });

  it("surfaces user profile load failure before new-conversation import", async () => {
    const user = userEvent.setup();
    const profileRetry = createDeferred<void>();
    mockProfiles = [];
    mockProfilesError = "profile service offline";
    refreshProfilesMock.mockReturnValueOnce(profileRetry.promise);
    apiMock.mockResolvedValueOnce([]);
    const { container } = renderSection();

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent("importNoConversations");
    });

    const targetNotice = screen.getByText("importTarget: importNewConversation");
    expect(targetNotice).not.toHaveAttribute("role");
    const uploadButton = screen.getByRole("button", { name: "importSelectFile" });
    expect(uploadButton).toBeDisabled();
    expect(uploadButton).toHaveAccessibleDescription(
      "SillyTavern (.jsonl) importTarget: importNewConversation profile service offline",
    );
    expect(uploadButton).toHaveAttribute(
      "title",
      "importSelectFile - SillyTavern (.jsonl) - importTarget: importNewConversation - profile service offline",
    );
    expect(getFileInput(container)).toBeDisabled();
    expect(getFileInput(container)).toHaveAttribute(
      "aria-label",
      "importSelectFile - SillyTavern (.jsonl) - importTarget: importNewConversation - profile service offline",
    );

    uploadChatFile(container);

    expect(apiMock).toHaveBeenCalledTimes(1);

    const alert = screen.getByRole("alert", { name: "loadFailed" });
    expect(alert).toHaveAccessibleDescription("profile service offline");
    expect(alert).toHaveTextContent("profile service offline");
    const retryButton = screen.getByRole("button", { name: "retryLoad" });
    await user.click(retryButton);

    expect(refreshProfilesMock).toHaveBeenCalledWith({ force: true });
    const retryingButton = screen.getByRole("button", { name: "retryingLoad" });
    expect(retryingButton).toBeDisabled();
    expect(retryingButton).toHaveTextContent("retryingLoad");
    expect(retryingButton).toHaveAttribute("title", "retryingLoad");
    expect(retryingButton).toHaveAttribute("aria-busy", "true");
    expect(retryingButton).toHaveAttribute("aria-live", "polite");
    expect(retryingButton).toHaveAttribute("aria-atomic", "true");
    expect(retryingButton.querySelector(".animate-spin")).toHaveAttribute("aria-hidden", "true");
    expect(screen.getByRole("alert", { name: "loadFailed" }))
      .toHaveAccessibleDescription("profile service offline");

    await act(async () => {
      profileRetry.resolve();
      await profileRetry.promise;
    });
  });

  it("allows existing-conversation import without user profiles", async () => {
    const user = userEvent.setup();
    mockProfiles = [];
    apiMock.mockImplementation((path: string, options?: RequestInit) => {
      if (path.startsWith("/v1/conversations?")) {
        return Promise.resolve([{ id: "conv-1", title: "Thread One" }]);
      }
      if (path === "/v1/conversations/conv-1/import?format=sillytavern" && options?.method === "POST") {
        return Promise.resolve({ imported_count: 1, skipped_count: 0 });
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    const { container } = renderSection();

    await user.click(await screen.findByRole("combobox", { name: "importTarget" }));
    await user.click(await screen.findByText("Thread One"));

    const targetNotice = screen.getByText("importTarget: Thread One");
    expect(targetNotice).not.toHaveAttribute("role");
    const uploadButton = screen.getByRole("button", { name: "importSelectFile" });
    expect(uploadButton).not.toBeDisabled();
    expect(uploadButton).toHaveAccessibleDescription("SillyTavern (.jsonl) importTarget: Thread One");
    expect(uploadButton).toHaveAttribute(
      "title",
      "importSelectFile - SillyTavern (.jsonl) - importTarget: Thread One",
    );
    expect(getFileInput(container)).not.toBeDisabled();
    expect(getFileInput(container)).toHaveAttribute(
      "aria-label",
      "importSelectFile - SillyTavern (.jsonl) - importTarget: Thread One",
    );

    uploadChatFile(container);

    await waitFor(() => {
      expect(apiMock).toHaveBeenCalledWith(
        "/v1/conversations/conv-1/import?format=sillytavern",
        expect.objectContaining({
          method: "POST",
          body: expect.any(FormData),
        }),
      );
    });
    await waitFor(() => {
      expect(screen.getByText("importSuccess").closest('[role="status"]')).toHaveAccessibleDescription(
        "importTarget: Thread One",
      );
    });
    expect(apiMock).not.toHaveBeenCalledWith(
      "/v1/conversations",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("surfaces the concrete import failure and keeps the upload action available", async () => {
    const user = userEvent.setup();
    apiMock.mockImplementation((path: string, options?: RequestInit) => {
      if (path.startsWith("/v1/conversations?")) {
        return Promise.resolve([]);
      }
      if (path === "/v1/conversations" && options?.method === "POST") {
        return Promise.resolve({ id: "conv-new" });
      }
      if (path === "/v1/conversations/conv-new/import?format=sillytavern") {
        return Promise.reject(new ApiError(422, "unsupported archive"));
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    const { container } = renderSection();

    await screen.findByText("importNoConversations");

    uploadChatFile(container);

    const alert = await screen.findByRole("alert", { name: "importFailed" });
    expect(alert).toHaveAccessibleDescription(
      "importFailed: unsupported archive importTarget: importNewConversation",
    );
    expect(alert).toHaveTextContent("importFailed: unsupported archive");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(alert).toHaveAttribute("aria-atomic", "true");
    expect(alert).toHaveClass(
      "rounded-md",
      "border",
      "border-destructive/30",
      "bg-destructive/10",
      "px-3",
      "py-2",
    );
    const uploadButton = screen.getByRole("button", { name: "importSelectFile" });
    expect(uploadButton).toHaveAttribute("title", "importSelectFile - SillyTavern (.jsonl)");
    expect(uploadButton).not.toBeDisabled();

    await user.click(screen.getByRole("combobox", { name: "importFormat" }));
    await user.click(await screen.findByText("LobeHub (.json)"));

    expect(screen.queryByRole("alert", { name: "importFailed" })).not.toBeInTheDocument();
  });

  it("describes the new-conversation target when conversation creation fails", async () => {
    apiMock.mockImplementation((path: string, options?: RequestInit) => {
      if (path.startsWith("/v1/conversations?")) {
        return Promise.resolve([]);
      }
      if (path === "/v1/conversations" && options?.method === "POST") {
        return Promise.reject(new ApiError(503, "conversation service offline"));
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    const { container } = renderSection();

    await screen.findByText("importNoConversations");

    uploadChatFile(container);

    const alert = await screen.findByRole("alert", { name: "importFailed" });
    expect(alert).toHaveAccessibleDescription(
      "importFailed: conversation service offline importTarget: importNewConversation",
    );
    expect(alert).toHaveTextContent("importFailed: conversation service offline");
    expect(screen.getByRole("button", { name: "importSelectFile" })).not.toBeDisabled();
    expect(
      apiMock.mock.calls.filter(([path]) =>
        String(path).includes("/import?format="),
      ),
    ).toHaveLength(0);
  });

  it("describes the selected target when an existing-conversation import fails", async () => {
    const user = userEvent.setup();
    mockProfiles = [];
    apiMock.mockImplementation((path: string, options?: RequestInit) => {
      if (path.startsWith("/v1/conversations?")) {
        return Promise.resolve([{ id: "conv-1", title: "Thread One" }]);
      }
      if (path === "/v1/conversations/conv-1/import?format=sillytavern" && options?.method === "POST") {
        return Promise.reject(new ApiError(422, "unsupported archive"));
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    const { container } = renderSection();

    await user.click(await screen.findByRole("combobox", { name: "importTarget" }));
    await user.click(await screen.findByText("Thread One"));

    uploadChatFile(container);

    const alert = await screen.findByRole("alert", { name: "importFailed" });
    expect(alert).toHaveAccessibleDescription(
      "importFailed: unsupported archive importTarget: Thread One",
    );
    expect(alert).toHaveTextContent("importFailed: unsupported archive");
    expect(alert.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });

  it("keeps the created conversation selected when a new-conversation import fails", async () => {
    let conversationListRequests = 0;
    const refreshConversations = createDeferred<Array<{ id: string; title: string }>>();
    apiMock.mockImplementation((path: string, options?: RequestInit) => {
      if (path.startsWith("/v1/conversations?")) {
        conversationListRequests += 1;
        return conversationListRequests === 1
          ? Promise.resolve([])
          : refreshConversations.promise;
      }
      if (path === "/v1/conversations" && options?.method === "POST") {
        return Promise.resolve({ id: "conv-new" });
      }
      if (path === "/v1/conversations/conv-new/import?format=sillytavern" && options?.method === "POST") {
        return Promise.reject(new ApiError(422, "unsupported archive"));
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    const { container } = renderSection();

    await screen.findByText("importNoConversations");

    uploadChatFile(container);

    const alert = await screen.findByRole("alert", { name: "importFailed" });
    expect(alert).toHaveAccessibleDescription(
      "importFailed: unsupported archive importTarget: importNewConversation",
    );
    await waitFor(() => {
      expect(
        apiMock.mock.calls.filter(([path]) => String(path).startsWith("/v1/conversations?")),
      ).toHaveLength(2);
    });

    await act(async () => {
      refreshConversations.resolve([{ id: "conv-new", title: "Draft Import" }]);
      await refreshConversations.promise;
    });

    expect(await screen.findByRole("combobox", { name: "importTarget" }))
      .toHaveTextContent("Draft Import");
    expect(alert).toHaveAccessibleDescription(
      "importFailed: unsupported archive importTarget: Draft Import",
    );

    uploadChatFile(container);

    await waitFor(() => {
      expect(
        apiMock.mock.calls.filter(([path]) =>
          path === "/v1/conversations/conv-new/import?format=sillytavern",
        ),
      ).toHaveLength(2);
    });
    expect(
      apiMock.mock.calls.filter(([path, options]) =>
        path === "/v1/conversations" && (options as RequestInit | undefined)?.method === "POST",
      ),
    ).toHaveLength(1);
  });

  it("keeps file picker requirements tied to the selected import format", async () => {
    const user = userEvent.setup();
    apiMock.mockResolvedValueOnce([]);

    const { container } = renderSection();

    await screen.findByText("importNoConversations");

    const uploadButton = screen.getByRole("button", { name: "importSelectFile" });
    const fileInput = getFileInput(container);
    expect(uploadButton).toHaveAccessibleDescription(
      "SillyTavern (.jsonl) importTarget: importNewConversation importNewConversationProfile: Default",
    );
    expect(uploadButton).toHaveAttribute(
      "title",
      "importSelectFile - SillyTavern (.jsonl) - importTarget: importNewConversation - importNewConversationProfile: Default",
    );
    expect(fileInput).toHaveAttribute("accept", ".jsonl");
    expect(fileInput).toHaveAttribute(
      "aria-label",
      "importSelectFile - SillyTavern (.jsonl) - importTarget: importNewConversation - importNewConversationProfile: Default",
    );

    await user.click(screen.getByRole("combobox", { name: "importFormat" }));
    await user.click(await screen.findByText("LobeHub (.json)"));

    expect(uploadButton).toHaveAccessibleDescription(
      "LobeHub (.json) importTarget: importNewConversation importNewConversationProfile: Default",
    );
    expect(uploadButton).toHaveAttribute(
      "title",
      "importSelectFile - LobeHub (.json) - importTarget: importNewConversation - importNewConversationProfile: Default",
    );
    expect(fileInput).toHaveAttribute("accept", ".json");
    expect(fileInput).toHaveAttribute(
      "aria-label",
      "importSelectFile - LobeHub (.json) - importTarget: importNewConversation - importNewConversationProfile: Default",
    );
  });

  it("clears the previous import result when the target conversation changes", async () => {
    const user = userEvent.setup();
    apiMock.mockImplementation((path: string, options?: RequestInit) => {
      if (path.startsWith("/v1/conversations?")) {
        return Promise.resolve([
          { id: "conv-1", title: "Thread One" },
          { id: "conv-2", title: "Thread Two" },
        ]);
      }
      if (path === "/v1/conversations/conv-1/import?format=sillytavern" && options?.method === "POST") {
        return Promise.resolve({ imported_count: 1, skipped_count: 0 });
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    const { container } = renderSection();

    await user.click(await screen.findByRole("combobox", { name: "importTarget" }));
    await user.click(await screen.findByText("Thread One"));

    uploadChatFile(container);

    await waitFor(() => {
      expect(screen.getByText("importSuccess").closest('[role="status"]'))
        .toHaveAttribute("role", "status");
    });

    await user.click(screen.getByRole("combobox", { name: "importTarget" }));
    await user.click(await screen.findByText("Thread Two"));

    expect(screen.queryByText("importSuccess")).not.toBeInTheDocument();
  });

  it("resets to new conversation when the selected target disappears after refresh", async () => {
    const user = userEvent.setup();
    let conversationListRequests = 0;
    apiMock.mockImplementation((path: string, options?: RequestInit) => {
      if (path.startsWith("/v1/conversations?")) {
        conversationListRequests += 1;
        return Promise.resolve(
          conversationListRequests === 1
            ? [{ id: "conv-1", title: "Thread One" }]
            : [{ id: "conv-2", title: "Thread Two" }],
        );
      }
      if (path === "/v1/conversations/conv-1/import?format=sillytavern" && options?.method === "POST") {
        return Promise.resolve({ imported_count: 1, skipped_count: 0 });
      }
      if (path === "/v1/conversations" && options?.method === "POST") {
        return Promise.resolve({ id: "conv-new" });
      }
      if (path === "/v1/conversations/conv-new/import?format=sillytavern" && options?.method === "POST") {
        return Promise.resolve({ imported_count: 1, skipped_count: 0 });
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    const { container } = renderSection();

    await user.click(await screen.findByRole("combobox", { name: "importTarget" }));
    await user.click(await screen.findByText("Thread One"));

    uploadChatFile(container);

    await waitFor(() => {
      expect(
        apiMock.mock.calls.filter(([path]) => String(path).startsWith("/v1/conversations?")),
      ).toHaveLength(2);
    });
    expect(await screen.findByRole("combobox", { name: "importTarget" }))
      .toHaveTextContent("importNewConversation");

    uploadChatFile(container);

    await waitFor(() => {
      expect(apiMock).toHaveBeenCalledWith("/v1/conversations", {
        method: "POST",
        body: JSON.stringify({
          character_id: "char-1",
          user_profile_id: "profile-1",
        }),
      });
    });
    expect(
      apiMock.mock.calls.filter(([path]) =>
        path === "/v1/conversations/conv-1/import?format=sillytavern",
      ),
    ).toHaveLength(1);
  });

  it("locks format, target, and file selection while an import is pending", async () => {
    const user = userEvent.setup();
    const pendingImport = createDeferred<{ imported_count: number; skipped_count: number }>();
    apiMock.mockImplementation((path: string, options?: RequestInit) => {
      if (path.startsWith("/v1/conversations?")) {
        return Promise.resolve([{ id: "conv-1", title: "Thread One" }]);
      }
      if (path === "/v1/conversations/conv-1/import?format=sillytavern" && options?.method === "POST") {
        return pendingImport.promise;
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    const { container } = renderSection();

    await user.click(await screen.findByRole("combobox", { name: "importTarget" }));
    await user.click(await screen.findByText("Thread One"));

    uploadChatFile(container);

    await waitFor(() => {
      expect(apiMock).toHaveBeenCalledWith(
        "/v1/conversations/conv-1/import?format=sillytavern",
        expect.objectContaining({
          method: "POST",
          body: expect.any(FormData),
        }),
      );
    });

    expect(screen.getByRole("combobox", { name: "importFormat" })).toBeDisabled();
    expect(screen.getByRole("combobox", { name: "importTarget" })).toBeDisabled();
    const importingButton = screen.getByRole("button", {
      name: "importUploading - SillyTavern (.jsonl) - importTarget: Thread One",
    });
    expect(importingButton).toBeDisabled();
    expect(importingButton).toHaveAttribute("aria-busy", "true");
    expect(importingButton).toHaveAttribute("aria-live", "polite");
    expect(importingButton).toHaveAttribute("aria-atomic", "true");
    expect(importingButton).toHaveAccessibleDescription("SillyTavern (.jsonl) importTarget: Thread One");
    expect(importingButton).toHaveAttribute(
      "title",
      "importUploading - SillyTavern (.jsonl) - importTarget: Thread One",
    );
    expect(importingButton.querySelector(".animate-spin")).toHaveAttribute("aria-hidden", "true");
    expect(getFileInput(container)).toBeDisabled();

    uploadChatFile(container);
    expect(
      apiMock.mock.calls.filter(([path]) =>
        path === "/v1/conversations/conv-1/import?format=sillytavern",
      ),
    ).toHaveLength(1);

    await act(async () => {
      pendingImport.resolve({ imported_count: 1, skipped_count: 0 });
      await pendingImport.promise;
    });

    expect(screen.getByRole("combobox", { name: "importFormat" })).not.toBeDisabled();
    expect(screen.getByRole("combobox", { name: "importTarget" })).not.toBeDisabled();
    expect(screen.getByRole("button", { name: "importSelectFile" })).not.toBeDisabled();
    expect(getFileInput(container)).not.toBeDisabled();
  });

  it("announces successful import and refreshes the conversation list", async () => {
    let conversationListRequests = 0;
    const refreshConversations = createDeferred<Array<{ id: string; title: string }>>();
    apiMock.mockImplementation((path: string, options?: RequestInit) => {
      if (path.startsWith("/v1/conversations?")) {
        conversationListRequests += 1;
        return conversationListRequests === 1
          ? Promise.resolve([])
          : refreshConversations.promise;
      }
      if (path === "/v1/conversations" && options?.method === "POST") {
        return Promise.resolve({ id: "conv-new" });
      }
      if (path === "/v1/conversations/conv-new/import?format=sillytavern") {
        return Promise.resolve({ imported_count: 2, skipped_count: 1 });
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    const { container } = renderSection();

    await screen.findByText("importNoConversations");

    uploadChatFile(container);

    await waitFor(() => {
      const successStatus = screen.getByText("importSuccess").closest('[role="status"]');
      expect(successStatus).toHaveAttribute("role", "status");
      expect(successStatus).toHaveAttribute("aria-live", "polite");
      expect(successStatus).toHaveAttribute("aria-atomic", "true");
      expect(successStatus).toHaveAccessibleDescription("importTarget: importNewConversation");
      expect(successStatus).toHaveClass(
        "rounded-md",
        "border",
        "border-green-500/30",
        "bg-green-500/10",
        "px-3",
        "py-2",
      );
      expect(successStatus.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
    });
    await waitFor(() => {
      expect(
        apiMock.mock.calls.filter((call) =>
          String(call[0]).startsWith("/v1/conversations?"),
        ),
      ).toHaveLength(2);
    });

    await act(async () => {
      refreshConversations.resolve([{ id: "conv-new", title: "Imported Thread" }]);
      await refreshConversations.promise;
    });

    expect(await screen.findByRole("combobox", { name: "importTarget" }))
      .toHaveTextContent("Imported Thread");
    expect(screen.getByText("importSuccess").closest('[role="status"]'))
      .toHaveAccessibleDescription("importTarget: Imported Thread");
  });
});
