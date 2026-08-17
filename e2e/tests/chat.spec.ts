import type { Page } from "@playwright/test";

import {
  CHAT_MODEL,
  CHAT_REASONING_EFFORT,
  EMBEDDING_MODEL,
  expect,
  test,
} from "../fixtures/auth.fixture";
import { ChatPage } from "../pages/chat.page";

type MessagePart =
  | { type: "text" | "reasoning"; text: string }
  | { type: `data-${string}`; data: unknown }
  | Record<string, unknown>;

type StoredMessage = {
  id: string;
  parent_id: string | null;
  role: "user" | "assistant" | "system";
  parts: MessagePart[];
  status: "complete" | "running" | "cancelled" | "error" | "incomplete";
};

type MessageHistory = {
  head_id: string | null;
  messages: StoredMessage[];
  has_more: boolean;
  next_cursor: string | null;
};

function textFromParts(parts: MessagePart[]) {
  return parts
    .filter((part): part is { type: "text"; text: string } => part.type === "text")
    .map((part) => part.text)
    .join("");
}

async function getHistory(page: Page, token: string, conversationId: string) {
  const response = await page.request.get(
    `/api/v1/conversations/${conversationId}/messages`,
    { headers: { Authorization: `Bearer ${token}` } },
  );
  if (!response.ok()) {
    throw new Error(
      `GET /messages failed: ${response.status()} ${await response.text()}`,
    );
  }
  return (await response.json()) as MessageHistory;
}

async function createConversation(
  page: Page,
  token: string,
  characterId: string,
) {
  const response = await page.request.post("/api/v1/conversations", {
    headers: { Authorization: `Bearer ${token}` },
    data: {
      character_id: characterId,
      title: `assistant-ui E2E ${Date.now()}`,
    },
  });
  expect(response.status()).toBe(201);
  return (await response.json()) as { id: string };
}

async function startStructuredRun({
  page,
  token,
  conversationId,
  content,
  parentId,
  userMessageId = crypto.randomUUID(),
}: {
  page: Page;
  token: string;
  conversationId: string;
  content: string;
  parentId: string | null;
  userMessageId?: string;
}) {
  const assistantMessageId = crypto.randomUUID();
  const response = await page.request.post(
    `/api/v1/conversations/${conversationId}/runs`,
    {
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "text/plain",
      },
      data: {
        parent_id: parentId,
        user_message_id: userMessageId,
        assistant_message_id: assistantMessageId,
        parts: [{ type: "text", text: content }],
        memory_enabled: true,
      },
      timeout: 120_000,
    },
  );
  if (!response.ok()) {
    throw new Error(
      `POST /runs failed: ${response.status()} ${await response.text()}`,
    );
  }
  return {
    userMessageId,
    assistantMessageId,
    raw: await response.text(),
  };
}

test.describe("assistant-ui chat layout", () => {
  test("renders the relationship chat shell and contact list", async ({
    authenticatedPage,
  }) => {
    await authenticatedPage.goto("/");
    await expect(authenticatedPage.locator("aside")).toBeVisible();
    await expect(authenticatedPage.locator("main")).toBeVisible();

    const contacts = authenticatedPage.locator(
      "aside button[data-testid^='character-row-']",
    );
    await expect(contacts.first()).toBeVisible({ timeout: 20_000 });
    expect(await contacts.count()).toBeGreaterThan(0);
  });

  test("mounts the assistant-ui composer after selecting a contact", async ({
    authenticatedPage,
  }) => {
    const chat = new ChatPage(authenticatedPage);
    await chat.goto();
    await chat.selectFirstConversation();

    await expect(chat.chatInput).toBeVisible();
    await expect(
      authenticatedPage.locator("[data-slot='aui_composer-shell']"),
    ).toBeVisible();
    await expect(chat.sendButton).toBeVisible();
  });
});

