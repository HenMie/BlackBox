import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";

// Mock eventsource-parser
vi.mock("eventsource-parser", () => ({
  createParser: vi.fn((callbacks: { onEvent?: (event: unknown) => void; onComment?: (comment: string) => void }) => {
    const eventCallback = callbacks.onEvent;
    const commentCallback = callbacks.onComment;
    return {
      feed(text: string) {
        // Simple SSE parsing for tests: split by double-newline, parse each event
        const events = text.split("\n\n").filter(Boolean);
        for (const block of events) {
          const lines = block.split("\n");
          let event = "";
          let data = "";
          let id = "";
          for (const line of lines) {
            if (line.startsWith("event:")) {
              event = line.slice(line[6] === " " ? 7 : 6).trim();
            } else if (line.startsWith("data:")) {
              const val = line.slice(line[5] === " " ? 6 : 5);
              data = data ? data + "\n" + val : val;
            } else if (line.startsWith("id:")) {
              id = line.slice(line[3] === " " ? 4 : 3).trim();
            } else if (line.startsWith(":")) {
              commentCallback?.(line.slice(1).trim());
            }
          }
          if (data) {
            eventCallback?.({ event: event || "message", data, id: id || undefined });
          }
        }
      },
      reset() {},
    };
  }),
}));

import { connectSSE, subscribeSSE } from "@/lib/sse";
import { clearTokens, setTokens } from "@/lib/auth";

/**
 * Helper: build a ReadableStream from raw SSE text.
 * Each string in `chunks` is delivered as a separate read().
 */
function buildSSEStream(chunks: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder();
  let index = 0;
  return new ReadableStream({
    pull(controller) {
      if (index < chunks.length) {
        controller.enqueue(encoder.encode(chunks[index]));
        index++;
      } else {
        controller.close();
      }
    },
  });
}

