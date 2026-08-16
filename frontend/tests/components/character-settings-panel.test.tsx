import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, waitFor, act } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { CharacterSettingsPanel } from "@/components/character-settings-panel";
import type { Character } from "@/hooks/use-characters";

// Mock next-intl
vi.mock("next-intl", () => ({
  useTranslations: (ns: string) => (key: string) => `${ns}.${key}`,
}));

// Mock next/navigation
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

// Mock prompt-management-dialog (complex dependency)
vi.mock("@/components/prompt-management-dialog", () => ({
  PromptManagementDialog: () => null,
}));

// Mock conversation-management-card
vi.mock("@/components/conversation-management-card", () => ({
  ConversationManagementCard: ({
    onBusyChange,
  }: {
    onBusyChange?: (busy: boolean) => void;
  }) => (
    <div data-testid="conv-mgmt">
      <button type="button" onClick={() => onBusyChange?.(true)}>
        mock conversation action start
      </button>
      <button type="button" onClick={() => onBusyChange?.(false)}>
        mock conversation action finish
      </button>
    </div>
  ),
}));

// Mock chat-import-section
vi.mock("@/components/chat-import-section", () => ({
  ChatImportSection: ({
    onImportingChange,
  }: {
    onImportingChange?: (importing: boolean) => void;
  }) => (
    <div data-testid="chat-import">
      <button type="button" onClick={() => onImportingChange?.(true)}>
        mock import start
      </button>
      <button type="button" onClick={() => onImportingChange?.(false)}>
        mock import finish
      </button>
    </div>
  ),
}));

// Mock avatar-uploader
vi.mock("@/components/avatar-uploader", () => ({
  AvatarUploader: ({ name }: { name: string }) => (
    <div data-testid="avatar-uploader">{name}</div>
  ),
}));

// Mock use-prompt-schemes
vi.mock("@/hooks/use-prompt-schemes", () => ({
  usePromptSchemes: () => ({ schemes: [], loading: false }),
}));

