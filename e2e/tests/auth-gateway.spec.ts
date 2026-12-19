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

test("register-status → register → login → refresh → GET/PATCH /me via gateway", async ({ request }) => {
    const suffix = `${Date.now()}-${Math.floor(Math.random() * 1_000_000)}`;
    const email = `e2e-gw-${suffix}@test.com`;
    const password = "TestPassword123!";
    const username = `gw-user-${suffix}`;

    const registerStatus = await request.get(`${gatewayOrigin}/api/v1/auth/register-status`);
    expect(registerStatus.ok()).toBeTruthy();
    const registerStatusJson = (await registerStatus.json()) as {
      allow_public_registration: boolean;
    };
    expect(typeof registerStatusJson.allow_public_registration).toBe("boolean");
    test.skip(
      !registerStatusJson.allow_public_registration,
      "Gateway auth target has public registration disabled.",
    );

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
    const refreshJson = (await refresh.json()) as { access_token: string; refresh_token: string };
    expect(refreshJson.access_token.length).toBeGreaterThan(10);
    expect(refreshJson.refresh_token.length).toBeGreaterThan(10);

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

    const invalidTimezone = await request.patch(`${gatewayOrigin}/api/v1/auth/me`, {
      headers: { Authorization: `Bearer ${refreshJson.access_token}` },
      data: { timezone: "UTC+8" },
    });
    expect(invalidTimezone.status()).toBe(422);
    const invalidTimezoneJson = (await invalidTimezone.json()) as { detail: string };
    expect(invalidTimezoneJson.detail).toBe("Invalid timezone");

    const invalidDisplaySettings = await request.patch(`${gatewayOrigin}/api/v1/auth/me`, {
      headers: { Authorization: `Bearer ${refreshJson.access_token}` },
      data: {
        display_settings: {
          font_scale: "lg",
          chat_timestamp_format: "relative",
          theme_preset: "sunset_coral",
        },
      },
    });
    expect(invalidDisplaySettings.status()).toBe(422);
    const invalidDisplaySettingsJson = (await invalidDisplaySettings.json()) as { detail: string };
    expect(invalidDisplaySettingsJson.detail).toBe("Invalid theme preset");

    const replay = await request.post(`${gatewayOrigin}/api/v1/auth/refresh`, {
      data: { refresh_token: loginJson.refresh_token },
    });
    expect(replay.status()).toBe(401);
    const replayJson = (await replay.json()) as { detail: string };
    expect(replayJson.detail).toBe("Refresh token replay detected");
});

test("invalid auth email shape is rejected with 422 via gateway", async ({ request }) => {
    const register = await request.post(`${gatewayOrigin}/api/v1/auth/register`, {
      data: {
        email: "foo@example",
        password: "TestPassword123!",
        username: "bad-email-shape",
      },
    });
    expect(register.status()).toBe(422);
    const registerJson = (await register.json()) as { detail: string };
    expect(registerJson.detail).toBe("invalid email address");

    const login = await request.post(`${gatewayOrigin}/api/v1/auth/login`, {
      data: {
        email: "foo@example",
        password: "TestPassword123!",
      },
    });
    expect(login.status()).toBe(422);
    const loginJson = (await login.json()) as { detail: string };
    expect(loginJson.detail).toBe("invalid email address");
});
