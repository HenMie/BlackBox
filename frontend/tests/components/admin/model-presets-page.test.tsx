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
const updateAdminModelEntryMock = vi.fn();
const updateAdminModelProviderMock = vi.fn();
const validateAdminModelProviderMock = vi.fn();
const updateAdminSystemSettingsMock = vi.fn();
const refetchSystemSettingsMock = vi.fn();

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
    providers: [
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
    ],
    loading: false,
    error: null,
    refresh: refreshProviders,
  }),
  useAdminModelEntries: () => ({
    models: [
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
          top_k: 40,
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
    ],
    loading: false,
    error: null,
    refresh: refreshModels,
  }),
  createAdminModelEntry: (...args: unknown[]) => createAdminModelEntryMock(...args),
  createAdminModelProvider: (...args: unknown[]) => createAdminModelProviderMock(...args),
  decryptAdminModelProviderKey: (...args: unknown[]) => decryptAdminModelProviderKeyMock(...args),
  deleteAdminModelEntry: (...args: unknown[]) => deleteAdminModelEntryMock(...args),
  deleteAdminModelProvider: (...args: unknown[]) => deleteAdminModelProviderMock(...args),
  updateAdminModelEntry: (...args: unknown[]) => updateAdminModelEntryMock(...args),
  updateAdminModelProvider: (...args: unknown[]) => updateAdminModelProviderMock(...args),
  validateAdminModelProvider: (...args: unknown[]) => validateAdminModelProviderMock(...args),
}));
vi.mock("@/hooks/use-admin-model-catalog", () => ({
  useAdminModelCatalog: () => ({
    status: {
      schema_version: "1",
      source_url: "https://models.dev/api.json",
      status: "current",
      source_hash: "abc",
      last_attempt_at: "2026-01-01T00:00:00Z",
      last_success_at: "2026-01-01T00:00:00Z",
      error: null,
      provider_count: 1,
      model_count: 1,
    },
    providers: [{ provider_id: "openai", name: "OpenAI", api_url: null }],
    models: [{ provider_id: "openai", provider_name: "OpenAI", name: "Catalog model", model_id: "catalog-model" }],
    loading: false,
    syncing: false,
    error: null,
    refresh: vi.fn(),
    syncNow: vi.fn().mockResolvedValue(undefined),
  }),
}));
vi.mock("@/hooks/use-admin-model-presets", () => ({
  useAdminModelPresets: () => ({ presets: [], loading: false, error: null, refresh: refreshPresets }),
}));
vi.mock("@/components/admin/hindsight-environment-section", () => ({
  HindsightEnvironmentSection: () => <div />,
}));
vi.mock("@/components/admin/model-task-defaults-section", () => ({
  ModelTaskDefaultsSection: ({ presetsVersion }: { presetsVersion: number }) => (
    <div data-testid="task-defaults-version">{presetsVersion}</div>
  ),
}));

import AdminModelPresetsPage from "@/app/admin/model-presets/page";

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

describe("AdminModelPresetsPage", () => {
  beforeEach(() => {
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
    updateAdminModelEntryMock.mockReset().mockResolvedValue({});
    updateAdminModelProviderMock.mockReset().mockResolvedValue({ id: "provider-1" });
    validateAdminModelProviderMock.mockReset();
    updateAdminSystemSettingsMock.mockReset().mockResolvedValue({});
    refetchSystemSettingsMock.mockReset().mockResolvedValue(undefined);
  });

  it("organizes provider credentials, key decrypt, catalog status, and models in one workspace", async () => {
    const user = userEvent.setup();
    render(<AdminModelPresetsPage />);
    expect(screen.getAllByText("OpenAI").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("GPT-5.6 Terra")).toBeInTheDocument();
    expect(screen.getByText("gpt-5.6-terra")).toBeInTheDocument();
    expect(document.querySelector('input[type="password"]')).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "addModel" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "decryptStoredKey" }));
    expect(await screen.findByText("sk-decrypted-secret")).toBeInTheDocument();
    expect(decryptAdminModelProviderKeyMock).toHaveBeenCalledWith("provider-1");
  });

  it("imports by catalog identity and refreshes presets for task defaults", async () => {
    render(<AdminModelPresetsPage />);
    expect(screen.getByTestId("task-defaults-version")).toHaveTextContent("0");
    fireEvent.click(screen.getByRole("button", { name: "import" }));
    await waitFor(() =>
      expect(createAdminModelEntryMock).toHaveBeenCalledWith("provider-1", {
        name: "Catalog model",
        model_id: "catalog-model",
        catalog_provider_id: "openai",
        catalog_model_id: "catalog-model",
        is_enabled: true,
      }),
    );
    await waitFor(() => expect(refreshPresets).toHaveBeenCalledTimes(1));
    expect(screen.getByTestId("task-defaults-version")).toHaveTextContent("1");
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
    await user.click(within(providerDialog).getByRole("button", { name: "delete" }));
    await waitFor(() => expect(deleteAdminModelProviderMock).toHaveBeenCalledWith("provider-1"));

    await user.click(screen.getByRole("button", { name: "deleteModel.GPT-5.6 Terra" }));
    expect(confirmSpy).not.toHaveBeenCalled();
    expect(deleteAdminModelEntryMock).not.toHaveBeenCalled();

    const modelDialog = await screen.findByRole("alertdialog");
    expect(within(modelDialog).getByText("modelDeleteConfirm.GPT-5.6 Terra")).toBeInTheDocument();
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
});
