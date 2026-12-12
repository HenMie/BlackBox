import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { HindsightEnvironmentSection } from "@/components/admin/hindsight-environment-section";

const mocks = vi.hoisted(() => ({
  config: {
    version: "0.9.1",
    configuration_source: "environment" as const,
    changes_require_restart: true,
    fail_on_extraction_errors: true,
    runtime_status: "healthy",
    llm: {
      enabled: true,
      provider: "openai",
      model: "gpt-5.6-terra",
      base_url: "https://api.openai.com/v1",
      credential_status: "configured" as const,
    },
    embeddings: {
      enabled: true,
      provider: "openai",
      model: "text-embedding-3-small",
      base_url: "https://embeddings.example.com/v1",
      credential_status: "configured" as const,
    },
    reranker: {
      enabled: true,
      provider: "cohere",
      model: "rerank-multilingual-v3.0",
      base_url: "https://reranker.example.com/v1/rerank",
      credential_status: "configured" as const,
    },
  },
  error: "",
  loading: false,
  refresh: vi.fn(),
}));

vi.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
}));

vi.mock("@/hooks/use-admin-hindsight-config", () => ({
  useAdminHindsightConfig: () => ({
    config: mocks.config,
    loading: mocks.loading,
    error: mocks.error,
    refresh: mocks.refresh,
  }),
}));

describe("HindsightEnvironmentSection", () => {
  beforeEach(() => {
    mocks.error = "";
    mocks.loading = false;
    mocks.refresh.mockReset().mockResolvedValue(undefined);
  });

  it("shows environment-owned model configuration without exposing a secret", () => {
    render(<HindsightEnvironmentSection />);

    expect(screen.getByText("hindsightTitle")).toBeInTheDocument();
    expect(screen.getByText("gpt-5.6-terra")).toBeInTheDocument();
    expect(screen.getByText("text-embedding-3-small")).toBeInTheDocument();
    expect(screen.getByText("rerank-multilingual-v3.0")).toBeInTheDocument();
    expect(screen.getAllByText("hindsightCredentialConfigured")).toHaveLength(3);
    expect(screen.getByText("hindsightRestartRequired")).toBeInTheDocument();
    expect(screen.queryByText(/secret|api.?key/i)).not.toBeInTheDocument();
  });

  it("keeps the upstream error visible and offers a retry", async () => {
    const user = userEvent.setup();
    mocks.error = "Hindsight request failed";

    render(<HindsightEnvironmentSection />);

    expect(screen.getByRole("alert")).toHaveTextContent("Hindsight request failed");
    await user.click(screen.getByRole("button", { name: "hindsightRefresh" }));
    expect(mocks.refresh).toHaveBeenCalledTimes(1);
  });

  it("uses shared health semantics across ok, ready, and degraded runtime statuses", () => {
    const previousStatus = mocks.config.runtime_status;
    try {
      for (const status of ["ok", "ready", "OK"]) {
        mocks.config.runtime_status = status;
        const { unmount } = render(<HindsightEnvironmentSection />);
        expect(screen.getByText("hindsightHealthy")).toBeInTheDocument();
        unmount();
      }

      mocks.config.runtime_status = "degraded";
      const { unmount } = render(<HindsightEnvironmentSection />);
      expect(screen.queryByText("hindsightHealthy")).not.toBeInTheDocument();
      expect(screen.getByText("degraded")).toBeInTheDocument();
      unmount();

      mocks.config.runtime_status = "   ";
      render(<HindsightEnvironmentSection />);
      expect(screen.getByText("friendly.unknown")).toBeInTheDocument();
    } finally {
      mocks.config.runtime_status = previousStatus;
    }
  });
});
