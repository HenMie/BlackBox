import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ApiError } from "@/lib/api";
import { ChatImportSection } from "@/components/chat-import-section";

const apiMock = vi.hoisted(() => vi.fn());

let mockProfiles: Array<{
  id: string;
  username: string;
  avatar_url: string | null;
  is_default?: boolean;
}> = [];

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
    loading: false,
    refresh: vi.fn(),
  }),
}));

function renderSection() {
  return render(<ChatImportSection characterId="char-1" />);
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

describe("ChatImportSection", () => {
  beforeEach(() => {
    apiMock.mockReset();
    mockProfiles = [
      {
        id: "profile-1",
        username: "Default",
        avatar_url: null,
        is_default: true,
      },
    ];
  });

  it("shows a concrete conversation load failure and lets the user retry", async () => {
    const user = userEvent.setup();
    apiMock
      .mockRejectedValueOnce(new ApiError(503, "conversation index offline"))
      .mockResolvedValueOnce([{ id: "conv-1", title: "Thread One" }]);

    renderSection();

    expect(screen.getByRole("combobox", { name: "importFormat" })).toBeInTheDocument();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "conversation index offline",
    );

    await user.click(screen.getByRole("button", { name: "retryLoad" }));

    await waitFor(() => {
      expect(apiMock).toHaveBeenCalledTimes(2);
    });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "importTarget" })).toBeInTheDocument();
  });

  it("blocks new-conversation import when no user profile is available", async () => {
    mockProfiles = [];
    apiMock.mockResolvedValueOnce([]);
    const { container } = renderSection();

    await screen.findByText("importNoConversations");

    uploadChatFile(container);

    expect(await screen.findByRole("alert")).toHaveTextContent("noProfiles");
    expect(apiMock).toHaveBeenCalledTimes(1);
  });

  it("surfaces the concrete import failure and keeps the upload action available", async () => {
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

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "importFailed: unsupported archive",
    );
    expect(
      screen.getByRole("button", { name: "importSelectFile" }),
    ).not.toBeDisabled();
  });

  it("announces successful import and refreshes the conversation list", async () => {
    apiMock.mockImplementation((path: string, options?: RequestInit) => {
      if (path.startsWith("/v1/conversations?")) {
        return Promise.resolve([]);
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
      expect(screen.getByText("importSuccess")).toHaveAttribute("role", "status");
    });
    await waitFor(() => {
      expect(
        apiMock.mock.calls.filter((call) =>
          String(call[0]).startsWith("/v1/conversations?"),
        ),
      ).toHaveLength(2);
    });
  });
});
