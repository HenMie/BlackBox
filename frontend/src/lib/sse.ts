"use client";

import { getAccessToken, clearTokens } from "@/lib/auth";
import { refreshTokens } from "@/lib/api";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "/api";

export interface SSEEvent {
  event: string;
  data: Record<string, unknown>;
  id?: string;
}

export interface SSEClientOptions {
  onEvent: (event: SSEEvent) => void;
  onError?: (error: Error) => void;
  onClose?: () => void;
  lastEventId?: string;
}

async function getSSEErrorDetail(res: Response, fallback: string) {
  try {
    const jsonSource = typeof res.clone === "function" ? res.clone() : res;
    const data = await jsonSource.json();
    if (data && typeof data === "object" && "detail" in data) {
      const detail = (data as { detail?: unknown }).detail;
      if (typeof detail === "string" && detail.trim()) {
        return detail;
      }
    }
  } catch {
    const text = await res.text().catch(() => "");
    if (text.trim()) {
      return text.trim();
    }
  }
  return fallback;
}

/**
 * 向后端 POST 并消费 SSE 流。
 * 不使用浏览器 EventSource（它只支持 GET），而是用 fetch + ReadableStream + eventsource-parser 解析。
 */
export async function connectSSE(
  path: string,
  body: Record<string, unknown>,
  options: SSEClientOptions,
): Promise<AbortController> {
  const controller = new AbortController();

  const buildHeaders = (): Record<string, string> => {
    const h: Record<string, string> = {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    };
    const t = getAccessToken();
    if (t) h["Authorization"] = `Bearer ${t}`;
    if (options.lastEventId) h["Last-Event-ID"] = options.lastEventId;
    return h;
  };

  try {
    let res = await fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers: buildHeaders(),
      body: JSON.stringify(body),
      signal: controller.signal,
    });

    // 401 时自动刷新 token 并重试一次
    if (res.status === 401) {
      const status = await refreshTokens();
      if (status === "success") {
        res = await fetch(`${API_BASE}${path}`, {
          method: "POST",
          headers: buildHeaders(),
          body: JSON.stringify(body),
          signal: controller.signal,
        });
      } else {
        clearTokens();
      }
    }

    if (!res.ok) {
      const detail = await getSSEErrorDetail(res, "Stream request failed");
      throw new Error(detail || `HTTP ${res.status}`);
    }

    const reader = res.body?.getReader();
    if (!reader) throw new Error("No response body");

    const decoder = new TextDecoder();

    // 异步读取并通过 eventsource-parser 解析 SSE
    (async () => {
      const { createParser } = await import("eventsource-parser");

      const parser = createParser({
        onEvent(event) {
          try {
            const parsed = JSON.parse(event.data);
            options.onEvent({
              event: event.event || "message",
              data: parsed,
              id: event.id || undefined,
            });
          } catch (e) {
            console.warn("[sse] Failed to parse SSE data:", event.event, event.data, e);
          }
        },
        onComment() {
          // sse-starlette 的心跳注释 (: ping)，静默忽略
        },
      });

      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          parser.feed(decoder.decode(value, { stream: true }));
        }
        // 流结束后 flush TextDecoder 残余字节
        parser.feed(decoder.decode());
      } catch (err) {
        if (!controller.signal.aborted) {
          options.onError?.(err instanceof Error ? err : new Error(String(err)));
        }
      } finally {
        options.onClose?.();
      }
    })();
  } catch (err) {
    options.onError?.(err instanceof Error ? err : new Error(String(err)));
    options.onClose?.();
  }

  return controller;
}

/**
 * Subscribe to a GET-based SSE endpoint with auth.
 * Used for endpoints like writeback progress where the server pushes events.
 */
export async function subscribeSSE(
  path: string,
  options: SSEClientOptions,
): Promise<AbortController> {
  const controller = new AbortController();

  const buildHeaders = (): Record<string, string> => {
    const h: Record<string, string> = {
      Accept: "text/event-stream",
    };
    const t = getAccessToken();
    if (t) h["Authorization"] = `Bearer ${t}`;
    return h;
  };

  try {
    let res = await fetch(`${API_BASE}${path}`, {
      method: "GET",
      headers: buildHeaders(),
      signal: controller.signal,
    });

    if (res.status === 401) {
      const status = await refreshTokens();
      if (status === "success") {
        res = await fetch(`${API_BASE}${path}`, {
          method: "GET",
          headers: buildHeaders(),
          signal: controller.signal,
        });
      } else {
        clearTokens();
      }
    }

    if (!res.ok) {
      const detail = await getSSEErrorDetail(res, "SSE subscribe failed");
      throw new Error(detail || `HTTP ${res.status}`);
    }

    const reader = res.body?.getReader();
    if (!reader) throw new Error("No response body");

    const decoder = new TextDecoder();

    (async () => {
      const { createParser } = await import("eventsource-parser");

      const parser = createParser({
        onEvent(event) {
          try {
            const parsed = JSON.parse(event.data);
            options.onEvent({
              event: event.event || "message",
              data: parsed,
              id: event.id || undefined,
            });
          } catch (e) {
            console.warn("[sse] Failed to parse SSE data:", event.event, event.data, e);
          }
        },
        onComment() {
          // heartbeat comments, silently ignore
        },
      });

      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          parser.feed(decoder.decode(value, { stream: true }));
        }
        parser.feed(decoder.decode());
      } catch (err) {
        if (!controller.signal.aborted) {
          options.onError?.(err instanceof Error ? err : new Error(String(err)));
        }
      } finally {
        options.onClose?.();
      }
    })();
  } catch (err) {
    options.onError?.(err instanceof Error ? err : new Error(String(err)));
    options.onClose?.();
  }

  return controller;
}