// Mock UI sheet (Radix portal complexity)
vi.mock("@/components/ui/sheet", () => ({
  Sheet: ({ children, open }: { children: React.ReactNode; open: boolean }) =>
    open ? <div data-testid="sheet">{children}</div> : null,
  SheetContent: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  SheetHeader: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  SheetTitle: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

// ── Mock data ───────────────────────────────────────────────

const mockMemoryRecallConfig = {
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

const mockCharacter: Character = {
  id: "char-test-1",
  name: "Test Character",
  avatar_url: null,
  is_default: false,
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
  memory_recall_config: mockMemoryRecallConfig,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

// ── Mock API ────────────────────────────────────────────────

const mockApi = vi.fn();

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...actual,
    api: (...args: unknown[]) => mockApi(...args),
  };
});

async function findLoadedNameInput() {
  const input = await screen.findByRole("textbox", { name: "common.name" });
  expect(input).toHaveValue("Test Character");
  return input;
}

function characterWithAutoFeatures(): Character {
  return {
    ...mockCharacter,
    diary_enabled: true,
    moment_enabled: true,
  };
}

function characterWithIdentity(id: string, name: string): Character {
  return {
    ...mockCharacter,
    id,
    name,
  };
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

// ── Tests ───────────────────────────────────────────────────

describe("CharacterSettingsPanel", () => {
  const onClose = vi.fn();
  const onSaved = vi.fn();

  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    mockApi.mockReset();
    mockApi.mockResolvedValue(mockCharacter);
    onClose.mockClear();
    onSaved.mockClear();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("renders loading skeleton initially, then character name after fetch", async () => {
    vi.useRealTimers();
    render(
      <CharacterSettingsPanel
        characterId="char-test-1"
        onClose={onClose}
        onSaved={onSaved}
      />
    );

    // Loading state first
    expect(mockApi).toHaveBeenCalledWith("/v1/characters/char-test-1");

    // After fetch resolves, name appears
    await findLoadedNameInput();
  });

  it("shows a concrete load failure and lets the user retry", async () => {
    vi.useRealTimers();
    mockApi
      .mockRejectedValueOnce(new Error("settings API offline"))
      .mockResolvedValueOnce(mockCharacter);
    const user = userEvent.setup();

    render(
      <CharacterSettingsPanel
        characterId="char-test-1"
        onClose={onClose}
      />
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "settings API offline",
    );

    await user.click(screen.getByRole("button", { name: "character.retryLoad" }));

    await findLoadedNameInput();
  });

  it("ignores stale character loads after switching characters", async () => {
    vi.useRealTimers();
    const firstLoad = createDeferred<Character>();
    const secondLoad = createDeferred<Character>();
    mockApi
      .mockReturnValueOnce(firstLoad.promise)
      .mockReturnValueOnce(secondLoad.promise);

    const { rerender } = render(
      <CharacterSettingsPanel
        characterId="char-old"
        onClose={onClose}
      />
    );

    await waitFor(() => {
      expect(mockApi).toHaveBeenCalledWith("/v1/characters/char-old");
    });

    rerender(
      <CharacterSettingsPanel
        characterId="char-new"
        onClose={onClose}
      />
    );

    await waitFor(() => {
      expect(mockApi).toHaveBeenCalledWith("/v1/characters/char-new");
    });

    await act(async () => {
      secondLoad.resolve(characterWithIdentity("char-new", "New Character"));
      await secondLoad.promise;
    });

    expect(screen.getByRole("textbox", { name: "common.name" })).toHaveValue(
      "New Character",
    );

    await act(async () => {
      firstLoad.resolve(characterWithIdentity("char-old", "Old Character"));
      await firstLoad.promise;
    });

    expect(screen.getByRole("textbox", { name: "common.name" })).toHaveValue(
      "New Character",
    );
    expect(screen.queryByDisplayValue("Old Character")).not.toBeInTheDocument();
  });

  it("calls onClose when close button is clicked", async () => {
    vi.useRealTimers();
    render(
      <CharacterSettingsPanel
        characterId="char-test-1"
        onClose={onClose}
      />
    );

    await findLoadedNameInput();

    const closeBtn = screen.getByLabelText("chat.closeSettings");
    expect(closeBtn).toHaveAttribute("title", "chat.closeSettings");
    await userEvent.click(closeBtn);
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("calls onClose when Escape key is pressed", async () => {
    vi.useRealTimers();
    render(
      <CharacterSettingsPanel
        characterId="char-test-1"
        onClose={onClose}
      />
    );

    await findLoadedNameInput();

    await userEvent.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("keeps the chat import dialog open while an import is pending", async () => {
    vi.useRealTimers();
    const user = userEvent.setup();

    render(
      <CharacterSettingsPanel
        characterId="char-test-1"
        onClose={onClose}
      />
    );

    await findLoadedNameInput();

    await user.click(screen.getByRole("button", { name: "chat.chatImport" }));
    expect(screen.getByTestId("chat-import")).toBeInTheDocument();
    expect(screen.getByRole("dialog", { name: "chat.chatImport" }))
      .toHaveAccessibleDescription("character.chatImportDesc");
    expect(screen.getByRole("button", { name: "common.close" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "mock import start" }));

    expect(screen.queryByRole("button", { name: "common.close" })).not.toBeInTheDocument();

    await user.keyboard("{Escape}");
    expect(screen.getByTestId("chat-import")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "mock import finish" }));
    await user.keyboard("{Escape}");

    await waitFor(() => {
      expect(screen.queryByTestId("chat-import")).not.toBeInTheDocument();
    });
    expect(onClose).not.toHaveBeenCalled();
  });

  it("keeps the conversation management dialog open while a child action is pending", async () => {
    vi.useRealTimers();
    const user = userEvent.setup();

    render(
      <CharacterSettingsPanel
        characterId="char-test-1"
        onClose={onClose}
      />
    );

    await findLoadedNameInput();

    await user.click(screen.getByRole("button", { name: "chat.conversationManagement" }));
    expect(screen.getByTestId("conv-mgmt")).toBeInTheDocument();
    expect(screen.getByRole("dialog", { name: "chat.conversationManagement" }))
      .toHaveAccessibleDescription("chat.conversationManagementDesc");
    expect(screen.getByRole("button", { name: "common.close" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "mock conversation action start" }));

    expect(screen.queryByRole("button", { name: "common.close" })).not.toBeInTheDocument();

    await user.keyboard("{Escape}");
    expect(screen.getByTestId("conv-mgmt")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "mock conversation action finish" }));
    await user.keyboard("{Escape}");

    await waitFor(() => {
      expect(screen.queryByTestId("conv-mgmt")).not.toBeInTheDocument();
    });
    expect(onClose).not.toHaveBeenCalled();
  });

  it("triggers auto-save after 600ms debounce when a switch is toggled", async () => {
    const user = userEvent.setup({
      advanceTimers: vi.advanceTimersByTime,
    });

    render(
      <CharacterSettingsPanel
        characterId="char-test-1"
        onClose={onClose}
        onSaved={onSaved}
      />
    );

    // Wait for initial fetch
    await findLoadedNameInput();

    // Count PATCH calls before toggle
    const patchCallsBefore = mockApi.mock.calls.filter(
      (call) => typeof call[1] === "object" && call[1]?.method === "PATCH"
    ).length;

    await user.click(screen.getByRole("switch", { name: "character.memoryRecall" }));

    // Advance timer past debounce
    act(() => {
      vi.advanceTimersByTime(700);
    });

    // Now the save should have been triggered (at least one new PATCH call)
    await waitFor(() => {
      const patchCallsAfter = mockApi.mock.calls.filter(
        (call) => typeof call[1] === "object" && call[1]?.method === "PATCH"
      ).length;
      expect(patchCallsAfter).toBeGreaterThan(patchCallsBefore);
    });
  });

  it("surfaces the concrete auto-save failure message", async () => {
    const user = userEvent.setup({
      advanceTimers: vi.advanceTimersByTime,
    });
    mockApi
      .mockResolvedValueOnce(mockCharacter)
      .mockRejectedValueOnce(new Error("memory toggle locked"));

    render(
      <CharacterSettingsPanel
        characterId="char-test-1"
        onClose={onClose}
        onSaved={onSaved}
      />
    );

    await findLoadedNameInput();

    await user.click(screen.getByRole("switch", { name: "character.memoryRecall" }));
    act(() => {
      vi.advanceTimersByTime(700);
    });

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("memory toggle locked");
    });
    expect(onSaved).not.toHaveBeenCalled();
  });

  it("ignores stale auto-save failures after switching characters", async () => {
    const user = userEvent.setup({
      advanceTimers: vi.advanceTimersByTime,
    });
    const pendingSave = createDeferred<unknown>();
    mockApi
      .mockResolvedValueOnce(characterWithIdentity("char-old", "Old Character"))
      .mockReturnValueOnce(pendingSave.promise)
      .mockResolvedValueOnce(characterWithIdentity("char-new", "New Character"));

    const { rerender } = render(
      <CharacterSettingsPanel
        characterId="char-old"
        onClose={onClose}
        onSaved={onSaved}
      />
    );

    expect(
      await screen.findByRole("textbox", { name: "common.name" }),
    ).toHaveValue("Old Character");

    await user.click(screen.getByRole("switch", { name: "character.memoryRecall" }));
    act(() => {
      vi.advanceTimersByTime(700);
    });

    await waitFor(() => {
      expect(mockApi).toHaveBeenCalledWith("/v1/characters/char-old/memory-toggles", {
        method: "PATCH",
        body: JSON.stringify({ memory_recall_enabled: false }),
      });
    });

    rerender(
      <CharacterSettingsPanel
        characterId="char-new"
        onClose={onClose}
        onSaved={onSaved}
      />
    );

    expect(
      await screen.findByRole("textbox", { name: "common.name" }),
    ).toHaveValue("New Character");

    await act(async () => {
      pendingSave.reject(new Error("old memory save failed"));
      try {
        await pendingSave.promise;
      } catch {
        // Expected rejection; the stale save must not own the visible message.
      }
    });

    expect(screen.getByRole("textbox", { name: "common.name" })).toHaveValue(
      "New Character",
    );
    expect(screen.queryByText("old memory save failed")).not.toBeInTheDocument();
    expect(onSaved).not.toHaveBeenCalled();
  });

  it("renders prompt scheme entry and switch sections", async () => {
    vi.useRealTimers();
    render(
      <CharacterSettingsPanel
        characterId="char-test-1"
        onClose={onClose}
      />
    );

    await findLoadedNameInput();

    expect(screen.getByText("character.memorySettings")).toBeInTheDocument();
    expect(screen.getByText("character.featureSettings")).toBeInTheDocument();
    expect(screen.getByText("character.promptScheme")).toBeInTheDocument();
    expect(screen.getByRole("switch", { name: "character.memoryRecall" })).toBeInTheDocument();
    expect(screen.getByRole("switch", { name: "character.memoryWrite" })).toBeInTheDocument();
    expect(
      screen.getByRole("switch", { name: "character.memoryRecallVisibleInChat" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("switch", { name: "character.memoryWriteVisibleInChat" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("switch", { name: "character.diaryEnabled" })).toBeInTheDocument();
    expect(screen.getByRole("switch", { name: "character.momentEnabled" })).toBeInTheDocument();
  });

  it("names diary and moment auto-rule controls across modes", async () => {
    const user = userEvent.setup({
      advanceTimers: vi.advanceTimersByTime,
    });
    mockApi.mockResolvedValueOnce(characterWithAutoFeatures());

    render(
      <CharacterSettingsPanel
        characterId="char-test-1"
        onClose={onClose}
      />
    );

    await findLoadedNameInput();

    expect(screen.getByLabelText("character.diaryFixedTime")).toHaveValue("23:00");

    const modeSelect = screen.getByRole("combobox", {
      name: "character.momentAutoRuleMode",
    });
    expect(modeSelect).toHaveValue("fixed_time");
    expect(
      screen.getByRole("spinbutton", { name: "character.momentDailyMaxPosts" }),
    ).toHaveValue(1);
    expect(screen.getByLabelText("character.momentFixedTime")).toHaveValue("20:00");

    await user.selectOptions(modeSelect, "probability");
    expect(
      screen.getByRole("spinbutton", { name: "character.momentProbabilityInterval" }),
    ).toHaveValue(60);
    expect(
      screen.getByRole("spinbutton", { name: "character.momentProbabilityValue" }),
    ).toHaveValue(0.3);

    await user.selectOptions(modeSelect, "random_window");
    expect(screen.getByLabelText("character.momentRandomStart")).toHaveValue("09:00");
    expect(screen.getByLabelText("character.momentRandomEnd")).toHaveValue("22:00");
    expect(
      screen.getByRole("spinbutton", { name: "character.momentRandomPostsPerDay" }),
    ).toHaveValue(1);
  });
});
