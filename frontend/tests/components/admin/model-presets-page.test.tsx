import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const refreshProviders = vi.fn();
const refreshModels = vi.fn();

vi.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, unknown>) =>
    values ? `${key}.${Object.values(values).join(".")}` : key,
}));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));
vi.mock("@/hooks/use-admin-model-providers", () => ({
  useAdminModelProviders: () => ({
    providers: [{ id: "provider-1", provider_key: "openai", display_name: "OpenAI", adapter_kind: "openai", base_url: "https://api.openai.com/v1", key_hint: "sk-...1234", is_enabled: true, is_valid: true, catalog_provider_id: "openai", model_count: 2, created_at: "2026-01-01", updated_at: "2026-01-01" }],
    loading: false,
    error: null,
    refresh: refreshProviders,
  }),
  useAdminModelEntries: () => ({
    models: [{ id: "model-1", provider_config_id: "provider-1", provider_key: "openai", provider_display_name: "OpenAI", name: "GPT-5.6 Sol", model_name: "gpt-5.6-sol", catalog_provider_id: null, catalog_model_id: null, preset_type: "text", max_output_tokens: 65535, capabilities: { temperature: true }, is_enabled: true, is_valid: true, catalog_available: true, input_price_per_million: 4, cache_write_input_price_per_million: 0, cache_read_input_price_per_million: 0, output_price_per_million: 20, created_at: "2026-01-01", updated_at: "2026-01-01" }],
    loading: false,
    error: null,
    refresh: refreshModels,
  }),
  createAdminModelEntry: vi.fn(),
  createAdminModelProvider: vi.fn(),
  deleteAdminModelEntry: vi.fn(),
  deleteAdminModelProvider: vi.fn(),
  updateAdminModelEntry: vi.fn(),
  updateAdminModelProvider: vi.fn(),
  validateAdminModelProvider: vi.fn(),
}));
vi.mock("@/hooks/use-admin-model-catalog", () => ({ useAdminModelCatalog: () => ({ models: [{ provider_id: "openai", provider_name: "OpenAI", name: "Catalog model", model_id: "catalog-model" }], loading: false, error: null, refresh: vi.fn(), syncNow: vi.fn() }) }));
vi.mock("@/hooks/use-admin-model-presets", () => ({ useAdminModelPresets: () => ({ presets: [], loading: false, error: null, refresh: vi.fn() }) }));
vi.mock("@/components/admin/hindsight-environment-section", () => ({ HindsightEnvironmentSection: () => <div /> }));
vi.mock("@/components/admin/model-task-defaults-section", () => ({ ModelTaskDefaultsSection: () => <div /> }));

import AdminModelPresetsPage from "@/app/admin/model-presets/page";
import { createAdminModelEntry } from "@/hooks/use-admin-model-providers";

describe("AdminModelPresetsPage", () => {
  beforeEach(() => { refreshProviders.mockReset(); refreshModels.mockReset(); });

  it("organizes provider credentials and models in one workspace", () => {
    render(<AdminModelPresetsPage />);
    expect(screen.getAllByText("OpenAI").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("GPT-5.6 Sol")).toBeInTheDocument();
    expect(screen.getByText("gpt-5.6-sol")).toBeInTheDocument();
    expect(document.querySelector('input[type="password"]')).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "addModel" })).toBeInTheDocument();
  });

  it("imports by catalog identity so the server owns capability and price mapping", async () => {
    render(<AdminModelPresetsPage />);
    fireEvent.click(screen.getByRole("button", { name: "import" }));
    await waitFor(() => expect(createAdminModelEntry).toHaveBeenCalledWith("provider-1", {
      name: "Catalog model", model_id: "catalog-model", catalog_provider_id: "openai", catalog_model_id: "catalog-model", is_enabled: true,
    }));
  });
});
