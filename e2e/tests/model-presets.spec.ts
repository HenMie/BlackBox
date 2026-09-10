import type { APIRequestContext } from '@playwright/test';
import { test, expect } from '../fixtures/auth.fixture';

const USER_API_BASE = '/api/v1/model-presets';
const ADMIN_API_BASE = '/api/v1/admin/model-presets';
const DUMMY_PRESET_ID = '00000000-0000-0000-0000-000000000000';
const E2E_ADMIN_TOKEN = (process.env.E2E_ADMIN_TOKEN || '').trim();

type PresetPayload = {
  id: string;
  name: string;
  provider: string;
  model_name: string;
  key_hint: string | null;
  is_global: boolean;
};

function authHeaders(token: string): Record<string, string> {
  return { Authorization: 'Bearer ' + token };
}

async function createAdminPreset(
  request: APIRequestContext,
  adminToken: string,
  suffix: string,
): Promise<{ preset: PresetPayload; apiKey: string }> {
  const apiKey = 'sk-e2e-admin-' + suffix;
  const response = await request.post(ADMIN_API_BASE, {
    headers: authHeaders(adminToken),
    data: {
      name: 'E2E Admin Preset ' + suffix,
      provider: 'openai',
      api_key: apiKey,
      model_name: 'gpt-5.6-terra',
      base_url: 'https://api.openai.com/v1',
      preset_type: 'text',
    },
  });

  expect(response.status()).toBe(201);
  const preset = (await response.json()) as PresetPayload;
  return { preset, apiKey };
}

test.describe('Model Presets - 管理员 CRUD + 用户只读', () => {
  test('管理员可以完成 model preset 的 CRUD', async ({
    authenticatedPage,
    adminToken,
  }) => {
    test.skip(!E2E_ADMIN_TOKEN, 'Missing E2E_ADMIN_TOKEN');

    const suffix = String(Date.now());
    const created = await createAdminPreset(
      authenticatedPage.request,
      adminToken,
      suffix,
    );

    expect(created.preset.id).toBeTruthy();
    expect(created.preset.is_global).toBe(true);

    const adminGet = await authenticatedPage.request.get(
      ADMIN_API_BASE + '/' + created.preset.id,
      { headers: authHeaders(adminToken) },
    );
    expect(adminGet.status()).toBe(200);

    const adminList = await authenticatedPage.request.get(ADMIN_API_BASE, {
      headers: authHeaders(adminToken),
    });
    expect(adminList.status()).toBe(200);
    const listBody = (await adminList.json()) as PresetPayload[];
    expect(listBody.some((item) => item.id === created.preset.id)).toBe(true);

    const updatedName = 'Updated Admin Preset ' + suffix;
    const adminPatch = await authenticatedPage.request.patch(
      ADMIN_API_BASE + '/' + created.preset.id,
      {
        headers: authHeaders(adminToken),
        data: { name: updatedName },
      },
    );
    expect(adminPatch.status()).toBe(200);
    const updated = (await adminPatch.json()) as PresetPayload;
    expect(updated.name).toBe(updatedName);

    const decryptResp = await authenticatedPage.request.post(
      ADMIN_API_BASE + '/' + created.preset.id + '/decrypt',
      { headers: authHeaders(adminToken) },
    );
    expect(decryptResp.status()).toBe(200);
    const decrypted = (await decryptResp.json()) as { id: string; api_key: string };
    expect(decrypted.id).toBe(created.preset.id);
    expect(decrypted.api_key).toBe(created.apiKey);

    const deleteResp = await authenticatedPage.request.delete(
      ADMIN_API_BASE + '/' + created.preset.id,
      { headers: authHeaders(adminToken) },
    );
    expect(deleteResp.status()).toBe(204);

    const getAfterDelete = await authenticatedPage.request.get(
      ADMIN_API_BASE + '/' + created.preset.id,
      { headers: authHeaders(adminToken) },
    );
    expect(getAfterDelete.status()).toBe(404);
  });

  test('普通用户只读接口可用（list/get/validate）', async ({
    authenticatedPage,
    authToken,
    adminToken,
  }) => {
    test.skip(!E2E_ADMIN_TOKEN, 'Missing E2E_ADMIN_TOKEN');

    const suffix = String(Date.now()) + '-readonly';
    const created = await createAdminPreset(
      authenticatedPage.request,
      adminToken,
      suffix,
    );

    try {
      const userList = await authenticatedPage.request.get(USER_API_BASE, {
        headers: authHeaders(authToken),
      });
      expect(userList.status()).toBe(200);
      const presets = (await userList.json()) as PresetPayload[];
      expect(presets.some((item) => item.id === created.preset.id)).toBe(true);

      const userGet = await authenticatedPage.request.get(
        USER_API_BASE + '/' + created.preset.id,
        { headers: authHeaders(authToken) },
      );
      expect(userGet.status()).toBe(200);
      const detail = (await userGet.json()) as PresetPayload;
      expect(detail.id).toBe(created.preset.id);
      expect(detail.is_global).toBe(true);

      const validateResp = await authenticatedPage.request.post(
        USER_API_BASE + '/' + created.preset.id + '/validate',
        { headers: authHeaders(authToken) },
      );
      expect(validateResp.status()).toBe(200);
      const validation = (await validateResp.json()) as {
        id: string;
        is_valid: boolean;
        message: string;
      };
      expect(validation.id).toBe(created.preset.id);
      expect(typeof validation.is_valid).toBe('boolean');
      expect(typeof validation.message).toBe('string');
    } finally {
      await authenticatedPage.request.delete(
        ADMIN_API_BASE + '/' + created.preset.id,
        {
          headers: authHeaders(adminToken),
        },
      );
    }
  });

  test('普通用户可以管理自己的 model preset 但不能解密', async ({ authenticatedPage, authToken }) => {
    const headers = authHeaders(authToken);

    const createResp = await authenticatedPage.request.post(USER_API_BASE, {
      headers,
      data: {
        name: 'Should Fail',
        provider: 'openai',
        api_key: 'sk-fail',
        model_name: 'gpt-5.6-terra',
      },
    });
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as PresetPayload;

    const patchResp = await authenticatedPage.request.patch(
      USER_API_BASE + '/' + created.id,
      {
        headers,
        data: { name: 'Nope' },
      },
    );
    expect(patchResp.status()).toBe(200);

    const deleteResp = await authenticatedPage.request.delete(
      USER_API_BASE + '/' + created.id,
      { headers },
    );
    expect(deleteResp.status()).toBe(204);

    const decryptResp = await authenticatedPage.request.post(
      USER_API_BASE + '/' + DUMMY_PRESET_ID + '/decrypt',
      { headers },
    );
    expect(decryptResp.status()).toBe(404);
  });
});
