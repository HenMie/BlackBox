import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { SchemeModelWarning } from "@/components/chat/scheme-model-warning";
import type { Character } from "@/hooks/use-characters";
import type { PromptScheme } from "@/hooks/use-prompt-schemes";
import type { PromptTemplate } from "@/hooks/use-prompts";
import type { ModelProfile } from "@/hooks/use-providers";

let mockSchemes: PromptScheme[] = [];
let mockTemplates: PromptTemplate[] = [];
let mockProfiles: ModelProfile[] = [];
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

vi.mock("@/hooks/use-prompt-schemes", () => ({
  usePromptSchemes: () => ({ schemes: mockSchemes, loading: false, refresh: vi.fn() }),
}));

vi.mock("@/hooks/use-prompts", () => ({
  useTemplates: () => ({ templates: mockTemplates, loading: false, refresh: vi.fn() }),
}));

vi.mock("@/hooks/use-providers", () => ({
  useModelProfiles: () => ({ profiles: mockProfiles, loading: false, refresh: vi.fn() }),
}));

function buildCharacter(overrides: Partial<Character> = {}): Character {
  return {
    id: "char-1",
    name: "Test Character",
    avatar_url: null,
    is_default: false,
    embedding_model: null,
    embedding_dim: 4096,
    memory_recall_enabled: true,
    memory_write_enabled: true,
    memory_recall_visible_in_chat: true,
    memory_write_visible_in_chat: true,
    prompt_template_id: null,
    diary_template_id: null,
    moment_template_id: null,
    chat_scheme_id: "scheme-chat",
    diary_scheme_id: "scheme-diary",
    moment_scheme_id: "scheme-moment",
    diary_enabled: true,
    diary_auto_rule: { time: "23:00" },
    moment_enabled: true,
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
    ...overrides,
  };
}

function buildScheme(id: string, scope: "chat" | "diary" | "moment", modelPresetId: string | null): PromptScheme {
  return {
    id,
    user_id: "user-1",
    name: `${scope}-scheme`,
    scope,
    template_id: null,
    model_preset_id: modelPresetId,
    temperature: 0.7,
    top_p: 1,
    max_tokens: 4096,
    reasoning_effort: null,
    enable_thinking: false,
    is_default: false,
    bound_character_count: 0,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
}

describe("SchemeModelWarning", () => {
  beforeEach(() => {
    mockSchemes = [
      buildScheme("scheme-chat", "chat", null),
      buildScheme("scheme-diary", "diary", null),
      buildScheme("scheme-moment", "moment", null),
    ];
    mockTemplates = [];
    mockProfiles = [];
  });

  it("shows warning when bound schemes and templates are missing model and no global fallback", () => {
    const { container } = render(<SchemeModelWarning character={buildCharacter()} />);

    expect(screen.getByRole("alert", { name: "schemeWarningTitle" })).toBeInTheDocument();
    expect(screen.getByText("schemeWarningTitle")).toBeInTheDocument();
    expect(screen.getByText("schemeWarningAction")).toBeInTheDocument();
    expect(container.firstChild).toHaveClass("bg-paper/86");
  });

  it("calls onOpenSettings with character id when action is clicked", async () => {
    const user = userEvent.setup();
    const onOpenSettings = vi.fn();

    render(
      <SchemeModelWarning
        character={buildCharacter()}
        onOpenSettings={onOpenSettings}
      />
    );

    const action = screen.getByRole("button", { name: "schemeWarningAction" });
    expect(action).toHaveAttribute("type", "button");
    expect(action).toHaveAttribute("title", "schemeWarningAction");
    await user.click(action);
    expect(onOpenSettings).toHaveBeenCalledWith("char-1");
  });

  it("hides warning when main_chat global model profile exists", () => {
    mockProfiles = [
      {
        id: "profile-main",
        task_type: "main_chat",
        provider: "openai",
        model: "gpt-4o-mini",
        config: null,
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ];

    render(<SchemeModelWarning character={buildCharacter()} />);

    expect(screen.queryByText("schemeWarningTitle")).not.toBeInTheDocument();
  });

  it("hides warning when scheme itself already has model preset", () => {
    mockSchemes = [
      buildScheme("scheme-chat", "chat", "preset-chat"),
      buildScheme("scheme-diary", "diary", "preset-diary"),
      buildScheme("scheme-moment", "moment", "preset-moment"),
    ];

    render(<SchemeModelWarning character={buildCharacter()} />);

    expect(screen.queryByText("schemeWarningTitle")).not.toBeInTheDocument();
  });
});
