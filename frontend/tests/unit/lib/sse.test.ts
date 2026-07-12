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

    const controller = await connectSSE("/v1/pending", {}, {
      onEvent: vi.fn(),
      onClose,
    });

    expect(controller).toBeInstanceOf(AbortController);
    expect(onClose).not.toHaveBeenCalled();
    controller.abort();
    resolveFetch(new Response(buildSSEStream([]), { status: 200 }));

    await vi.waitFor(() => {
      expect(onClose).toHaveBeenCalledOnce();
    });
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

    await connectSSE("/v1/stream", {}, { onEvent: vi.fn(), onError, onClose });

    await vi.waitFor(() => {
      expect(onClose).toHaveBeenCalled();
    });
    expect(onError).toHaveBeenCalledTimes(1);
    expect(onError.mock.calls[0][0].message).toBe("Internal Server Error");
    expect(onClose).toHaveBeenCalled();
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
