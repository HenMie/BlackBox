import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { ErrorBoundary } from "@/components/error-boundary";

function ThrowingChild() {
  throw new Error("render exploded");
}

describe("ErrorBoundary", () => {
  const originalFetch = globalThis.fetch;
  const originalLang = document.documentElement.lang;
  let consoleError: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    localStorage.clear();
    document.documentElement.lang = "zh-CN";
    globalThis.fetch = vi.fn();
    consoleError = vi.spyOn(console, "error").mockImplementation(() => undefined);
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    document.documentElement.lang = originalLang;
    consoleError.mockRestore();
  });

  it("renders localized Chinese fallback and reports diagnostic output when crash reporting fails", async () => {
    localStorage.setItem("blackbox_access_token", "report-token");
    const reportFailure = new Error("crash report endpoint down");
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockRejectedValueOnce(reportFailure);

    render(
      <ErrorBoundary>
        <ThrowingChild />
      </ErrorBoundary>,
    );

    expect(
      screen.getByRole("heading", { name: "页面出现异常" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "重试" })).toBeInTheDocument();

    await waitFor(() => {
      expect(consoleError).toHaveBeenCalledWith(
        "[error-boundary] Failed to report React render crash:",
        reportFailure,
      );
    });
  });

  it("renders English fallback when the document locale is English", () => {
    document.documentElement.lang = "en";

    render(
      <ErrorBoundary>
        <ThrowingChild />
      </ErrorBoundary>,
    );

    expect(
      screen.getByRole("heading", { name: "Something went wrong" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });
});
