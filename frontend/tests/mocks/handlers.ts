import { http, HttpResponse } from "msw";

const API = "/api";

export const handlers = [
  http.post(`${API}/v1/auth/login`, () =>
    HttpResponse.json({
      access_token: "mock-access-token",
      refresh_token: "mock-refresh-token",
      token_type: "bearer",
    }),
  ),
  http.post(`${API}/v1/auth/refresh`, () =>
    HttpResponse.json({
      access_token: "mock-new-access-token",
      refresh_token: "mock-new-refresh-token",
      token_type: "bearer",
    }),
  ),
  http.post(`${API}/v1/auth/logout`, () => new HttpResponse(null, { status: 204 })),
  http.post(`${API}/v1/auth/logout-all`, () => new HttpResponse(null, { status: 204 })),
  http.get(`${API}/v1/auth/me`, () =>
    HttpResponse.json({
      id: "00000000-0000-0000-0000-000000000001",
      email: "admin@example.com",
      username: "Admin",
      timezone: "Asia/Shanghai",
      role: "admin",
      status: "active",
    }),
  ),
  http.post(`${API}/v1/error-reports`, () =>
    HttpResponse.json({ status: "reported" }, { status: 201 }),
  ),
  http.get(`${API}/v1/admin/system-settings`, () =>
    HttpResponse.json({
      allow_public_registration: true,
      model_catalog_sync_interval_hours: 24,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    }),
  ),
  http.patch(`${API}/v1/admin/system-settings`, async ({ request }) => {
    const body = (await request.json()) as {
      allow_public_registration?: boolean;
      model_catalog_sync_interval_hours?: number;
    };
    return HttpResponse.json({
      allow_public_registration: body.allow_public_registration ?? true,
      model_catalog_sync_interval_hours: body.model_catalog_sync_interval_hours ?? 24,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    });
  }),
];
