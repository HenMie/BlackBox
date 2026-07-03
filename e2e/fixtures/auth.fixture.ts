import { test as base, expect, type Page } from '@playwright/test';

const LLM_BASE_URL = (process.env.E2E_LLM_BASE_URL || process.env.LLM_BASE_URL || '').trim();
const LLM_API_KEY = (process.env.E2E_LLM_API_KEY || process.env.LLM_API_KEY || '').trim();
export const CHAT_MODEL = (process.env.E2E_LLM_MODEL || process.env.LLM_MODEL || 'gpt-5').trim();
export const EMBEDDING_MODEL = (
  process.env.E2E_EMBEDDING_MODEL ||
  process.env.EMBEDDING_MODEL ||
  'text-embedding-3-small'
).trim();
const CHAT_PROVIDER = 'openai';
const DEFAULT_REQUEST_TIMEOUT_MS = 30_000;
const MOMENT_REQUEST_TIMEOUT_MS = 20_000;

type Tokens = { access: string; refresh: string };
type BootstrapData = {
  tokens: Tokens;
  adminToken: string;
  characterId: string;
  conversationId: string;
  momentId?: string;
};

let cachedBootstrap: BootstrapData | null = null;
let bootstrapPromise: Promise<BootstrapData> | null = null;

async function fetchWithTimeout(
  url: string,
  init: RequestInit,
  timeoutMs: number,
): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    return await fetch(url, {
      ...init,
      signal: controller.signal,
    });
  } catch (error) {
    throw new Error((init.method || 'GET') + ' ' + url + ' failed: ' + String(error));
  } finally {
    clearTimeout(timer);
  }
}

async function postJSON<T>(
  url: string,
  body: unknown,
  headers?: Record<string, string>,
  timeoutMs = DEFAULT_REQUEST_TIMEOUT_MS,
): Promise<T> {
  const response = await fetchWithTimeout(
    url,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(headers ?? {}),
      },
      body: JSON.stringify(body),
    },
    timeoutMs,
  );

  if (!response.ok) {
    const text = await response.text();
    throw new Error('POST ' + url + ' failed: ' + String(response.status) + ' ' + text);
  }

  return (await response.json()) as T;
}

async function patchJSON<T>(
  url: string,
  body: unknown,
  headers?: Record<string, string>,
  timeoutMs = DEFAULT_REQUEST_TIMEOUT_MS,
): Promise<T> {
  const response = await fetchWithTimeout(
    url,
    {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        ...(headers ?? {}),
      },
      body: JSON.stringify(body),
    },
    timeoutMs,
  );

  if (!response.ok) {
    const text = await response.text();
    throw new Error('PATCH ' + url + ' failed: ' + String(response.status) + ' ' + text);
  }

  return (await response.json()) as T;
}