describe("connectSSE", () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    localStorage.clear();
    globalThis.fetch = vi.fn();
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
  });

  it("returns an AbortController", async () => {
    const stream = buildSSEStream([]);
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: true,
      status: 200,
      body: stream,
    });

    const controller = await connectSSE("/v1/test", {}, {
      onEvent: vi.fn(),
    });

    expect(controller).toBeInstanceOf(AbortController);
  });

  it("returns the abort controller before response headers arrive", async () => {
    let resolveFetch!: (value: Response) => void;
    const pendingResponse = new Promise<Response>((resolve) => {
      resolveFetch = resolve;
    });
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockReturnValueOnce(pendingResponse);
    const onClose = vi.fn();
    const onOpen = vi.fn();

    const controller = await connectSSE("/v1/pending", {}, {
      onEvent: vi.fn(),
      onOpen,
      onClose,
    });

    expect(controller).toBeInstanceOf(AbortController);
    expect(onClose).not.toHaveBeenCalled();
    controller.abort();
    resolveFetch(new Response(buildSSEStream([]), { status: 200 }));

    await vi.waitFor(() => {
      expect(onClose).toHaveBeenCalledOnce();
    });
    expect(onOpen).not.toHaveBeenCalled();
  });

  it("calls onEvent for each parsed SSE event", async () => {
    const sseText =
      "event: content_chunk\ndata: {\"content\":\"hello\"}\n\n" +
      "event: done\ndata: {\"finished\":true}\n\n";

    const stream = buildSSEStream([sseText]);
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: true,
      status: 200,
      body: stream,
    });

    const onEvent = vi.fn();
    const onClose = vi.fn();

    await connectSSE("/v1/stream", { message: "hi" }, {
      onEvent,
      onClose,
    });

    // Wait for the async reader to process
    await vi.waitFor(() => {
      expect(onClose).toHaveBeenCalled();
    });

    expect(onEvent).toHaveBeenCalledTimes(2);
    expect(onEvent).toHaveBeenCalledWith({
      event: "content_chunk",
      data: { content: "hello" },
      id: undefined,
    });
    expect(onEvent).toHaveBeenCalledWith({
      event: "done",
      data: { finished: true },
      id: undefined,
    });
  });

  it("signals an accepted response before consuming stream events", async () => {
    const stream = buildSSEStream([
      "event: done\ndata: {\"finished\":true}\n\n",
    ]);
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: true,
      status: 200,
      body: stream,
    });
    const lifecycle: string[] = [];

    await connectSSE("/v1/stream", {}, {
      onOpen: () => lifecycle.push("open"),
      onEvent: () => lifecycle.push("event"),
      onClose: () => lifecycle.push("close"),
    });

    await vi.waitFor(() => {
      expect(lifecycle).toEqual(["open", "event", "close"]);
    });
  });

  it("parses event id fields", async () => {
    const sseText = "event: message_start\nid: evt-42\ndata: {\"message_id\":\"m1\"}\n\n";

    const stream = buildSSEStream([sseText]);
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: true,
      status: 200,
      body: stream,
    });

    const onEvent = vi.fn();
    const onClose = vi.fn();

    await connectSSE("/v1/stream", {}, { onEvent, onClose });

    await vi.waitFor(() => {
      expect(onClose).toHaveBeenCalled();
    });

    expect(onEvent).toHaveBeenCalledWith({
      event: "message_start",
      data: { message_id: "m1" },
      id: "evt-42",
    });
  });

  it("calls onError on fetch failure", async () => {
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockRejectedValueOnce(
      new Error("Network failure")
    );

    const onError = vi.fn();
    const onClose = vi.fn();

    await connectSSE("/v1/stream", {}, { onEvent: vi.fn(), onError, onClose });

    await vi.waitFor(() => {
      expect(onClose).toHaveBeenCalled();
    });
    expect(onError).toHaveBeenCalledTimes(1);
    expect(onError.mock.calls[0][0].message).toBe("Network failure");
    expect(onClose).toHaveBeenCalled();
  });

  it("calls onError when response is not ok", async () => {
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: false,
      status: 500,
      json: () => Promise.resolve({ detail: "Internal Server Error" }),
    });

    const onError = vi.fn();
    const onClose = vi.fn();
    const onOpen = vi.fn();

    await connectSSE("/v1/stream", {}, { onEvent: vi.fn(), onOpen, onError, onClose });

    await vi.waitFor(() => {
      expect(onClose).toHaveBeenCalled();
    });
    expect(onError).toHaveBeenCalledTimes(1);
    expect(onError.mock.calls[0][0].message).toBe("Internal Server Error");
    expect(onOpen).not.toHaveBeenCalled();
    expect(onClose).toHaveBeenCalled();
  });

  it("keeps the current session when token refresh has a network failure", async () => {
    setTokens("still-valid-access", "still-valid-refresh");
    (globalThis.fetch as ReturnType<typeof vi.fn>)
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "expired access" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockRejectedValueOnce(new Error("refresh network unavailable"));
    const onError = vi.fn();
    const onClose = vi.fn();

    await connectSSE("/v1/stream", {}, { onEvent: vi.fn(), onError, onClose });

    await vi.waitFor(() => expect(onClose).toHaveBeenCalled());
    expect(localStorage.getItem("blackbox_access_token")).toBe("still-valid-access");
    expect(localStorage.getItem("blackbox_refresh_token")).toBe("still-valid-refresh");
    expect(onError).toHaveBeenCalledWith(expect.objectContaining({ message: "expired access" }));
  });

  it("does not clear a new session when an old stream retry returns 401", async () => {
    setTokens("account-a-access", "account-a-refresh");
    let resolveRetry!: (response: Response) => void;
    const pendingRetry = new Promise<Response>((resolve) => {
      resolveRetry = resolve;
    });
    (globalThis.fetch as ReturnType<typeof vi.fn>)
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            access_token: "refreshed-account-a-access",
            refresh_token: "refreshed-account-a-refresh",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      )
      .mockReturnValueOnce(pendingRetry);
    const onError = vi.fn();
    const onClose = vi.fn();

    await connectSSE("/v1/stream", {}, { onEvent: vi.fn(), onError, onClose });
    await vi.waitFor(() => expect(globalThis.fetch).toHaveBeenCalledTimes(3));

    clearTokens();
    setTokens("account-b-access", "account-b-refresh");
    resolveRetry(new Response(null, { status: 401 }));

    await vi.waitFor(() => expect(onClose).toHaveBeenCalled());
    expect(localStorage.getItem("blackbox_access_token")).toBe("account-b-access");
    expect(localStorage.getItem("blackbox_refresh_token")).toBe("account-b-refresh");
    expect(onError).toHaveBeenCalledWith(
      expect.objectContaining({ message: "Authenticated session changed" }),
    );
  });

  it("keeps the current session when subscription refresh has a network failure", async () => {
    setTokens("still-valid-access", "still-valid-refresh");
    (globalThis.fetch as ReturnType<typeof vi.fn>)
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "expired access" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockRejectedValueOnce(new Error("refresh network unavailable"));
    const onError = vi.fn();
    const onClose = vi.fn();

    await subscribeSSE("/v1/progress", { onEvent: vi.fn(), onError, onClose });

    expect(localStorage.getItem("blackbox_access_token")).toBe("still-valid-access");
    expect(localStorage.getItem("blackbox_refresh_token")).toBe("still-valid-refresh");
    expect(onError).toHaveBeenCalledWith(expect.objectContaining({ message: "expired access" }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("does not deliver an old stream error after its body finishes parsing", async () => {
    setTokens("account-a-access", "account-a-refresh");
    let resolveErrorBody!: (body: { detail: string }) => void;
    const pendingErrorBody = new Promise<{ detail: string }>((resolve) => {
      resolveErrorBody = resolve;
    });
    const json = vi.fn(() => pendingErrorBody);
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: false,
      status: 503,
      clone: () => ({ json }),
      json,
      text: () => Promise.resolve(""),
    });
    const onError = vi.fn();
    const onClose = vi.fn();

    await connectSSE("/v1/stream", {}, { onEvent: vi.fn(), onError, onClose });
    await vi.waitFor(() => expect(json).toHaveBeenCalledTimes(1));

    clearTokens();
    setTokens("account-b-access", "account-b-refresh");
    resolveErrorBody({ detail: "previous account stream failure" });

    await vi.waitFor(() => expect(onClose).toHaveBeenCalled());
    expect(onError).toHaveBeenCalledWith(
      expect.objectContaining({ message: "Authenticated session changed" }),
    );
    expect(onError).not.toHaveBeenCalledWith(
      expect.objectContaining({ message: "previous account stream failure" }),
    );
  });

  it("does not deliver an old subscription error after its body finishes parsing", async () => {
    setTokens("account-a-access", "account-a-refresh");
    let resolveErrorBody!: (body: { detail: string }) => void;
    const pendingErrorBody = new Promise<{ detail: string }>((resolve) => {
      resolveErrorBody = resolve;
    });
    const json = vi.fn(() => pendingErrorBody);
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: false,
      status: 503,
      clone: () => ({ json }),
      json,
      text: () => Promise.resolve(""),
    });
    const onError = vi.fn();
    const onClose = vi.fn();

    const subscription = subscribeSSE("/v1/progress", {
      onEvent: vi.fn(),
      onError,
      onClose,
    });
    await vi.waitFor(() => expect(json).toHaveBeenCalledTimes(1));

    clearTokens();
    setTokens("account-b-access", "account-b-refresh");
    resolveErrorBody({ detail: "previous account subscription failure" });
    await subscription;

    expect(onClose).toHaveBeenCalledTimes(1);
    expect(onError).toHaveBeenCalledWith(
      expect.objectContaining({ message: "Authenticated session changed" }),
    );
    expect(onError).not.toHaveBeenCalledWith(
      expect.objectContaining({ message: "previous account subscription failure" }),
    );
  });

  it("terminates an old stream when refresh proves the session invalid", async () => {
    setTokens("expired-access", "invalid-refresh");
    (globalThis.fetch as ReturnType<typeof vi.fn>)
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "expired access" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "invalid refresh" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      );
    const onError = vi.fn();
    const onClose = vi.fn();

    await connectSSE("/v1/stream", {}, { onEvent: vi.fn(), onError, onClose });

    await vi.waitFor(() => expect(onClose).toHaveBeenCalled());
    expect(onError).toHaveBeenCalledWith(
      expect.objectContaining({ message: "Authenticated session changed" }),
    );
    expect(localStorage.getItem("blackbox_access_token")).toBeNull();
    expect(localStorage.getItem("blackbox_refresh_token")).toBeNull();
  });

  it("preserves plain text stream error responses", async () => {
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce(
      new Response("stream upstream offline", { status: 503 }),
    );

    const onError = vi.fn();
    const onClose = vi.fn();

    await connectSSE("/v1/stream", {}, { onEvent: vi.fn(), onError, onClose });

    await vi.waitFor(() => {
      expect(onClose).toHaveBeenCalled();
    });
    expect(onError).toHaveBeenCalledTimes(1);
    expect(onError.mock.calls[0][0].message).toBe("stream upstream offline");
    expect(onClose).toHaveBeenCalled();
  });

  it("preserves plain text subscribe error responses", async () => {
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce(
      new Response("subscribe upstream offline", { status: 503 }),
    );

    const onError = vi.fn();
    const onClose = vi.fn();

    await subscribeSSE("/v1/progress", { onEvent: vi.fn(), onError, onClose });

    expect(onError).toHaveBeenCalledTimes(1);
    expect(onError.mock.calls[0][0].message).toBe("subscribe upstream offline");
    expect(onClose).toHaveBeenCalled();
  });

  it("includes Authorization header when token exists", async () => {
    localStorage.setItem("blackbox_access_token", "sse-token");

    const stream = buildSSEStream([]);
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: true,
      status: 200,
      body: stream,
    });

    await connectSSE("/v1/stream", {}, { onEvent: vi.fn() });

    const call = (globalThis.fetch as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(call[1].headers["Authorization"]).toBe("Bearer sse-token");
  });

  it("ignores heartbeat comments from sse-starlette", async () => {
    const sseText =
      ": ping\n\n" +
      "event: content_chunk\ndata: {\"content\":\"hello\"}\n\n";

    const stream = buildSSEStream([sseText]);
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: true,
      status: 200,
      body: stream,
    });

    const onEvent = vi.fn();
    const onClose = vi.fn();

    await connectSSE("/v1/stream", {}, { onEvent, onClose });

    await vi.waitFor(() => {
      expect(onClose).toHaveBeenCalled();
    });

    expect(onEvent).toHaveBeenCalledTimes(1);
    expect(onEvent).toHaveBeenCalledWith({
      event: "content_chunk",
      data: { content: "hello" },
      id: undefined,
    });
  });
});
