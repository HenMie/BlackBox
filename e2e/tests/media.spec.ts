import { test, expect } from "../fixtures/auth.fixture";

const API_BASE = "/api/v1/media";

// Minimal valid 1x1 PNG (67 bytes)
const PNG_1X1 = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
  "base64",
);

test.describe("Media", () => {
  test("should list media assets", async ({ authenticatedPage, authToken }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const resp = await authenticatedPage.request.get(API_BASE, { headers });

    expect(resp.ok()).toBeTruthy();
    const assets = (await resp.json()) as Array<{ id: string }>;
    expect(Array.isArray(assets)).toBeTruthy();
  });

  test("should upload a media file", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const resp = await authenticatedPage.request.post(`${API_BASE}/upload`, {
      headers,
      multipart: {
        file: {
          name: "test.png",
          mimeType: "image/png",
          buffer: PNG_1X1,
        },
      },
    });

    expect(resp.status()).toBe(201);
    const body = (await resp.json()) as {
      id: string;
      filename: string;
      mime_type: string;
    };
    expect(body.id).toBeTruthy();
    expect(body.filename).toBe("test.png");
    expect(body.mime_type).toBe("image/png");
  });

  test("should list media after upload", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Upload a file first to ensure at least one asset exists
    const uploadResp = await authenticatedPage.request.post(
      `${API_BASE}/upload`,
      {
        headers,
        multipart: {
          file: {
            name: "list-test.png",
            mimeType: "image/png",
            buffer: PNG_1X1,
          },
        },
      },
    );
    expect(uploadResp.status()).toBe(201);

    // List media
    const listResp = await authenticatedPage.request.get(API_BASE, {
      headers,
    });
    expect(listResp.ok()).toBeTruthy();
    const assets = (await listResp.json()) as Array<{
      id: string;
      filename: string;
    }>;
    expect(assets.length).toBeGreaterThanOrEqual(1);
  });

  test("should serve a media file", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Upload a file
    const uploadResp = await authenticatedPage.request.post(
      `${API_BASE}/upload`,
      {
        headers,
        multipart: {
          file: {
            name: "serve-test.png",
            mimeType: "image/png",
            buffer: PNG_1X1,
          },
        },
      },
    );
    expect(uploadResp.status()).toBe(201);
    const uploaded = (await uploadResp.json()) as { id: string };

    // Serve the file
    const serveResp = await authenticatedPage.request.get(
      `${API_BASE}/${uploaded.id}`,
      { headers },
    );
    expect(serveResp.ok()).toBeTruthy();
    expect(serveResp.headers()["content-type"]).toContain("image/png");
    const body = await serveResp.body();
    expect(body.length).toBeGreaterThan(0);
  });

  test("should delete a media asset", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Upload a file to delete
    const uploadResp = await authenticatedPage.request.post(
      `${API_BASE}/upload`,
      {
        headers,
        multipart: {
          file: {
            name: "delete-test.png",
            mimeType: "image/png",
            buffer: PNG_1X1,
          },
        },
      },
    );
    expect(uploadResp.status()).toBe(201);
    const uploaded = (await uploadResp.json()) as { id: string };

    // Delete the asset
    const deleteResp = await authenticatedPage.request.delete(
      `${API_BASE}/${uploaded.id}`,
      { headers },
    );
    expect(deleteResp.status()).toBe(204);

    // Verify it returns 404 when trying to serve
    const serveResp = await authenticatedPage.request.get(
      `${API_BASE}/${uploaded.id}`,
      { headers },
    );
    expect(serveResp.status()).toBe(404);
  });

  test("should reject empty file upload", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const resp = await authenticatedPage.request.post(`${API_BASE}/upload`, {
      headers,
      multipart: {
        file: {
          name: "empty.png",
          mimeType: "image/png",
          buffer: Buffer.alloc(0),
        },
      },
    });

    // Empty file should be rejected (400)
    expect(resp.ok()).toBeFalsy();
  });
});
