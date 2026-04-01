import { test, expect } from "@playwright/test";

/**
 * Optional: hit the nginx gateway directly (not Next.js rewrite to BACKEND_ORIGIN).
 * Set E2E_GATEWAY_ORIGIN, e.g. http://localhost:8080, when the gateway is up.
 */
const gatewayOrigin = (process.env.E2E_GATEWAY_ORIGIN || "").replace(/\/+$/, "");

test.skip(
  !gatewayOrigin,
  "Set E2E_GATEWAY_ORIGIN to the gateway base URL (e.g. http://localhost:8080) to run gateway auth checks.",
);

test("register → login → refresh → GET/PATCH /me via gateway", async ({ request }) => {
    const suffix = `${Date.now()}-${Math.floor(Math.random() * 1_000_000)}`;
    const email = `e2e-gw-${suffix}@test.com`;
    const password = "TestPassword123!";
    const username = `gw-user-${suffix}`;

    const reg = await request.post(`${gatewayOrigin}/api/v1/auth/register`, {
      data: { email, password, username },
    });
    expect(reg.ok()).toBeTruthy();
    const regJson = (await reg.json()) as {
      access_token: string;
      refresh_token: string;
      token_type: string;
    };
    expect(regJson.token_type).toBe("bearer");
    expect(regJson.access_token.length).toBeGreaterThan(10);

    const login = await request.post(`${gatewayOrigin}/api/v1/auth/login`, {
      data: { email, password },
    });
    expect(login.ok()).toBeTruthy();
    const loginJson = (await login.json()) as { access_token: string; refresh_token: string };
    expect(loginJson.access_token.length).toBeGreaterThan(10);

    const refresh = await request.post(`${gatewayOrigin}/api/v1/auth/refresh`, {
      data: { refresh_token: loginJson.refresh_token },
    });
    expect(refresh.ok()).toBeTruthy();
    const refreshJson = (await refresh.json()) as { access_token: string };
    expect(refreshJson.access_token.length).toBeGreaterThan(10);

    const me = await request.get(`${gatewayOrigin}/api/v1/auth/me`, {
      headers: { Authorization: `Bearer ${refreshJson.access_token}` },
    });
    expect(me.ok()).toBeTruthy();
    const meJson = (await me.json()) as { email: string; username: string };
    expect(meJson.email).toBe(email);
    expect(meJson.username).toBe(username);

    const patch = await request.patch(`${gatewayOrigin}/api/v1/auth/me`, {
      headers: { Authorization: `Bearer ${refreshJson.access_token}` },
      data: { username: `${username}-p` },
    });
    expect(patch.ok()).toBeTruthy();
    const patched = (await patch.json()) as { username: string };
    expect(patched.username).toBe(`${username}-p`);
});
