import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const refreshProviders = vi.fn();
const refreshModels = vi.fn();
const refreshPresets = vi.fn();
const toastSuccess = vi.fn();
const toastError = vi.fn();
const createAdminModelEntryMock = vi.fn();
const createAdminModelProviderMock = vi.fn();
const decryptAdminModelProviderKeyMock = vi.fn();
const deleteAdminModelEntryMock = vi.fn();
const deleteAdminModelProviderMock = vi.fn();
const discoverAdminModelProviderModelsMock = vi.fn();
const fetchAdminModelPresetImpactMock = vi.fn();
const fetchAdminModelProviderImpactMock = vi.fn();
const matchAdminModelCatalogMock = vi.fn();
const syncCatalogNowMock = vi.fn();
const updateAdminModelEntryMock = vi.fn();
const updateAdminModelProviderMock = vi.fn();
const validateAdminModelProviderMock = vi.fn();
const updateAdminSystemSettingsMock = vi.fn();
const refetchSystemSettingsMock = vi.fn();

type MockProvider = {
  id: string;
  provider_key: string;
  display_name: string;
  adapter_kind: string;
  base_url: string | null;
  key_hint: string | null;
  is_enabled: boolean;
  is_valid: boolean;
  catalog_provider_id: string | null;
  model_count: number;
  created_at: string;
  updated_at: string;
};

const defaultProviders: MockProvider[] = [
  {
    id: "provider-1",
    provider_key: "openai",
    display_name: "OpenAI",
    adapter_kind: "openai",
    base_url: "https://api.openai.com/v1",
    key_hint: "sk-...1234",
    is_enabled: true,
    is_valid: true,
    catalog_provider_id: "openai",
    model_count: 2,
    created_at: "2026-01-01",
    updated_at: "2026-01-01",
  },
];

let mockProviders: MockProvider[] = defaultProviders;
let mockEntries: Array<Record<string, unknown>> = [];
let mockPresetsLoading = false;
let mockPresetsError: string | null = null;

vi.mock("next-intl", () => ({
  useLocale: () => "zh-CN",
  useTranslations: () => (key: string, values?: Record<string, unknown>) =>
    values ? `${key}.${Object.values(values).join(".")}` : key,
}));
vi.mock("sonner", () => ({
  toast: {
    success: (...args: unknown[]) => toastSuccess(...args),
    error: (...args: unknown[]) => toastError(...args),
  },
}));
vi.mock("@/hooks/use-admin", () => ({
  useAdminSystemSettings: () => ({
    data: {
      allow_public_registration: true,
      model_catalog_sync_interval_hours: 24,
      created_at: "2026-01-01",
      updated_at: "2026-01-01",
    },
    loading: false,
    error: "",
    refetch: refetchSystemSettingsMock,
  }),
  updateAdminSystemSettings: (...args: unknown[]) => updateAdminSystemSettingsMock(...args),
}));
vi.mock("@/hooks/use-admin-model-providers", () => ({
  useAdminModelProviders: () => ({
    providers: mockProviders,
    loading: false,
    error: null,
    refresh: refreshProviders,
  }),
  useAdminModelEntries: () => ({
    models: mockEntries,
    loading: false,
    error: null,
    refresh: refreshModels,
  }),
  createAdminModelEntry: (...args: unknown[]) => createAdminModelEntryMock(...args),
  createAdminModelProvider: (...args: unknown[]) => createAdminModelProviderMock(...args),
  decryptAdminModelProviderKey: (...args: unknown[]) => decryptAdminModelProviderKeyMock(...args),
  deleteAdminModelEntry: (...args: unknown[]) => deleteAdminModelEntryMock(...args),
  deleteAdminModelProvider: (...args: unknown[]) => deleteAdminModelProviderMock(...args),
  discoverAdminModelProviderModels: (...args: unknown[]) =>
    discoverAdminModelProviderModelsMock(...args),
  fetchAdminModelPresetImpact: (...args: unknown[]) => fetchAdminModelPresetImpactMock(...args),
  fetchAdminModelProviderImpact: (...args: unknown[]) => fetchAdminModelProviderImpactMock(...args),
  updateAdminModelEntry: (...args: unknown[]) => updateAdminModelEntryMock(...args),
  updateAdminModelProvider: (...args: unknown[]) => updateAdminModelProviderMock(...args),
  validateAdminModelProvider: (...args: unknown[]) => validateAdminModelProviderMock(...args),
}));
vi.mock("@/hooks/use-admin-model-catalog", () => ({
  matchAdminModelCatalog: (...args: unknown[]) => matchAdminModelCatalogMock(...args),
  useAdminModelCatalog: () => ({
    status: {
      schema_version: "1",
      source_url: "https://models.dev/api.json",
      status: "current",
      source_hash: "abc",
      last_attempt_at: "2026-01-01T00:00:00Z",
      last_success_at: "2026-01-01T00:00:00Z",
      error: null,
      provider_count: 28,
      model_count: 245,
    },
    loading: false,
    syncing: false,
    error: null,
    refresh: vi.fn(),
    syncNow: syncCatalogNowMock,
  }),
}));
vi.mock("@/hooks/use-admin-model-presets", () => ({
  useAdminModelPresets: () => ({
    presets: [],
    loading: mockPresetsLoading,
    error: mockPresetsError,
    refresh: refreshPresets,
  }),
}));
vi.mock("@/components/admin/hindsight-environment-section", () => ({
  HindsightEnvironmentSection: () => <div />,
}));
vi.mock("@/components/admin/model-task-defaults-section", () => ({
  ModelTaskDefaultsSection: ({
    presetsVersion,
    presetsLoading,
    presetsError,
  }: {
    presetsVersion: number;
    presetsLoading?: boolean;
    presetsError?: string | null;
  }) => (
    <div>
      <div data-testid="task-defaults-version">{presetsVersion}</div>
      <div data-testid="task-defaults-presets-loading">
        {String(Boolean(presetsLoading))}
      </div>
      <div data-testid="task-defaults-presets-error">{presetsError ?? ""}</div>
    </div>
  ),
}));

