"use client";

import React from "react";
import { getAccessToken } from "@/lib/auth";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "/api";

interface Props {
  children: React.ReactNode;
  fallback?: React.ReactNode;
}

interface State {
  hasError: boolean;
  error?: Error;
}

export class ErrorBoundary extends React.Component<Props, State> {
  state: State = { hasError: false };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo) {
    const token = getAccessToken();
    if (!token) return;

    void fetch(`${API_BASE}/v1/error-reports`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        level: "error",
        source: "web",
        message: `React render crash: ${error.message}`,
        stack_trace: [
          error.stack || "",
          "--- Component Stack ---",
          info.componentStack || "",
        ].join("\n"),
        path: typeof window !== "undefined" ? window.location.pathname : null,
        context: { source: "error_boundary" },
      }),
    })
      .then((res) => {
        if (!res.ok) {
          console.error(
            "[error-boundary] Failed to report React render crash:",
            `HTTP ${res.status}`,
          );
        }
      })
      .catch((error) => {
        console.error(
          "[error-boundary] Failed to report React render crash:",
          error,
        );
      });
  }

  render() {
    if (this.state.hasError) {
      const isEn =
        typeof document !== "undefined" &&
        document.documentElement.lang.toLowerCase().startsWith("en");
      const title = isEn ? "Something went wrong" : "页面出现异常";
      const fallbackMessage = isEn
        ? "An unexpected error occurred. Please try again."
        : "发生了意外错误，请重试。";
      const retryLabel = isEn ? "Try again" : "重试";

      return (
        this.props.fallback || (
          <div className="flex min-h-screen items-center justify-center p-8">
            <div className="max-w-md space-y-4 text-center">
              <h2 className="text-xl font-semibold">{title}</h2>
              <p className="text-sm text-muted-foreground">
                {this.state.error?.message || fallbackMessage}
              </p>
              <button
                type="button"
                className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground"
                onClick={() => this.setState({ hasError: false })}
              >
                {retryLabel}
              </button>
            </div>
          </div>
        )
      );
    }
    return this.props.children;
  }
}
