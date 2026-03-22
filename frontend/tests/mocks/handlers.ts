import { http, HttpResponse } from "msw";

const API = "/api";

// ---------- Shared mock data ----------

export const mockCharacter = {
  id: "00000000-0000-0000-0000-000000000002",
  user_id: "00000000-0000-0000-0000-000000000001",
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
  chat_scheme_id: null,
  diary_scheme_id: null,
  moment_scheme_id: null,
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
  memory_recall_config: {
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
  },
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

export const mockConversation = {
  id: "00000000-0000-0000-0000-000000000003",
  character_id: mockCharacter.id,
  title: "Test Conversation",
  status: "active",
  user_profile_id: "00000000-0000-0000-0000-000000000020",
  user_profile_name: "TestUser",
  message_count: 0,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

export const mockMessage = {
  id: "00000000-0000-0000-0000-000000000004",
  conversation_id: mockConversation.id,
  parent_id: null,
  regen_group_id: null,
  role: "user",
  content: "Hello world",
  is_active: true,
  is_deleted: false,
  metadata: null,
  media: [],
  created_at: "2026-01-01T00:00:00Z",
};

export const mockCredential = {
  id: "00000000-0000-0000-0000-000000000010",
  provider: "openai",
  key_hint: "sk-...abc",
  is_valid: true,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

export const mockDiaryEntry = {
  id: "00000000-0000-0000-0000-000000000020",
  user_id: "00000000-0000-0000-0000-000000000001",
  character_id: mockCharacter.id,
  entry_date: "2026-01-15",
  content: "Today was a good day.",
  scope: "chat",
  created_at: "2026-01-15T02:00:00Z",
};

export const mockMoment = {
  id: "00000000-0000-0000-0000-000000000030",
  user_id: "00000000-0000-0000-0000-000000000001",
  character_id: mockCharacter.id,
  content: "Just had an interesting conversation!",
  trigger_type: "random",
  published_at: "2026-01-15T10:00:00Z",
  media: [],
  interactions: [],
  like_count: 3,
  comment_count: 1,
  user_liked: false,
};

export const mockUserProfile = {
  id: "00000000-0000-0000-0000-000000000020",
  user_id: "00000000-0000-0000-0000-000000000001",
  username: "TestUser",
  avatar_url: null,
  persona: null,
  signature: null,
  birthday: null,
  is_default: true,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

export const mockMediaAsset = {
  id: "00000000-0000-0000-0000-000000000040",
  filename: "photo.jpg",
  mime_type: "image/jpeg",
  file_size: 102400,
  checksum: "abc123",
  width: 800,
  height: 600,
  created_at: "2026-01-01T00:00:00Z",
};

// ---------- Handlers ----------

export const handlers = [
  // Auth
  http.post(`${API}/v1/auth/login`, () =>
    HttpResponse.json({
      access_token: "mock-access-token",
      refresh_token: "mock-refresh-token",
      user: { id: "00000000-0000-0000-0000-000000000001", email: "test@example.com", username: "test-user" },
    })
  ),
  http.post(`${API}/v1/auth/register`, () =>
    HttpResponse.json({
      access_token: "mock-access-token",
      refresh_token: "mock-refresh-token",
      user: { id: "00000000-0000-0000-0000-000000000001", email: "test@example.com", username: "test-user" },
    })
  ),
  http.get(`${API}/v1/auth/register-status`, () =>
    HttpResponse.json({
      allow_public_registration: true,
    })
  ),
  http.post(`${API}/v1/auth/refresh`, () =>
    HttpResponse.json({
      access_token: "mock-new-access-token",
      refresh_token: "mock-new-refresh-token",
    })
  ),
  http.get(`${API}/v1/admin/system-settings`, () =>
    HttpResponse.json({
      allow_public_registration: true,
      created_at: "2026-03-01T00:00:00Z",
      updated_at: "2026-03-01T00:00:00Z",
    })
  ),
  http.patch(`${API}/v1/admin/system-settings`, async ({ request }) => {
    const body = await request.json() as { allow_public_registration?: boolean };
    return HttpResponse.json({
      allow_public_registration: body.allow_public_registration ?? true,
      created_at: "2026-03-01T00:00:00Z",
      updated_at: "2026-03-01T00:00:00Z",
    });
  }),
  http.post(`${API}/v1/error-reports`, () =>
    HttpResponse.json({ ok: true }, { status: 201 })
  ),

  // Characters
  http.get(`${API}/v1/characters`, () =>
    HttpResponse.json([mockCharacter])
  ),
  http.post(`${API}/v1/characters`, () =>
    HttpResponse.json(mockCharacter, { status: 201 })
  ),

  // Conversations
  http.get(`${API}/v1/conversations`, () =>
    HttpResponse.json([mockConversation])
  ),
  http.post(`${API}/v1/conversations`, () =>
    HttpResponse.json(mockConversation, { status: 201 })
  ),
  http.get(`${API}/v1/conversations/:id/messages`, () =>
    HttpResponse.json([mockMessage])
  ),

  // Memory
  http.get(`${API}/v1/memory/:table/:characterId`, () =>
    HttpResponse.json({
      items: [{ id: "mem-1", content: { key: "val" }, version: 1 }],
      total: 1,
      limit: 9999,
      offset: 0,
    })
  ),
  http.get(`${API}/v1/memory/rebuild/:characterId/active`, () =>
    HttpResponse.json(null)
  ),

  http.get(`${API}/v1/memory/table-schemes`, () =>
    HttpResponse.json([
      {
        id: "table-scheme-1",
        user_id: "00000000-0000-0000-0000-000000000001",
        name: "Default Table Scheme",
        description: null,
        is_system: true,
        tables: {
          world_anchor: {
            display_name: "World",
            description: "World state",
            single_row: true,
            columns: [
              { key: "location", name: "Location", description: "", examples: [] },
            ],
            rules: { init: "", insert: "", update: "", delete: "" },
            checks: "",
          },
        },
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ])
  ),

  // Media
  http.get(`${API}/v1/media`, () => HttpResponse.json([mockMediaAsset])),
  http.post(`${API}/v1/media/upload`, () =>
    HttpResponse.json(mockMediaAsset, { status: 201 })
  ),
  http.delete(`${API}/v1/media/:id`, () => new HttpResponse(null, { status: 204 })),

  // Stickers
  http.get(`${API}/v1/stickers/packs`, () => HttpResponse.json([])),
  http.get(`${API}/v1/stickers/search`, () => HttpResponse.json([])),
  http.post(`${API}/v1/stickers/auto-tag`, () =>
    HttpResponse.json({ tags: ["happy", "cat", "cute", "waving"] })
  ),

  // Providers
  http.get(`${API}/v1/providers/credentials`, () =>
    HttpResponse.json([mockCredential])
  ),

  // Model config
  http.get(`${API}/v1/settings/models`, () => HttpResponse.json([])),

  // Prompts
  http.get(`${API}/v1/prompts/templates`, () => HttpResponse.json([])),
  http.get(`${API}/v1/prompts/variables`, () =>
    HttpResponse.json({
      namespaces: [
        {
          namespace: "system",
          description_key: "variables.ns.system",
          variables: [
            { key: "date", full_key: "system.date", description_key: "variables.system.date", scopes: ["chat", "diary", "moment"], parameters: null },
            { key: "character_name", full_key: "system.character_name", description_key: "variables.system.characterName", scopes: ["chat", "diary", "moment"], parameters: null },
          ],
        },
      ],
    })
  ),

  // Diary
  http.get(`${API}/v1/diary`, ({ request }) => {
    const url = new URL(request.url);
    const date = url.searchParams.get("date");
    if (date === "2026-01-15") return HttpResponse.json(mockDiaryEntry);
    return new HttpResponse(null, { status: 404 });
  }),
  http.get(`${API}/v1/diary/dates`, () =>
    HttpResponse.json({ dates: ["2026-01-15", "2026-01-20"] })
  ),

  // Moments
  http.get(`${API}/v1/moments/feed`, () =>
    HttpResponse.json({
      moments: [mockMoment],
      next_cursor: null,
    })
  ),
  http.post(`${API}/v1/moments/:id/like`, () =>
    HttpResponse.json({ liked: true })
  ),
  http.post(`${API}/v1/moments/:id/comment`, () =>
    HttpResponse.json({ id: "cmt-1", content: "Nice!" })
  ),

  // Token usage
  http.get(`${API}/v1/usage/tokens/history`, () =>
    HttpResponse.json([])
  ),
  http.get(`${API}/v1/usage/tokens/summary`, () =>
    HttpResponse.json([])
  ),

  // Backup
  http.get(`${API}/v1/data/backups`, () => HttpResponse.json({ backups: [] })),
  http.get(`${API}/v1/data/exports`, () => HttpResponse.json({ exports: [] })),
  http.post(`${API}/v1/data/export`, () =>
    HttpResponse.json({
      job_id: "00000000-0000-0000-0000-000000000099",
      status: "pending",
      message: "Export started",
    })
  ),
  http.get(`${API}/v1/data/jobs/:id`, ({ params }) =>
    HttpResponse.json({
      id: params.id,
      job_type: "export",
      status: "completed",
      result: {
        filename: `${params.id}.tar.gz`,
        size_bytes: 123,
        download_ready: true,
      },
      error_message: null,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:01Z",
    })
  ),

  // User Profiles
  http.get(`${API}/v1/user-profiles`, () => {
    return HttpResponse.json([mockUserProfile]);
  }),
  http.post(`${API}/v1/user-profiles`, async ({ request }) => {
    const body = await request.json() as Record<string, unknown>;
    return HttpResponse.json(
      { ...mockUserProfile, id: "00000000-0000-0000-0000-000000000021", username: body.username, is_default: false },
      { status: 201 },
    );
  }),
  http.patch(`${API}/v1/user-profiles/:id`, async ({ request }) => {
    const body = await request.json() as Record<string, unknown>;
    return HttpResponse.json({ ...mockUserProfile, ...body });
  }),
  http.delete(`${API}/v1/user-profiles/:id`, () => {
    return new HttpResponse(null, { status: 204 });
  }),
  http.post(`${API}/v1/user-profiles/:id/set-default`, () => {
    return HttpResponse.json({ ...mockUserProfile, is_default: true });
  }),
];