async function bootstrap(baseURL: string): Promise<BootstrapData> {
  if (cachedBootstrap) return cachedBootstrap;
  if (bootstrapPromise) return bootstrapPromise;

  bootstrapPromise = (async () => {
    if (!LLM_BASE_URL) {
      throw new Error('Missing E2E_LLM_BASE_URL (or LLM_BASE_URL)');
    }

    if (!LLM_API_KEY) {
      throw new Error('Missing E2E_LLM_API_KEY (or LLM_API_KEY)');
    }
    if (!CHAT_MODEL) {
      throw new Error('Missing E2E_LLM_MODEL (or LLM_MODEL)');
    }
    if (!EMBEDDING_MODEL) {
      throw new Error('Missing E2E_EMBEDDING_MODEL (or EMBEDDING_MODEL)');
    }

    const suffix = String(Date.now()) + '-' + String(Math.floor(Math.random() * 1_000_000));
    const email = 'e2e-real-' + suffix + '@test.com';
    const password = 'TestPassword123!';
    const username = 'e2e-user-' + suffix;

    const auth = await postJSON<{ access_token: string; refresh_token: string }>(
      baseURL + '/api/v1/auth/register',
      { email, password, username },
    );

    const tokens: Tokens = {
      access: auth.access_token,
      refresh: auth.refresh_token,
    };
    const authHeaders = { Authorization: 'Bearer ' + tokens.access };
    const explicitAdminToken = (process.env.E2E_ADMIN_TOKEN || '').trim();
    const adminToken = explicitAdminToken;
    const adminHeaders = { Authorization: 'Bearer ' + adminToken };

    await postJSON(
      baseURL + '/api/v1/providers/credentials',
      {
        provider: CHAT_PROVIDER,
        api_key: LLM_API_KEY,
      },
      authHeaders,
    );

    let modelPresetId: string | undefined;
    const userTextPreset = await postJSON<{ id: string }>(
      baseURL + '/api/v1/model-presets',
      {
        name: 'E2E GPT Chat Preset ' + suffix,
        provider: CHAT_PROVIDER,
        api_key: LLM_API_KEY,
        model_name: CHAT_MODEL,
        base_url: LLM_BASE_URL,
        preset_type: 'text',
      },
      authHeaders,
    );
    modelPresetId = userTextPreset.id;

    await patchJSON(
      baseURL + '/api/v1/settings/models/main_chat',
      {
        assignment_mode: 'custom',
        model_preset_id: userTextPreset.id,
      },
      authHeaders,
    );

    const userEmbeddingPreset = await postJSON<{ id: string }>(
      baseURL + '/api/v1/model-presets',
      {
        name: 'E2E Embedding Preset ' + suffix,
        provider: CHAT_PROVIDER,
        api_key: LLM_API_KEY,
        model_name: EMBEDDING_MODEL,
        base_url: LLM_BASE_URL,
        preset_type: 'embedding',
      },
      authHeaders,
    );

    await patchJSON(
      baseURL + '/api/v1/settings/models/embedding',
      {
        assignment_mode: 'custom',
        model_preset_id: userEmbeddingPreset.id,
      },
      authHeaders,
    );

    if (explicitAdminToken) {
      try {
        const textPreset = await postJSON<{ id: string }>(
          baseURL + '/api/v1/admin/model-presets',
          {
            name: 'E2E GPT Chat Preset ' + suffix,
            provider: CHAT_PROVIDER,
            api_key: LLM_API_KEY,
            model_name: CHAT_MODEL,
            base_url: LLM_BASE_URL,
            preset_type: 'text',
          },
          adminHeaders,
        );
        modelPresetId = textPreset.id;

        await patchJSON(
          baseURL + '/api/v1/admin/model-task-defaults/main_chat',
          {
            model_preset_id: textPreset.id,
          },
          adminHeaders,
        );

        const embeddingPreset = await postJSON<{ id: string }>(
          baseURL + '/api/v1/admin/model-presets',
          {
            name: 'E2E Embedding Preset ' + suffix,
            provider: CHAT_PROVIDER,
            api_key: LLM_API_KEY,
            model_name: EMBEDDING_MODEL,
            base_url: LLM_BASE_URL,
            preset_type: 'embedding',
          },
          adminHeaders,
        );

        await patchJSON(
          baseURL + '/api/v1/admin/model-task-defaults/embedding',
          {
            model_preset_id: embeddingPreset.id,
          },
          adminHeaders,
        );
      } catch (error) {
        console.warn('Skip global model preset setup in E2E bootstrap:', error);
      }
    }

    const schemePayload: Record<string, unknown> = {
      name: 'E2E Chat Scheme ' + suffix,
      scope: 'chat',
      temperature: 0.7,
      top_p: 1,
      max_tokens: 1024,
      enable_thinking: false,
    };
    if (modelPresetId) {
      schemePayload.model_preset_id = modelPresetId;
    }

    const scheme = await postJSON<{ id: string }>(
      baseURL + '/api/v1/prompt-schemes',
      schemePayload,
      authHeaders,
    );

    const character = await postJSON<{ id: string }>(
      baseURL + '/api/v1/characters',
      {
        name: 'E2E Real Character ' + suffix,
        persona: '你是一个简洁、友好的助手。',
        chat_scheme_id: scheme.id,
        memory_recall_enabled: true,
        memory_write_enabled: true,
        memory_recall_visible_in_chat: true,
        memory_write_visible_in_chat: true,
      },
      authHeaders,
    );

    const conversation = await postJSON<{ id: string }>(
      baseURL + '/api/v1/conversations',
      {
        character_id: character.id,
        title: 'E2E Real Conversation ' + suffix,
      },
      authHeaders,
    );

    await postJSON(
      baseURL + '/api/v1/memory/world_anchor/' + character.id,
      {
        recent_life_track: '最近专注于代码评审与自动化测试。',
        content: {
          location: '线上办公',
          current_goal: '完成端到端回归',
        },
      },
      authHeaders,
    );

    let momentId: string | undefined;
    try {
      const moment = await postJSON<{ id: string }>(
        baseURL + '/api/v1/moments/generate',
        {
          character_id: character.id,
          trigger_type: 'manual',
        },
        authHeaders,
        MOMENT_REQUEST_TIMEOUT_MS,
      );
      momentId = moment.id;
    } catch {
      // 动态生成依赖模型能力，失败时不阻塞主流程
    }

    cachedBootstrap = {
      tokens,
      adminToken,
      characterId: character.id,
      conversationId: conversation.id,
      momentId,
    };

    return cachedBootstrap;
  })();

  try {
    return await bootstrapPromise;
  } finally {
    bootstrapPromise = null;
  }
}

type AuthFixtures = {
  authenticatedPage: Page;
  authToken: string;
  adminToken: string;
  testCharacterId: string;
  testConversationId: string;
  testMomentId?: string;
};

export const test = base.extend<AuthFixtures>({
  authenticatedPage: async ({ page, baseURL }, use) => {
    const seeded = await bootstrap(baseURL!);

    await page.goto('/auth/login', { waitUntil: 'domcontentloaded' });
    await page.evaluate(
      ({ access, refresh }) => {
        localStorage.setItem('blackbox_access_token', access);
        localStorage.setItem('blackbox_refresh_token', refresh);
      },
      seeded.tokens,
    );

    await page.goto('/', { waitUntil: 'domcontentloaded' });
    await use(page);
  },

  authToken: async ({ baseURL }, use) => {
    const seeded = await bootstrap(baseURL!);
    await use(seeded.tokens.access);
  },

  adminToken: async ({ baseURL }, use) => {
    const seeded = await bootstrap(baseURL!);
    await use(seeded.adminToken);
  },

  testCharacterId: async ({ baseURL }, use) => {
    const seeded = await bootstrap(baseURL!);
    await use(seeded.characterId);
  },

  testConversationId: async ({ baseURL }, use) => {
    const seeded = await bootstrap(baseURL!);
    await use(seeded.conversationId);
  },

  testMomentId: async ({ baseURL }, use) => {
    const seeded = await bootstrap(baseURL!);
    await use(seeded.momentId);
  },
});

export { expect };
