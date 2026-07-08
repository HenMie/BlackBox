import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { CharacterDialog } from "@/components/character-dialog";
import type { Character } from "@/hooks/use-characters";

const apiMock = vi.hoisted(() => vi.fn());

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...actual,
    api: apiMock,
  };
});

vi.mock("@/components/avatar-uploader", () => ({
  AvatarUploader: ({ name }: { name: string }) => (
    <div data-testid="avatar-uploader">{name}</div>
  ),
}));

const memoryRecallConfig = {
  vector_max_distance: 0.85,
  characters_recall_k: 8,
  events_recall_k: 12,
  tasks_recall_k: 8,
  characters_keep_k: 4,
  events_keep_k: 7,
  tasks_keep_k: 4,
  chat_recall_k: 10,
  chat_keep_k: 5,
  chunk_context_enabled: true,
  chunk_context_keep_k: 4,
  recent_summary_skip_turns: 10,
  recent_summary_load_turns: 12,
  recent_summary_keep_k: 6,
};

const character: Character = {
  id: "char-1",
  name: "Alice",
  avatar_url: null,
  is_default: true,
  embedding_model: null,
  embedding_dim: 1536,
  memory_recall_enabled: true,
  memory_write_enabled: true,
  memory_recall_visible_in_chat: true,
  memory_write_visible_in_chat: true,
  prompt_template_id: null,
  diary_template_id: null,
  moment_template_id: null,
  chat_scheme_id: null,
  diary_scheme_id: null,
  moment_scheme_id: null,
  diary_enabled: false,
  diary_auto_rule: { time: "23:00" },
  moment_enabled: false,
  moment_auto_rule: {
    mode: "fixed_time",
    daily_max_posts: 1,
    fixed_time: { time: "20:00" },
    probability: { interval_minutes: 60, probability: 0.3 },
    random_window: { start_time: "09:00", end_time: "22:00", posts_per_day: 1 },
  },
  festivals_enabled: true,
  memory_recall_config: memoryRecallConfig,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((promiseResolve, promiseReject) => {
    resolve = promiseResolve;
    reject = promiseReject;
  });
  return { promise, resolve, reject };
}

describe("CharacterDialog", () => {
  beforeEach(() => {
    apiMock.mockReset();
  });

  it("offers an explicit cancel action for character creation", async () => {
    const user = userEvent.setup();
    const onOpenChange = vi.fn();

    render(
      <CharacterDialog
        open
        onOpenChange={onOpenChange}
        onSaved={vi.fn()}
      />,
    );

    const cancelButton = screen.getByRole("button", { name: "cancel" });
    expect(cancelButton).toHaveAttribute("title", "cancel");

    await user.click(cancelButton);

    expect(onOpenChange).toHaveBeenCalledWith(false);
    expect(apiMock).not.toHaveBeenCalled();
  });

  it("blocks duplicate creates and surfaces the concrete create failure", async () => {
    const user = userEvent.setup();
    const createRequest = createDeferred<Character>();
    apiMock.mockReturnValueOnce(createRequest.promise);
    const onOpenChange = vi.fn();

    render(
      <CharacterDialog
        open
        onOpenChange={onOpenChange}
        onSaved={vi.fn()}
      />,
    );

    await user.type(screen.getByLabelText("name"), "Alice");
    await user.click(screen.getByRole("button", { name: "create" }));

    const savingButton = screen.getByRole("button", { name: "saving" });
    expect(savingButton).toBeDisabled();
    expect(screen.getByRole("button", { name: "cancel" })).toBeDisabled();
    await user.click(savingButton);
    expect(apiMock).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("button", { name: "close" })).not.toBeInTheDocument();
    expect(onOpenChange).not.toHaveBeenCalledWith(false);

    createRequest.reject(new Error("name already exists"));

    await waitFor(() => {
      expect(
        screen.getByRole("alert", { name: "createFailed" }),
      ).toHaveAccessibleDescription("name already exists");
    });
  });

  it("keeps the edit dialog open and shows the concrete save failure", async () => {
    const user = userEvent.setup();
    const onOpenChange = vi.fn();
    apiMock.mockRejectedValueOnce(new Error("name is locked"));

    render(
      <CharacterDialog
        open
        character={character}
        onOpenChange={onOpenChange}
        onSaved={vi.fn()}
      />,
    );

    const nameInput = screen.getByLabelText("name");
    await user.clear(nameInput);
    await user.type(nameInput, "Alicia");
    await user.click(screen.getByRole("button", { name: "saveChanges" }));

    await waitFor(() => {
      expect(
        screen.getByRole("alert", { name: "saveFailed" }),
      ).toHaveAccessibleDescription("name is locked");
    });
    expect(onOpenChange).not.toHaveBeenCalledWith(false);
  });

  it("shows creation success and opens the first-conversation action", async () => {
    const user = userEvent.setup();
    const onOpenChange = vi.fn();
    const onSaved = vi.fn();
    const onCreateFirstConversation = vi.fn();
    apiMock.mockResolvedValueOnce({ ...character, id: "char-new" });

    render(
      <CharacterDialog
        open
        onOpenChange={onOpenChange}
        onSaved={onSaved}
        onCreateFirstConversation={onCreateFirstConversation}
      />,
    );

    await user.type(screen.getByLabelText("name"), "New friend");
    await user.click(screen.getByRole("button", { name: "create" }));

    expect(
      await screen.findByRole("status", { name: "createSuccess" }),
    ).toHaveTextContent("createSuccess");

    await user.click(screen.getByRole("button", { name: "createFirstConversation" }));

    expect(onSaved).toHaveBeenCalledTimes(1);
    expect(onOpenChange).toHaveBeenCalledWith(false);
    expect(onCreateFirstConversation).toHaveBeenCalledWith("char-new");
  });
});
