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

/**
 * 向后端 POST 并消费 SSE 流。
 * 不使用浏览器 EventSource（它只支持 GET），而是用 fetch + ReadableStream 手动解析。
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
      const err = await res.json().catch(() => ({ detail: "Stream request failed" }));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }

    const reader = res.body?.getReader();
    if (!reader) throw new Error("No response body");

    const decoder = new TextDecoder();
    let buffer = "";

    // 异步读取并解析 SSE
    (async () => {
      let currentEvent = "";
      let currentData = "";
      let currentId = "";

      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          // 兼容 \r\n 和 \n 换行
          const lines = buffer.replace(/\r\n/g, "\n").split("\n");
          buffer = lines.pop() || "";

          for (const rawLine of lines) {
            const line = rawLine.trimEnd();
            if (line.startsWith("event: ")) {
              currentEvent = line.slice(7).trim();
            } else if (line.startsWith("data: ")) {
              currentData = line.slice(6);
            } else if (line.startsWith("id: ")) {
              currentId = line.slice(4).trim();
            } else if (line === "" && currentEvent && currentData) {
              // 空行 = 事件结束
              try {
                const parsed = JSON.parse(currentData);
                options.onEvent({
                  event: currentEvent,
                  data: parsed,
                  id: currentId || undefined,
                });
              } catch {
                // 忽略解析失败
              }
              currentEvent = "";
              currentData = "";
              currentId = "";
            }
          }
        }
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