import AdminModelPresetsPage from "@/app/admin/model-presets/page";
import { runSessionResets } from "@/lib/session-reset";

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

describe("AdminModelPresetsPage", () => {
  beforeEach(() => {
    mockProviders = defaultProviders;
    mockEntries = [
      {
        id: "model-1",
        provider_config_id: "provider-1",
        provider_key: "openai",
        provider_display_name: "OpenAI",
        name: "GPT-5.6 Terra",
        model_name: "gpt-5.6-terra",
        catalog_provider_id: null,
        catalog_model_id: null,
        preset_type: "text",
        max_output_tokens: 65535,
        capabilities: {
          temperature: true,
          top_p: true,
          top_k: 40,
          thinking: true,
          reasoning_budget: 2048,
          response_format: "json_object",
          reasoning_efforts: ["low", "high"],
        },
        is_enabled: true,
        is_valid: true,
        catalog_available: true,
        input_price_per_million: 4,
        cache_write_input_price_per_million: 0,
        cache_read_input_price_per_million: 0,
        output_price_per_million: 20,
        created_at: "2026-01-01",
        updated_at: "2026-01-01",
      },
    ];
    mockPresetsLoading = false;
    mockPresetsError = null;
    refreshProviders.mockReset().mockResolvedValue(undefined);
    refreshModels.mockReset().mockResolvedValue(undefined);
    refreshPresets.mockReset().mockResolvedValue(undefined);
    toastSuccess.mockReset();
    toastError.mockReset();
    createAdminModelEntryMock.mockReset().mockResolvedValue({});
    createAdminModelProviderMock.mockReset().mockResolvedValue({ id: "provider-2" });
    decryptAdminModelProviderKeyMock.mockReset().mockResolvedValue({
      id: "provider-1",
      api_key: "sk-decrypted-secret",
    });
    deleteAdminModelEntryMock.mockReset().mockResolvedValue({});
    deleteAdminModelProviderMock.mockReset().mockResolvedValue({});
    discoverAdminModelProviderModelsMock.mockReset().mockResolvedValue({
      provider_id: "provider-1",
      models: [],
      matched_count: 0,
      already_added_count: 0,
    });
    matchAdminModelCatalogMock.mockReset().mockResolvedValue({
      auto_match: null,
      suggestions: [],
    });
    syncCatalogNowMock.mockReset().mockResolvedValue(undefined);
    fetchAdminModelPresetImpactMock.mockReset().mockResolvedValue({
      model_entries_count: 0,
      conversations_count: 7,
      user_profiles_count: 2,
      task_defaults_count: 1,
      prompt_templates_count: 0,
    });
    fetchAdminModelProviderImpactMock.mockReset().mockResolvedValue({
      model_entries_count: 3,
      conversations_count: 12,
      user_profiles_count: 4,
      task_defaults_count: 2,
      prompt_templates_count: 0,
    });
    updateAdminModelEntryMock.mockReset().mockResolvedValue({});
    updateAdminModelProviderMock.mockReset().mockResolvedValue({ id: "provider-1" });
    validateAdminModelProviderMock.mockReset();
    updateAdminSystemSettingsMock.mockReset().mockResolvedValue({});
    refetchSystemSettingsMock.mockReset().mockResolvedValue(undefined);
  });

  it("organizes provider credentials, key decrypt, compact catalog sync strip, and model actions without dumping the full catalog", async () => {
    const user = userEvent.setup();
    render(<AdminModelPresetsPage />);
    expect(screen.getAllByText("OpenAI").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("GPT-5.6 Terra")).toBeInTheDocument();
    expect(screen.getByText("gpt-5.6-terra")).toBeInTheDocument();
    expect(document.querySelector('input[type="password"]')).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "fetchModels" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "addModel" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "syncCatalog" })).toBeInTheDocument();

    // Full models.dev catalog search/table dump should not be rendered inline
    expect(screen.queryByPlaceholderText("searchCatalog")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "import" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "decryptStoredKey" }));
    expect(await screen.findByText("sk-decrypted-secret")).toBeInTheDocument();
    expect(decryptAdminModelProviderKeyMock).toHaveBeenCalledWith("provider-1");
  });

  it("fetches remote provider models, shows models.dev card matches, and batch-imports selected entries", async () => {
    const user = userEvent.setup();
    discoverAdminModelProviderModelsMock.mockResolvedValueOnce({
      provider_id: "provider-1",
      matched_count: 1,
      already_added_count: 1,
      models: [
        {
          model_id: "gpt-5.6-terra",
          display_name: "GPT-5.6 Terra",
          owned_by: "openai",
          already_added: true,
          matched_catalog: null,
        },
        {
          model_id: "anthropic/claude-sonnet-4-5-20250929",
          display_name: "Claude Sonnet 4.5",
          owned_by: "anthropic",
          already_added: false,
          matched_catalog: {
            provider_id: "anthropic",
            provider_name: "Anthropic",
            model_id: "claude-sonnet-4-5",
            name: "Claude Sonnet 4.5",
            family: "claude-sonnet",
            preset_type: "text",
            context_window: 200000,
            max_output_tokens: 64000,
            capabilities: { temperature: true, reasoning: true, thinking: true },
            pricing: { input: 3, output: 15, cache_write: 3.75, cache_read: 0.3 },
            metadata: {
              capabilities: { temperature: true, reasoning: true, thinking: true },
              limit: { context: 200000, output: 64000 },
              cost: { input: 3, output: 15, cache_write: 3.75, cache_read: 0.3 },
            },
            match_kind: "normalized",
            score: 880,
          },
        },
        {
          model_id: "deepseek-flash",
          display_name: "deepseek-flash",
          owned_by: "axonhub",
          already_added: false,
          matched_catalog: null,
        },
      ],
    });

    render(<AdminModelPresetsPage />);
    expect(screen.getByTestId("task-defaults-version")).toHaveTextContent("0");

    await user.click(screen.getByRole("button", { name: "fetchModels" }));
    const dialog = await screen.findByRole("dialog");

    await waitFor(() =>
      expect(discoverAdminModelProviderModelsMock).toHaveBeenCalledWith(
        "provider-1",
        expect.objectContaining({ signal: expect.any(AbortSignal) }),
      ),
    );
    expect(
      await within(dialog).findByText("anthropic/claude-sonnet-4-5-20250929"),
    ).toBeInTheDocument();
    expect(within(dialog).getByText("matchedCardBadge")).toBeInTheDocument();
    expect(within(dialog).getAllByText("unmatchedCardBadge").length).toBeGreaterThanOrEqual(1);
    expect(within(dialog).getByText("alreadyAdded")).toBeInTheDocument();

    // Already-added model checkbox is disabled
    expect(
      within(dialog).getByRole("checkbox", { name: "selectModelAria.gpt-5.6-terra" }),
    ).toBeDisabled();

    // Select both unadded models and batch add
    await user.click(within(dialog).getByRole("button", { name: "selectAllVisible" }));
    await user.click(
      within(dialog).getByRole("button", { name: "addSelectedModels.2" }),
    );

    await waitFor(() => expect(createAdminModelEntryMock).toHaveBeenCalledTimes(2));
    expect(createAdminModelEntryMock).toHaveBeenCalledWith("provider-1", {
      name: "Claude Sonnet 4.5",
      model_id: "anthropic/claude-sonnet-4-5-20250929",
      preset_type: "text",
      catalog_provider_id: "anthropic",
      catalog_model_id: "claude-sonnet-4-5",
      is_enabled: true,
    });
    expect(createAdminModelEntryMock).toHaveBeenCalledWith("provider-1", {
      name: "deepseek-flash",
      model_id: "deepseek-flash",
      preset_type: "text",
      is_enabled: true,
    });
    await waitFor(() => expect(refreshPresets).toHaveBeenCalledTimes(1));
    expect(screen.getByTestId("task-defaults-version")).toHaveTextContent("1");
    expect(toastSuccess).toHaveBeenCalledWith("batchImportSuccess.2");
  });

  it("handles partial batch-import failure and supports customizing a discovered model before adding", async () => {
    const user = userEvent.setup();
    const claudeCard = {
      provider_id: "anthropic",
      provider_name: "Anthropic",
      model_id: "claude-sonnet-4-5",
      name: "Claude Sonnet 4.5",
      family: "claude-sonnet",
      preset_type: "text",
      context_window: 200000,
      max_output_tokens: 64000,
      capabilities: { temperature: true, reasoning: true, thinking: true },
      pricing: { input: 3, output: 15, cache_write: 3.75, cache_read: 0.3 },
      metadata: {
        capabilities: { temperature: true, reasoning: true, thinking: true },
        limit: { context: 200000, output: 64000 },
        cost: { input: 3, output: 15, cache_write: 3.75, cache_read: 0.3 },
      },
      match_kind: "normalized",
      score: 880,
    };
    discoverAdminModelProviderModelsMock.mockResolvedValueOnce({
      provider_id: "provider-1",
      matched_count: 1,
      already_added_count: 0,
      models: [
        {
          model_id: "claude-sonnet-4-5-20250929",
          display_name: "Claude Sonnet 4.5",
          owned_by: "anthropic",
          already_added: false,
          matched_catalog: claudeCard,
        },
        {
          model_id: "custom-model-2",
          display_name: "custom-model-2",
          owned_by: "custom",
          already_added: false,
          matched_catalog: null,
        },
      ],
    });
    createAdminModelEntryMock
      .mockResolvedValueOnce({})
      .mockRejectedValueOnce(new Error("duplicate model"));

    render(<AdminModelPresetsPage />);
    await user.click(screen.getByRole("button", { name: "fetchModels" }));
    const dialog = await screen.findByRole("dialog");
    expect(
      await within(dialog).findByText("claude-sonnet-4-5-20250929"),
    ).toBeInTheDocument();

    await user.click(within(dialog).getByRole("button", { name: "selectAllVisible" }));
    await user.click(
      within(dialog).getByRole("button", { name: "addSelectedModels.2" }),
    );

    await waitFor(() =>
      expect(toastError).toHaveBeenCalledWith("batchImportPartial.1.1"),
    );
    // Dialog stays open with failed model still selectable and succeeded model marked added
    expect(
      within(dialog).getByRole("checkbox", {
        name: "selectModelAria.claude-sonnet-4-5-20250929",
      }),
    ).toBeDisabled();
    expect(
      within(dialog).getByRole("button", { name: "addSelectedModels.1" }),
    ).toBeEnabled();

    // Clicking editBeforeAdd on the remaining unadded model opens Add Model prefilled
    await user.click(within(dialog).getByRole("button", { name: "editBeforeAdd" }));
    const modelDialog = await screen.findByRole("dialog");
    expect(within(modelDialog).getByLabelText("modelId")).toHaveValue(
      "custom-model-2",
    );
  });

  it("auto-matches models.dev card on manual model entry, prefills specs, and preserves the entered model_id", async () => {
    const user = userEvent.setup();
    matchAdminModelCatalogMock.mockResolvedValue({
      auto_match: {
        provider_id: "anthropic",
        provider_name: "Anthropic",
        model_id: "claude-sonnet-4-5",
        name: "Claude Sonnet 4.5",
        family: "claude-sonnet",
        preset_type: "text",
        context_window: 200000,
        max_output_tokens: 64000,
        capabilities: {
          temperature: true,
          top_p: false,
          reasoning: true,
          thinking: true,
          reasoning_efforts: ["low", "medium", "high"],
        },
        pricing: { input: 3, output: 15, cache_write: 3.75, cache_read: 0.3 },
        metadata: {
          capabilities: {
            temperature: true,
            top_p: false,
            reasoning: true,
            thinking: true,
            reasoning_efforts: ["low", "medium", "high"],
          },
          limit: { context: 200000, output: 64000 },
          cost: { input: 3, output: 15, cache_write: 3.75, cache_read: 0.3 },
        },
        match_kind: "normalized",
        score: 880,
      },
      suggestions: [],
    });

    render(<AdminModelPresetsPage />);
    await user.click(screen.getByRole("button", { name: "addModel" }));
    const dialog = await screen.findByRole("dialog");

    await user.type(
      within(dialog).getByLabelText("modelId"),
      "claude-sonnet-4-5-20250929",
    );

    await waitFor(() =>
      expect(matchAdminModelCatalogMock).toHaveBeenCalledWith(
        "claude-sonnet-4-5-20250929",
        expect.objectContaining({ providerHint: "openai" }),
      ),
    );

    expect(
      await within(dialog).findByText("matchedCardBanner.Anthropic.Claude Sonnet 4.5"),
    ).toBeInTheDocument();
    expect(within(dialog).getByLabelText("modelId")).toHaveValue(
      "claude-sonnet-4-5-20250929",
    );
    expect(within(dialog).getByLabelText("modelDisplayName")).toHaveValue(
      "Claude Sonnet 4.5",
    );
    expect(within(dialog).getByLabelText("maxOutputTokens")).toHaveValue(64000);
    expect(within(dialog).getByLabelText("inputPrice")).toHaveValue(3);
    expect(within(dialog).getByLabelText("outputPrice")).toHaveValue(15);
    expect(within(dialog).getByLabelText("cacheWritePrice")).toHaveValue(3.75);
    expect(within(dialog).getByLabelText("cacheReadPrice")).toHaveValue(0.3);
    expect(within(dialog).getByLabelText("reasoningEfforts")).toHaveValue(
      "low, medium, high",
    );

    await user.click(within(dialog).getByRole("button", { name: "save" }));
    await waitFor(() =>
      expect(createAdminModelEntryMock).toHaveBeenCalledWith("provider-1", {
        name: "Claude Sonnet 4.5",
        model_id: "claude-sonnet-4-5-20250929",
        preset_type: "text",
        catalog_provider_id: "anthropic",
        catalog_model_id: "claude-sonnet-4-5",
        is_enabled: true,
      }),
    );
  });

  it("lets admins pick a suggested models.dev card or unlink it before saving, and protects edit-mode values until explicitly applied", async () => {
    const user = userEvent.setup();
    const geminiCard = {
      provider_id: "google",
      provider_name: "Google",
      model_id: "gemini-2.5-pro",
      name: "Gemini 2.5 Pro",
      family: "gemini",
      preset_type: "text",
      context_window: 1000000,
      max_output_tokens: 65536,
      capabilities: { temperature: true, reasoning: true, thinking: true },
      pricing: { input: 1.25, output: 10 },
      metadata: {
        capabilities: { temperature: true, reasoning: true, thinking: true },
        limit: { context: 1000000, output: 65536 },
        cost: { input: 1.25, output: 10 },
      },
      match_kind: "suggestion",
      score: 600,
    };
    matchAdminModelCatalogMock.mockResolvedValueOnce({
      auto_match: null,
      suggestions: [geminiCard],
    });

    render(<AdminModelPresetsPage />);
    await user.click(screen.getByRole("button", { name: "addModel" }));
    const dialog = await screen.findByRole("dialog");

    await user.type(within(dialog).getByLabelText("modelId"), "gemini-2.5");
    const suggestionButton = await within(dialog).findByRole("button", {
      name: /Gemini 2\.5 Pro/i,
    });
    await user.click(suggestionButton);

    expect(within(dialog).getByLabelText("modelId")).toHaveValue("gemini-2.5-pro");
    expect(within(dialog).getByLabelText("modelDisplayName")).toHaveValue(
      "Gemini 2.5 Pro",
    );
    expect(within(dialog).getByLabelText("maxOutputTokens")).toHaveValue(65536);

    // Unlink card so it saves as manual without catalog_provider_id
    await user.click(within(dialog).getByRole("button", { name: "unlinkCatalogCard" }));
    await user.click(within(dialog).getByRole("button", { name: "save" }));
    await waitFor(() => expect(createAdminModelEntryMock).toHaveBeenCalledTimes(1));
    expect(createAdminModelEntryMock.mock.calls[0][1]).not.toHaveProperty(
      "catalog_provider_id",
    );

    // Edit mode: matching card prompts instead of overwriting existing values silently
    matchAdminModelCatalogMock.mockResolvedValueOnce({
      auto_match: { ...geminiCard, match_kind: "exact", score: 960 },
      suggestions: [],
    });
    await user.click(screen.getByRole("button", { name: "editModel.GPT-5.6 Terra" }));
    const editDialog = await screen.findByRole("dialog");
    await user.click(within(editDialog).getByRole("button", { name: "matchCatalogCard" }));

    expect(
      await within(editDialog).findByText("suggestedCardDetected.Google.Gemini 2.5 Pro"),
    ).toBeInTheDocument();
    // Original maxOutputTokens (65535) untouched until user clicks applyCatalogCard
    expect(within(editDialog).getByLabelText("maxOutputTokens")).toHaveValue(65535);
    await user.click(within(editDialog).getByRole("button", { name: "applyCatalogCard" }));
    expect(within(editDialog).getByLabelText("maxOutputTokens")).toHaveValue(65536);
  });

  it("blocks stale in-flight discovery responses on session reset and disables fetchModels for novelai", async () => {
    const user = userEvent.setup();
    const pendingDiscovery = createDeferred<{
      provider_id: string;
      models: Array<Record<string, unknown>>;
      matched_count: number;
      already_added_count: number;
    }>();
    discoverAdminModelProviderModelsMock.mockReturnValueOnce(
      pendingDiscovery.promise,
    );
    mockProviders = [
      defaultProviders[0],
      {
        ...defaultProviders[0],
        id: "provider-novelai",
        provider_key: "novelai",
        display_name: "NovelAI",
        adapter_kind: "novelai",
      },
    ];

    render(<AdminModelPresetsPage />);
    await user.click(screen.getByRole("button", { name: "fetchModels" }));
    expect(await screen.findByRole("dialog")).toBeInTheDocument();

    act(() => runSessionResets());
    await waitFor(() =>
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
    );

    await act(async () => {
      pendingDiscovery.resolve({
        provider_id: "provider-1",
        matched_count: 0,
        already_added_count: 0,
        models: [
          {
            model_id: "leaked-session-model",
            display_name: "leaked-session-model",
            owned_by: null,
            already_added: false,
            matched_catalog: null,
          },
        ],
      });
      await pendingDiscovery.promise;
    });
    expect(screen.queryByText("leaked-session-model")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /NovelAI/i }));
    expect(screen.getByRole("button", { name: "fetchModels" })).toBeDisabled();
  });

  it("uses AlertDialog instead of window.confirm when deleting providers and models", async () => {
    const user = userEvent.setup();
    const confirmSpy = vi.spyOn(window, "confirm");
    render(<AdminModelPresetsPage />);

    await user.click(screen.getByRole("button", { name: "deleteProvider" }));
    expect(confirmSpy).not.toHaveBeenCalled();
    expect(deleteAdminModelProviderMock).not.toHaveBeenCalled();

    const providerDialog = await screen.findByRole("alertdialog");
    expect(within(providerDialog).getByText("deleteConfirm.OpenAI")).toBeInTheDocument();
    expect(await within(providerDialog).findByText("impactModelEntries.3")).toBeInTheDocument();
    expect(within(providerDialog).getByText("impactConversations.12")).toBeInTheDocument();
    expect(within(providerDialog).getByText("impactUserProfiles.4")).toBeInTheDocument();
    expect(within(providerDialog).getByText("impactTaskDefaults.2")).toBeInTheDocument();
    expect(within(providerDialog).getByText("impactPromptTemplates.0")).toBeInTheDocument();
    await user.click(within(providerDialog).getByRole("button", { name: "delete" }));
    await waitFor(() => expect(deleteAdminModelProviderMock).toHaveBeenCalledWith("provider-1"));

    await user.click(screen.getByRole("button", { name: "deleteModel.GPT-5.6 Terra" }));
    expect(confirmSpy).not.toHaveBeenCalled();
    expect(deleteAdminModelEntryMock).not.toHaveBeenCalled();

    const modelDialog = await screen.findByRole("alertdialog");
    expect(within(modelDialog).getByText("modelDeleteConfirm.GPT-5.6 Terra")).toBeInTheDocument();
    expect(await within(modelDialog).findByText("impactConversations.7")).toBeInTheDocument();
    expect(within(modelDialog).getByText("impactTaskDefaults.1")).toBeInTheDocument();
    await user.click(within(modelDialog).getByRole("button", { name: "delete" }));
    await waitFor(() =>
      expect(deleteAdminModelEntryMock).toHaveBeenCalledWith("provider-1", "model-1"),
    );

    confirmSpy.mockRestore();
  });

  it("reports invalid extensions JSON without trapping the model save button in loading", async () => {
    const user = userEvent.setup();
    render(<AdminModelPresetsPage />);

    await user.click(screen.getByRole("button", { name: "addModel" }));
    const dialog = await screen.findByRole("dialog");

    expect(within(dialog).getByLabelText("topK")).toBeInTheDocument();
    expect(within(dialog).getByLabelText("reasoningBudget")).toBeInTheDocument();
    expect(within(dialog).getByLabelText("responseFormat")).toBeInTheDocument();
    expect(within(dialog).getByLabelText("providerExtensionsJson")).toBeInTheDocument();
    expect(within(dialog).getByLabelText("cacheWritePrice")).toBeInTheDocument();
    expect(within(dialog).getByLabelText("cacheReadPrice")).toBeInTheDocument();
    expect(within(dialog).getByText("parallelToolCalls")).toBeInTheDocument();

    await user.type(within(dialog).getByLabelText("modelDisplayName"), "GPT-5.6 Terra");
    await user.type(within(dialog).getByLabelText("modelId"), "gpt-5.6-terra");

    const extensionsField = within(dialog).getByLabelText("providerExtensionsJson");
    fireEvent.change(extensionsField, { target: { value: "{invalid json" } });

    const saveButton = within(dialog).getByRole("button", { name: "save" });
    await user.click(saveButton);

    expect(await within(dialog).findByRole("alert")).toHaveTextContent("invalidExtensionsJson");
    expect(extensionsField).toHaveAttribute(
      "aria-describedby",
      "model-provider-extensions-error",
    );
    expect(toastError).toHaveBeenCalledWith("invalidExtensionsJson");
    expect(createAdminModelEntryMock).not.toHaveBeenCalled();
    expect(saveButton).not.toBeDisabled();

    fireEvent.change(extensionsField, { target: { value: '{"tier":"fast"}' } });
    await user.click(saveButton);

    await waitFor(() => expect(createAdminModelEntryMock).toHaveBeenCalledTimes(1));
  });

  it("tracks savingProvider state during inline provider save", async () => {
    const user = userEvent.setup();
    const saveRequest = createDeferred<{ id: string }>();
    updateAdminModelProviderMock.mockReturnValueOnce(saveRequest.promise);

    render(<AdminModelPresetsPage />);

    const saveButton = screen.getAllByRole("button", { name: "save" })[0];
    await user.click(saveButton);

    await waitFor(() => expect(saveButton).toBeDisabled());

    await act(async () => {
      saveRequest.resolve({ id: "provider-1" });
      await saveRequest.promise;
    });

    await waitFor(() => expect(saveButton).not.toBeDisabled());
    expect(toastSuccess).toHaveBeenCalledWith("saved");
  });

  it("sends minimal provider PATCH on display_name/is_enabled edits and explicit null when clearing base_url", async () => {
    const user = userEvent.setup();
    render(<AdminModelPresetsPage />);

    const displayNameInput = screen.getByLabelText("displayName");
    await user.clear(displayNameInput);
    await user.type(displayNameInput, "OpenAI Production");

    const enabledCheckbox = screen.getByRole("checkbox", { name: "enabled" });
    await user.click(enabledCheckbox);

    const saveButton = screen.getAllByRole("button", { name: "save" })[0];
    await user.click(saveButton);

    await waitFor(() =>
      expect(updateAdminModelProviderMock).toHaveBeenCalledWith("provider-1", {
        display_name: "OpenAI Production",
        is_enabled: false,
      }),
    );
    expect(refreshModels).toHaveBeenCalledTimes(1);

    updateAdminModelProviderMock.mockClear();

    const baseUrlInput = screen.getByLabelText("baseUrl");
    await user.clear(baseUrlInput);
    await user.click(saveButton);

    await waitFor(() =>
      expect(updateAdminModelProviderMock).toHaveBeenCalledWith("provider-1", {
        display_name: "OpenAI Production",
        is_enabled: false,
        base_url: null,
      }),
    );
  });

  it("sends explicit null capability keys when clearing top_k, reasoning_budget, and response_format", async () => {
    const user = userEvent.setup();
    render(<AdminModelPresetsPage />);

    await user.click(screen.getByRole("button", { name: "editModel.GPT-5.6 Terra" }));
    const dialog = await screen.findByRole("dialog");

    const topKInput = within(dialog).getByLabelText("topK");
    const reasoningBudgetInput = within(dialog).getByLabelText("reasoningBudget");
    const responseFormatInput = within(dialog).getByLabelText("responseFormat");

    expect(topKInput).toHaveValue(40);
    expect(reasoningBudgetInput).toHaveValue(2048);
    expect(responseFormatInput).toHaveValue("json_object");

    await user.clear(topKInput);
    await user.clear(reasoningBudgetInput);
    await user.clear(responseFormatInput);

    await user.click(within(dialog).getByRole("button", { name: "save" }));

    await waitFor(() =>
      expect(updateAdminModelEntryMock).toHaveBeenCalledWith(
        "provider-1",
        "model-1",
        expect.objectContaining({
          capabilities: expect.objectContaining({
            top_k: null,
            reasoning_budget: null,
            response_format: null,
            reasoning_efforts: ["low", "high"],
          }),
        }),
      ),
    );
  });

  it("rejects non-integer, zero, and negative max_output_tokens client-side before submitting", async () => {
    const user = userEvent.setup();
    render(<AdminModelPresetsPage />);

    await user.click(screen.getByRole("button", { name: "addModel" }));
    const dialog = await screen.findByRole("dialog");

    await user.type(within(dialog).getByLabelText("modelDisplayName"), "GPT-5.6 Mini");
    await user.type(within(dialog).getByLabelText("modelId"), "gpt-5.6-mini");

    const maxTokensInput = within(dialog).getByLabelText("maxOutputTokens");
    const saveButton = within(dialog).getByRole("button", { name: "save" });

    for (const badValue of ["100.5", "0", "-10"]) {
      toastError.mockClear();
      fireEvent.change(maxTokensInput, { target: { value: badValue } });
      await user.click(saveButton);

      expect(await within(dialog).findByRole("alert")).toHaveTextContent("invalidMaxOutputTokens");
      expect(maxTokensInput).toHaveAttribute("aria-invalid", "true");
      expect(maxTokensInput).toHaveAttribute(
        "aria-describedby",
        "model-max-output-tokens-error",
      );
      expect(toastError).toHaveBeenCalledWith("invalidMaxOutputTokens");
      expect(createAdminModelEntryMock).not.toHaveBeenCalled();
      expect(saveButton).not.toBeDisabled();
    }

    fireEvent.change(maxTokensInput, { target: { value: "8192" } });
    await user.click(saveButton);

    await waitFor(() =>
      expect(createAdminModelEntryMock).toHaveBeenCalledWith(
        "provider-1",
        expect.objectContaining({ max_output_tokens: 8192 }),
      ),
    );
  });

  it("prevents a stale decrypt response from leaking into another provider when switching mid-flight", async () => {
    const user = userEvent.setup();
    mockProviders = [
      ...defaultProviders,
      {
        id: "provider-2",
        provider_key: "claude",
        display_name: "Claude",
        adapter_kind: "claude",
        base_url: "https://api.anthropic.com/v1",
        key_hint: "sk-ant-...5678",
        is_enabled: true,
        is_valid: true,
        catalog_provider_id: "anthropic",
        model_count: 1,
        created_at: "2026-01-01",
        updated_at: "2026-01-01",
      },
    ];
    const providerOneDecrypt = createDeferred<{ id: string; api_key: string }>();
    decryptAdminModelProviderKeyMock.mockReturnValueOnce(providerOneDecrypt.promise);

    render(<AdminModelPresetsPage />);

    await user.click(screen.getByRole("button", { name: "decryptStoredKey" }));
    expect(decryptAdminModelProviderKeyMock).toHaveBeenCalledWith("provider-1");

    await user.click(screen.getByRole("button", { name: /Claude/i }));
    expect(screen.getByRole("button", { name: "decryptStoredKey" })).toBeEnabled();

    await act(async () => {
      providerOneDecrypt.resolve({
        id: "provider-1",
        api_key: "sk-provider-1-secret-must-not-leak",
      });
      await providerOneDecrypt.promise;
    });

    expect(
      screen.queryByText("sk-provider-1-secret-must-not-leak"),
    ).not.toBeInTheDocument();
  });

  it("wipes revealed secrets, unsaved drafts, dialogs, and blocks in-flight decrypt on session reset", async () => {
    const user = userEvent.setup();
    const pendingDecrypt = createDeferred<{ id: string; api_key: string }>();
    decryptAdminModelProviderKeyMock
      .mockResolvedValueOnce({ id: "provider-1", api_key: "sk-active-session-key" })
      .mockReturnValueOnce(pendingDecrypt.promise);

    render(<AdminModelPresetsPage />);

    await user.click(screen.getByRole("button", { name: "decryptStoredKey" }));
    expect(await screen.findByText("sk-active-session-key")).toBeInTheDocument();

    const apiKeyInput = screen.getByLabelText("apiKey");
    await user.type(apiKeyInput, "sk-unsaved-draft");
    expect(apiKeyInput).toHaveValue("sk-unsaved-draft");

    await user.click(screen.getByRole("button", { name: "addProvider" }));
    expect(await screen.findByRole("dialog")).toBeInTheDocument();

    act(() => runSessionResets());

    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
    expect(screen.queryByText("sk-active-session-key")).not.toBeInTheDocument();
    expect(screen.getByLabelText("apiKey")).toHaveValue("");

    await user.click(screen.getByRole("button", { name: "decryptStoredKey" }));
    act(() => runSessionResets());

    await act(async () => {
      pendingDecrypt.resolve({
        id: "provider-1",
        api_key: "sk-previous-admin-secret",
      });
      await pendingDecrypt.promise;
    });

    expect(
      screen.queryByText("sk-previous-admin-secret"),
    ).not.toBeInTheDocument();
  });

  it("forwards presetsLoading and presetsError to ModelTaskDefaultsSection", () => {
    mockPresetsLoading = true;
    mockPresetsError = "preset registry offline";

    render(<AdminModelPresetsPage />);

    expect(
      screen.getByTestId("task-defaults-presets-loading"),
    ).toHaveTextContent("true");
    expect(
      screen.getByTestId("task-defaults-presets-error"),
    ).toHaveTextContent("preset registry offline");
  });

  it("invalidates an in-flight stored-key decrypt when saving a replacement API key", async () => {
    const user = userEvent.setup();
    const staleDecrypt = createDeferred<{ id: string; api_key: string }>();
    decryptAdminModelProviderKeyMock.mockReturnValueOnce(staleDecrypt.promise);

    render(<AdminModelPresetsPage />);

    await user.click(screen.getByRole("button", { name: "decryptStoredKey" }));
    expect(decryptAdminModelProviderKeyMock).toHaveBeenCalledWith("provider-1");

    const apiKeyInput = screen.getByLabelText("apiKey");
    await user.type(apiKeyInput, "sk-brand-new-replacement");
    await user.click(screen.getAllByRole("button", { name: "save" })[0]);

    await waitFor(() => expect(toastSuccess).toHaveBeenCalledWith("saved"));
    expect(screen.getByRole("button", { name: "decryptStoredKey" })).toBeEnabled();

    await act(async () => {
      staleDecrypt.resolve({ id: "provider-1", api_key: "sk-stale-old-key" });
      await staleDecrypt.promise;
    });

    expect(screen.queryByText("sk-stale-old-key")).not.toBeInTheDocument();
  });

  it("renders dual-channel provider statuses, compact catalog status, and extended capabilities", async () => {
    const user = userEvent.setup();
    mockProviders = [
      { ...defaultProviders[0], is_enabled: true, is_valid: true },
      { ...defaultProviders[0], id: "provider-2", display_name: "Unverified Co", is_enabled: true, is_valid: false },
      { ...defaultProviders[0], id: "provider-3", display_name: "Disabled Co", is_enabled: false, is_valid: true },
    ];
    mockEntries = [
      {
        ...mockEntries[0],
        catalog_provider_id: "openai",
        catalog_model_id: "catalog-model",
      },
    ];
    validateAdminModelProviderMock.mockResolvedValueOnce({
      id: "provider-2",
      is_valid: false,
      message: "unauthorized",
    });

    render(<AdminModelPresetsPage />);

    // Dual-channel text badges visible without relying on color dots
    expect(screen.getAllByText("valid").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText("unverified")).toBeInTheDocument();
    expect(screen.getByText("statusDisabled")).toBeInTheDocument();

    // Extended capability badges on model row
    expect(screen.getByText("top_p")).toBeInTheDocument();
    expect(screen.getByText("thinking")).toBeInTheDocument();
    expect(screen.getByText("efforts:low/high")).toBeInTheDocument();

    // Compact models.dev status summary rendered without full catalog dump
    expect(
      screen.getByText(/catalogStatusSummary\.catalogStatus_current\.28\.245/),
    ).toBeInTheDocument();

    // Failed validation upgrades status badge from unverified -> statusInvalid
    await user.click(screen.getByRole("button", { name: /Unverified Co/i }));
    await user.click(screen.getByRole("button", { name: "validate" }));
    await waitFor(() => expect(screen.getAllByText("statusInvalid").length).toBeGreaterThanOrEqual(2));
  });

  it("rejects non-positive-integer top_k and reasoning_budget values before saving a model", async () => {
    const user = userEvent.setup();
    render(<AdminModelPresetsPage />);

    await user.click(screen.getByRole("button", { name: "editModel.GPT-5.6 Terra" }));
    const dialog = await screen.findByRole("dialog");

    const topKInput = within(dialog).getByLabelText("topK");
    const reasoningBudgetInput = within(dialog).getByLabelText("reasoningBudget");

    fireEvent.change(topKInput, { target: { value: "0" } });
    await user.click(within(dialog).getByRole("button", { name: "save" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("invalidTopK");
    expect(topKInput).toHaveAttribute("aria-invalid", "true");
    expect(toastError).toHaveBeenCalledWith("invalidTopK");
    expect(updateAdminModelEntryMock).not.toHaveBeenCalled();

    fireEvent.change(topKInput, { target: { value: "40" } });
    fireEvent.change(reasoningBudgetInput, { target: { value: "1.5" } });
    await user.click(within(dialog).getByRole("button", { name: "save" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent(
      "invalidReasoningBudget",
    );
    expect(reasoningBudgetInput).toHaveAttribute("aria-invalid", "true");
    expect(toastError).toHaveBeenCalledWith("invalidReasoningBudget");
    expect(updateAdminModelEntryMock).not.toHaveBeenCalled();
  });
});