test.describe("structured chat protocol", () => {
  test("streams assistant data frames and persists the exact message ids", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const conversation = await createConversation(
      authenticatedPage,
      authToken,
      testCharacterId,
    );
    const content = `structured run ${Date.now()}`;
    const run = await startStructuredRun({
      page: authenticatedPage,
      token: authToken,
      conversationId: conversation.id,
      content,
      parentId: null,
    });

    expect(run.raw).toContain(`f:{"messageId":"${run.assistantMessageId}"}`);
    expect(run.raw).toContain('aui-data:{"data":');
    expect(run.raw).toContain('"name":"prompt-inspect"');
    expect(run.raw).toContain('"name":"token-usage"');
    expect(run.raw).toContain("0:");
    expect(run.raw).toContain("d:");
    if (CHAT_MODEL) expect(run.raw).toContain(`"model":"${CHAT_MODEL}"`);
    if (CHAT_REASONING_EFFORT) {
      expect(run.raw).toContain(
        `"reasoning_effort":"${CHAT_REASONING_EFFORT}"`,
      );
    }
    if (EMBEDDING_MODEL) expect(run.raw).toContain(EMBEDDING_MODEL);

    const history = await getHistory(authenticatedPage, authToken, conversation.id);
    expect(history.head_id).toBe(run.assistantMessageId);
    const user = history.messages.find((message) => message.id === run.userMessageId);
    const assistant = history.messages.find(
      (message) => message.id === run.assistantMessageId,
    );
    expect(user?.parent_id).toBeNull();
    expect(textFromParts(user?.parts ?? [])).toBe(content);
    expect(assistant?.parent_id).toBe(run.userMessageId);
    expect(assistant?.status).toBe("complete");
    expect(textFromParts(assistant?.parts ?? []).length).toBeGreaterThan(0);
  });

  test("creates assistant siblings, switches heads, edits, and deletes a subtree", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const conversation = await createConversation(
      authenticatedPage,
      authToken,
      testCharacterId,
    );
    const first = await startStructuredRun({
      page: authenticatedPage,
      token: authToken,
      conversationId: conversation.id,
      content: "branch source",
      parentId: null,
    });
    const second = await startStructuredRun({
      page: authenticatedPage,
      token: authToken,
      conversationId: conversation.id,
      content: "branch source",
      parentId: null,
      userMessageId: first.userMessageId,
    });

    let history = await getHistory(authenticatedPage, authToken, conversation.id);
    const siblings = history.messages.filter(
      (message) =>
        message.role === "assistant" && message.parent_id === first.userMessageId,
    );
    expect(siblings.map((message) => message.id)).toEqual(
      expect.arrayContaining([first.assistantMessageId, second.assistantMessageId]),
    );
    expect(history.head_id).toBe(second.assistantMessageId);

    const switchResponse = await authenticatedPage.request.post(
      `/api/v1/conversations/${conversation.id}/branches/head`,
      {
        headers: { Authorization: `Bearer ${authToken}` },
        data: { message_id: first.assistantMessageId },
      },
    );
    expect(switchResponse.ok()).toBeTruthy();

    const editResponse = await authenticatedPage.request.patch(
      `/api/v1/conversations/${conversation.id}/messages/${first.userMessageId}`,
      {
        headers: { Authorization: `Bearer ${authToken}` },
        data: { parts: [{ type: "text", text: "edited branch source" }] },
      },
    );
    expect(editResponse.ok()).toBeTruthy();

    const deleteResponse = await authenticatedPage.request.post(
      `/api/v1/conversations/${conversation.id}/messages/delete-from`,
      {
        headers: { Authorization: `Bearer ${authToken}` },
        data: { message_id: first.assistantMessageId },
      },
    );
    expect(deleteResponse.ok()).toBeTruthy();

    history = await getHistory(authenticatedPage, authToken, conversation.id);
    expect(history.head_id).toBe(first.userMessageId);
    expect(history.messages.some((message) => message.id === first.assistantMessageId)).toBe(false);
    expect(
      textFromParts(
        history.messages.find((message) => message.id === first.userMessageId)?.parts ?? [],
      ),
    ).toBe("edited branch source");
  });
});

test.describe("assistant-ui chat interactions", () => {
  test("sends from the textarea and renders a streamed assistant reply", async ({
    authenticatedPage,
  }) => {
    const chat = new ChatPage(authenticatedPage);
    await chat.goto();
    await chat.selectFirstConversation();
    const assistantMessages = authenticatedPage.locator(
      "main [data-role='assistant']",
    );
    const before = await assistantMessages.count();
    const content = `assistant-ui send ${Date.now()}`;

    await chat.sendMessage(content);
    await expect(
      authenticatedPage.locator("main [data-role='user']").getByText(content),
    ).toBeVisible({ timeout: 20_000 });
    await expect
      .poll(() => assistantMessages.count(), { timeout: 120_000 })
      .toBeGreaterThan(before);
  });

  test("opens sticker and memory controls without placeholder states", async ({
    authenticatedPage,
  }) => {
    const chat = new ChatPage(authenticatedPage);
    await chat.goto();
    await chat.selectFirstConversation();

    const stickerButton = authenticatedPage.getByRole("button", {
      name: /manage stickers|管理贴纸/i,
    });
    await stickerButton.click();
    await expect(
      authenticatedPage.getByPlaceholder(/search stickers|搜索贴纸/i),
    ).toBeVisible();
    await authenticatedPage.keyboard.press("Escape");

    await expect(chat.memoryDrawerButton).toBeVisible();
    await expect(authenticatedPage.getByText("暂不可用")).toHaveCount(0);
  });
});
