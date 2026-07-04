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
      return (
        this.props.fallback || (
          <div className="flex items-center justify-center min-h-screen p-8">
            <div className="text-center space-y-4">
              <h2 className="text-xl font-semibold">Something went wrong</h2>
              <p className="text-muted-foreground">
                {this.state.error?.message || "An unexpected error occurred."}
              </p>
              <button
                type="button"
                className="px-4 py-2 bg-primary text-primary-foreground rounded-md"
                onClick={() => this.setState({ hasError: false })}
              >
                Try again
              </button>
            </div>
          </div>
        )
      );
    }
    return this.props.children;
  }
}
