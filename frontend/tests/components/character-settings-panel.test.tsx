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
  ConversationManagementCard: () => <div data-testid="conv-mgmt" />,
}));

// Mock chat-import-section
vi.mock("@/components/chat-import-section", () => ({
  ChatImportSection: () => <div data-testid="chat-import" />,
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

const mockCharacter: Character = {
  id: "char-test-1",
  name: "Test Character",
  avatar_url: null,
  persona: "A helpful assistant",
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
  moment_enabled: false,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

// ── Mock API ────────────────────────────────────────────────

const mockApi = vi.fn();

vi.mock("@/lib/api", () => ({
  api: (...args: unknown[]) => mockApi(...args),
}));

// ── Tests ───────────────────────────────────────────────────

describe("CharacterSettingsPanel", () => {
  const onClose = vi.fn();
  const onSaved = vi.fn();

  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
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
    await waitFor(() => {
      expect(screen.getByDisplayValue("Test Character")).toBeInTheDocument();
    });
  });

  it("shows error state when character is not found", async () => {
    vi.useRealTimers();
    mockApi.mockRejectedValueOnce(new Error("Not found"));

    render(
      <CharacterSettingsPanel
        characterId="char-missing"
        onClose={onClose}
      />
    );

    await waitFor(() => {
      expect(screen.getByText("character.notFound")).toBeInTheDocument();
    });
  });

  it("calls onClose when close button is clicked", async () => {
    vi.useRealTimers();
    render(
      <CharacterSettingsPanel
        characterId="char-test-1"
        onClose={onClose}
      />
    );

    await waitFor(() => {
      expect(screen.getByDisplayValue("Test Character")).toBeInTheDocument();
    });

    const closeBtn = screen.getByLabelText("chat.closeSettings");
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

    await waitFor(() => {
      expect(screen.getByDisplayValue("Test Character")).toBeInTheDocument();
    });

    await userEvent.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("triggers auto-save after 600ms debounce when a switch is toggled", async () => {
    render(
      <CharacterSettingsPanel
        characterId="char-test-1"
        onClose={onClose}
        onSaved={onSaved}
      />
    );

    // Wait for initial fetch
    await waitFor(() => {
      expect(screen.getByDisplayValue("Test Character")).toBeInTheDocument();
    });

    // Count PATCH calls before toggle
    const patchCallsBefore = mockApi.mock.calls.filter(
      (call) => typeof call[1] === "object" && call[1]?.method === "PATCH"
    ).length;

    // Find memory recall switch (first switch in the panel)
    const switches = screen.getAllByRole("switch");
    expect(switches.length).toBeGreaterThanOrEqual(4);

    // Toggle the first switch (memory recall)
    await act(async () => {
      await userEvent.click(switches[0]);
    });

    // Advance timer past debounce
    await act(async () => {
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

  it("renders full settings link with correct href", async () => {
    vi.useRealTimers();
    render(
      <CharacterSettingsPanel
        characterId="char-test-1"
        onClose={onClose}
      />
    );

    await waitFor(() => {
      expect(screen.getByDisplayValue("Test Character")).toBeInTheDocument();
    });

    const link = screen.getByText("chat.fullSettings");
    expect(link.closest("a")).toHaveAttribute(
      "href",
      "/settings/characters/char-test-1"
    );
  });

  it("renders section labels for memory and feature settings", async () => {
    vi.useRealTimers();
    render(
      <CharacterSettingsPanel
        characterId="char-test-1"
        onClose={onClose}
      />
    );

    await waitFor(() => {
      expect(screen.getByDisplayValue("Test Character")).toBeInTheDocument();
    });

    expect(screen.getByText("character.memorySettings")).toBeInTheDocument();
    expect(screen.getByText("character.featureSettings")).toBeInTheDocument();
    expect(screen.getByText("chat.advancedSettings")).toBeInTheDocument();
  });
});
