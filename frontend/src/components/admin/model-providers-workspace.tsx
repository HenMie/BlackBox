"use client";

import { useEffect, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import {
  Check,
  Eye,
  EyeOff,
  Loader2,
  Pencil,
  Plus,
  RefreshCw,
  Save,
  Search,
  Trash2,
  XCircle,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { HindsightEnvironmentSection } from "@/components/admin/hindsight-environment-section";
import { ModelTaskDefaultsSection } from "@/components/admin/model-task-defaults-section";
import { useAdminModelCatalog } from "@/hooks/use-admin-model-catalog";
import {
  createAdminModelEntry,
  createAdminModelProvider,
  deleteAdminModelEntry,
  deleteAdminModelProvider,
  type ModelEntry,
  updateAdminModelEntry,
  updateAdminModelProvider,
  useAdminModelEntries,
  useAdminModelProviders,
  validateAdminModelProvider,
} from "@/hooks/use-admin-model-providers";
import { useAdminModelPresets } from "@/hooks/use-admin-model-presets";

const ADAPTERS = [
  ["openai", "OpenAI"],
  ["openai_responses", "OpenAI Responses"],
  ["openai_compat", "OpenAI Compatible"],
  ["openai_compat_litellm", "OpenAI Compatible · LiteLLM"],
  ["gemini", "Gemini"],
  ["claude", "Claude"],
  ["novelai", "NovelAI"],
] as const;

type ModelForm = {
  name: string;
  model_id: string;
  preset_type: string;
  max_output_tokens: string;
  temperature: boolean;
  reasoning: boolean;
  topK: string;
  reasoningBudget: string;
  parallelToolCalls: boolean;
  responseFormat: string;
  extensions: string;
  input_price_per_million: string;
  output_price_per_million: string;
};

const EMPTY_MODEL: ModelForm = {
  name: "",
  model_id: "",
  preset_type: "text",
  max_output_tokens: "65535",
  temperature: true,
  reasoning: false,
  topK: "",
  reasoningBudget: "",
  parallelToolCalls: false,
  responseFormat: "",
  extensions: "{}",
  input_price_per_million: "0",
  output_price_per_million: "0",
};

function modelFormFromEntry(entry: ModelEntry): ModelForm {
  return {
    name: entry.name,
    model_id: entry.model_name,
    preset_type: entry.preset_type,
    max_output_tokens: String(entry.max_output_tokens),
    temperature: entry.capabilities.temperature !== false,
    reasoning: entry.capabilities.reasoning === true,
    topK:
      typeof entry.capabilities.top_k === "number"
        ? String(entry.capabilities.top_k)
        : "",
    reasoningBudget:
      typeof entry.capabilities.reasoning_budget === "number"
        ? String(entry.capabilities.reasoning_budget)
        : "",
    parallelToolCalls: entry.capabilities.parallel_tool_calls === true,
    responseFormat:
      typeof entry.capabilities.response_format === "string"
        ? entry.capabilities.response_format
        : "",
    extensions: JSON.stringify(
      entry.capabilities.provider_extensions ?? {},
      null,
      2,
    ),
    input_price_per_million: String(entry.input_price_per_million),
    output_price_per_million: String(entry.output_price_per_million),
  };
}

function numeric(value: string, fallback = 0) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
}

export default function ModelProvidersWorkspace() {
  const t = useTranslations("admin.modelProviders");
  const tc = useTranslations("common");
  const {
    providers,
    loading: providersLoading,
    error: providersError,
    refresh: refreshProviders,
  } = useAdminModelProviders();
  const { presets } = useAdminModelPresets();
  const catalog = useAdminModelCatalog();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [providerQuery, setProviderQuery] = useState("");
  const [modelQuery, setModelQuery] = useState("");
  const [catalogQuery, setCatalogQuery] = useState("");
  const [providerDialogOpen, setProviderDialogOpen] = useState(false);
  const [modelDialogOpen, setModelDialogOpen] = useState(false);
  const [editingModel, setEditingModel] = useState<ModelEntry | null>(null);
  const [savingProvider, setSavingProvider] = useState(false);
  const [validatingProvider, setValidatingProvider] = useState(false);
  const [deletingProvider, setDeletingProvider] = useState(false);
  const [savingModel, setSavingModel] = useState(false);
  const [providerForm, setProviderForm] = useState({
    provider_key: "openai",
    display_name: "OpenAI",
    adapter_kind: "openai",
    base_url: "https://api.openai.com/v1",
    api_key: "",
    is_enabled: true,
  });
  const [providerSecretVisible, setProviderSecretVisible] = useState(false);
  const [modelForm, setModelForm] = useState<ModelForm>(EMPTY_MODEL);
  const selectedProvider =
    providers.find((provider) => provider.id === selectedId) ?? null;
  const entries = useAdminModelEntries(selectedId);

  useEffect(() => {
    if (!selectedId && providers[0]) setSelectedId(providers[0].id);
    if (selectedId && !providers.some((provider) => provider.id === selectedId))
      setSelectedId(providers[0]?.id ?? null);
  }, [providers, selectedId]);

  useEffect(() => {
    if (!selectedProvider) return;
    setProviderForm({
      provider_key: selectedProvider.provider_key,
      display_name: selectedProvider.display_name,
      adapter_kind: selectedProvider.adapter_kind,
      base_url: selectedProvider.base_url ?? "",
      api_key: "",
      is_enabled: selectedProvider.is_enabled,
    });
  }, [
    selectedProvider?.adapter_kind,
    selectedProvider?.base_url,
    selectedProvider?.display_name,
    selectedProvider?.is_enabled,
    selectedProvider?.provider_key,
  ]);

  const visibleProviders = useMemo(
    () =>
      providers.filter((provider) =>
        `${provider.display_name} ${provider.provider_key}`
          .toLowerCase()
          .includes(providerQuery.trim().toLowerCase()),
      ),
    [providerQuery, providers],
  );
  const visibleModels = useMemo(
    () =>
      entries.models.filter((model) =>
        `${model.name} ${model.model_name}`
          .toLowerCase()
          .includes(modelQuery.trim().toLowerCase()),
      ),
    [entries.models, modelQuery],
  );
  const visibleCatalogModels = useMemo(
    () =>
      catalog.models
        .filter((model) =>
          `${model.provider_name} ${model.name} ${model.model_id}`
            .toLowerCase()
            .includes(catalogQuery.trim().toLowerCase()),
        )
        .slice(0, 30),
    [catalog.models, catalogQuery],
  );

  async function saveProvider() {
    if (
      !providerForm.display_name.trim() ||
      !providerForm.provider_key.trim() ||
      (!selectedProvider && !providerForm.api_key.trim())
    )
      return;
    setSavingProvider(true);
    try {
      const next = selectedProvider
        ? await updateAdminModelProvider(selectedProvider.id, {
            ...providerForm,
            api_key: providerForm.api_key || undefined,
          })
        : await createAdminModelProvider(providerForm);
      await refreshProviders();
      setSelectedId(next.id);
      setProviderDialogOpen(false);
      setProviderForm((current) => ({ ...current, api_key: "" }));
      toast.success(t("saved"));
    } catch (cause) {
      toast.error(cause instanceof Error ? cause.message : t("saveFailed"));
    } finally {
      setSavingProvider(false);
    }
  }

  async function validateProvider() {
    if (!selectedProvider) return;
    setValidatingProvider(true);
    try {
      const result = await validateAdminModelProvider(selectedProvider.id);
      toast[result.is_valid ? "success" : "error"](result.message);
      await refreshProviders();
      await entries.refresh();
    } catch (cause) {
      toast.error(cause instanceof Error ? cause.message : t("validateFailed"));
    } finally {
      setValidatingProvider(false);
    }
  }

  async function removeProvider() {
    if (
      !selectedProvider ||
      !window.confirm(
        t("deleteConfirm", { name: selectedProvider.display_name }),
      )
    )
      return;
    setDeletingProvider(true);
    try {
      await deleteAdminModelProvider(selectedProvider.id);
      await refreshProviders();
      toast.success(t("deleted"));
    } catch (cause) {
      toast.error(cause instanceof Error ? cause.message : t("deleteFailed"));
    } finally {
      setDeletingProvider(false);
    }
  }

  function openModelDialog(model?: ModelEntry) {
    setEditingModel(model ?? null);
    setModelForm(model ? modelFormFromEntry(model) : EMPTY_MODEL);
    setModelDialogOpen(true);
  }

  async function saveModel() {
    if (
      !selectedProvider ||
      !modelForm.name.trim() ||
      !modelForm.model_id.trim()
    )
      return;
    setSavingModel(true);
    const body = {
      name: modelForm.name.trim(),
      model_id: modelForm.model_id.trim(),
      preset_type: modelForm.preset_type,
      max_output_tokens: numeric(modelForm.max_output_tokens, 65535),
      capabilities: {
        ...editingModel?.capabilities,
        temperature: modelForm.temperature,
        reasoning: modelForm.reasoning,
        top_k: modelForm.topK.trim() ? numeric(modelForm.topK) : undefined,
        reasoning_budget: modelForm.reasoningBudget.trim()
          ? numeric(modelForm.reasoningBudget)
          : undefined,
        parallel_tool_calls: modelForm.parallelToolCalls,
        response_format: modelForm.responseFormat.trim()
          ? modelForm.responseFormat.trim()
          : undefined,
        provider_extensions: JSON.parse(modelForm.extensions || "{}"),
      },
      is_enabled: editingModel?.is_enabled ?? true,
      input_price_per_million: numeric(modelForm.input_price_per_million),
      output_price_per_million: numeric(modelForm.output_price_per_million),
    };
    try {
      if (editingModel)
        await updateAdminModelEntry(selectedProvider.id, editingModel.id, body);
      else await createAdminModelEntry(selectedProvider.id, body);
      await entries.refresh();
      await refreshProviders();
      setModelDialogOpen(false);
      toast.success(t("modelSaved"));
    } catch (cause) {
      toast.error(
        cause instanceof Error ? cause.message : t("modelSaveFailed"),
      );
    } finally {
      setSavingModel(false);
    }
  }

  async function removeModel(model: ModelEntry) {
    if (
      !selectedProvider ||
      !window.confirm(t("modelDeleteConfirm", { name: model.name }))
    )
      return;
    try {
      await deleteAdminModelEntry(selectedProvider.id, model.id);
      await entries.refresh();
      await refreshProviders();
      toast.success(t("modelDeleted"));
    } catch (cause) {
      toast.error(
        cause instanceof Error ? cause.message : t("modelDeleteFailed"),
      );
    }
  }

  async function importCatalogModel(model: (typeof catalog.models)[number]) {
    if (!selectedProvider) return;
    try {
      await createAdminModelEntry(selectedProvider.id, {
        name: model.name,
        model_id: model.model_id,
        catalog_provider_id: model.provider_id,
        catalog_model_id: model.model_id,
        is_enabled: true,
      });
      await entries.refresh();
      await refreshProviders();
      toast.success(t("modelImported"));
    } catch (cause) {
      toast.error(
        cause instanceof Error ? cause.message : t("modelImportFailed"),
      );
    }
  }

  return (
    <div className="mx-auto max-w-[1440px] space-y-5 px-4 py-5 md:px-6 md:py-6">
      <section className="paper-panel paper-shell rounded-[1.75rem] border-transparent bg-paper/80 px-5 py-5 shadow-none">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">
              {t("eyebrow")}
            </p>
            <h1 className="mt-2 text-2xl font-semibold">{t("title")}</h1>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">
              {t("description")}
            </p>
          </div>
          <Button
            onClick={() => {
              setSelectedId(null);
              setProviderForm({
                provider_key: "openai",
                display_name: "OpenAI",
                adapter_kind: "openai",
                base_url: "https://api.openai.com/v1",
                api_key: "",
                is_enabled: true,
              });
              setProviderDialogOpen(true);
            }}
          >
            <Plus className="size-4" />
            {t("addProvider")}
          </Button>
        </div>
      </section>

      <div className="grid min-h-[640px] gap-4 lg:grid-cols-[280px_minmax(0,1fr)]">
        <Card className="rounded-[1.25rem] border-paper-border/40 bg-paper/75 shadow-none">
          <CardHeader className="space-y-3 pb-3">
            <CardTitle className="text-base">{t("providers")}</CardTitle>
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                aria-label={t("searchProviders")}
                value={providerQuery}
                onChange={(event) => setProviderQuery(event.target.value)}
                placeholder={t("searchProviders")}
                className="pl-9"
              />
            </div>
          </CardHeader>
          <CardContent className="space-y-1 px-2 pb-3">
            <p className="px-2 pb-1 text-xs font-medium text-muted-foreground">
              {t("configured")}
            </p>
            {providersLoading ? (
              <p className="px-2 py-4 text-sm text-muted-foreground">
                {tc("loading")}
              </p>
            ) : (
              visibleProviders.map((provider) => (
                <button
                  type="button"
                  key={provider.id}
                  onClick={() => setSelectedId(provider.id)}
                  className={`flex w-full items-center justify-between rounded-lg px-3 py-3 text-left transition-colors ${provider.id === selectedId ? "bg-gold-soft/70 text-foreground" : "text-muted-foreground hover:bg-paper-muted/60 hover:text-foreground"}`}
                >
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium">
                      {provider.display_name}
                    </span>
                    <span className="mt-0.5 block truncate text-xs">
                      {provider.provider_key} ·{" "}
                      {t("modelCount", { count: provider.model_count })}
                    </span>
                  </span>
                  <span
                    className={`size-2 shrink-0 rounded-full ${provider.is_valid ? "bg-moss" : "bg-muted-foreground/40"}`}
                    aria-label={
                      provider.is_valid ? t("valid") : t("unverified")
                    }
                  />
                </button>
              ))
            )}
            {providersError ? (
              <p role="alert" className="px-2 py-3 text-sm text-destructive">
                {providersError}
              </p>
            ) : null}
            {!providersLoading && visibleProviders.length === 0 ? (
              <p className="px-2 py-5 text-sm text-muted-foreground">
                {t("noProviders")}
              </p>
            ) : null}
          </CardContent>
        </Card>

        {selectedProvider ? (
          <Card className="rounded-[1.25rem] border-paper-border/40 bg-paper/75 shadow-none">
            <CardHeader className="border-b border-paper-border/35 pb-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <CardTitle className="flex items-center gap-2 text-lg">
                    {selectedProvider.display_name}
                    {selectedProvider.is_valid ? (
                      <Badge variant="outline">
                        <Check className="mr-1 size-3.5" />
                        {t("valid")}
                      </Badge>
                    ) : (
                      <Badge variant="secondary">
                        <XCircle className="mr-1 size-3.5" />
                        {t("unverified")}
                      </Badge>
                    )}
                  </CardTitle>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {selectedProvider.provider_key} ·{" "}
                    {selectedProvider.adapter_kind}
                  </p>
                </div>
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => void validateProvider()}
                    disabled={validatingProvider}
                  >
                    {validatingProvider ? (
                      <Loader2 className="size-4 animate-spin" />
                    ) : (
                      <RefreshCw className="size-4" />
                    )}
                    {t("validate")}
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={removeProvider}
                    disabled={deletingProvider}
                    aria-label={t("deleteProvider")}
                    title={t("deleteProvider")}
                  >
                    <Trash2 className="size-4 text-destructive" />
                  </Button>
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-6 pt-5">
              <section className="grid gap-4 md:grid-cols-2">
                <div className="space-y-1.5">
                  <Label>{t("displayName")}</Label>
                  <Input
                    value={providerForm.display_name}
                    onChange={(event) =>
                      setProviderForm((current) => ({
                        ...current,
                        display_name: event.target.value,
                      }))
                    }
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>{t("providerKey")}</Label>
                  <Input
                    value={providerForm.provider_key}
                    onChange={(event) =>
                      setProviderForm((current) => ({
                        ...current,
                        provider_key: event.target.value,
                      }))
                    }
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>{t("adapter")}</Label>
                  <Select
                    value={providerForm.adapter_kind}
                    onValueChange={(value) =>
                      setProviderForm((current) => ({
                        ...current,
                        adapter_kind: value,
                      }))
                    }
                  >
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {ADAPTERS.map(([value, label]) => (
                        <SelectItem key={value} value={value}>
                          {label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <Label>{t("baseUrl")}</Label>
                  <Input
                    value={providerForm.base_url}
                    onChange={(event) =>
                      setProviderForm((current) => ({
                        ...current,
                        base_url: event.target.value,
                      }))
                    }
                    placeholder="https://api.openai.com/v1"
                  />
                </div>
                <div className="space-y-1.5 md:col-span-2">
                  <Label>{t("apiKey")}</Label>
                  <div className="flex gap-2">
                    <Input
                      type={providerSecretVisible ? "text" : "password"}
                      value={providerForm.api_key}
                      onChange={(event) =>
                        setProviderForm((current) => ({
                          ...current,
                          api_key: event.target.value,
                        }))
                      }
                      placeholder={
                        selectedProvider.key_hint ?? t("apiKeyKeepHint")
                      }
                    />
                    <Button
                      type="button"
                      variant="outline"
                      size="icon"
                      onClick={() =>
                        setProviderSecretVisible((visible) => !visible)
                      }
                      aria-label={
                        providerSecretVisible ? t("hideKey") : t("showKey")
                      }
                      title={
                        providerSecretVisible ? t("hideKey") : t("showKey")
                      }
                    >
                      {providerSecretVisible ? (
                        <EyeOff className="size-4" />
                      ) : (
                        <Eye className="size-4" />
                      )}
                    </Button>
                  </div>
                </div>
              </section>
              <div className="flex items-center justify-between gap-3 border-t border-paper-border/35 pt-4">
                <label className="flex items-center gap-2 text-sm">
                  <Checkbox
                    checked={providerForm.is_enabled}
                    onCheckedChange={(checked) =>
                      setProviderForm((current) => ({
                        ...current,
                        is_enabled: checked === true,
                      }))
                    }
                  />
                  {t("enabled")}
                </label>
                <Button
                  onClick={() =>
                    void (
                      selectedProvider &&
                      updateAdminModelProvider(selectedProvider.id, {
                        ...providerForm,
                        api_key: providerForm.api_key || undefined,
                      })
                        .then(() => refreshProviders())
                        .then(() => {
                          setProviderForm((current) => ({
                            ...current,
                            api_key: "",
                          }));
                          toast.success(t("saved"));
                        })
                        .catch((cause) =>
                          toast.error(
                            cause instanceof Error
                              ? cause.message
                              : t("saveFailed"),
                          ),
                        )
                    )
                  }
                  disabled={savingProvider}
                >
                  <Save className="size-4" />
                  {t("save")}
                </Button>
              </div>

              <section className="border-t border-paper-border/35 pt-5">
                <div className="flex flex-wrap items-end justify-between gap-3">
                  <div>
                    <h2 className="text-base font-semibold">{t("models")}</h2>
                    <p className="mt-1 text-sm text-muted-foreground">
                      {t("modelsDescription")}
                    </p>
                  </div>
                  <Button size="sm" onClick={() => openModelDialog()}>
                    <Plus className="size-4" />
                    {t("addModel")}
                  </Button>
                </div>
                <div className="relative mt-4">
                  <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
                  <Input
                    aria-label={t("searchModels")}
                    value={modelQuery}
                    onChange={(event) => setModelQuery(event.target.value)}
                    placeholder={t("searchModels")}
                    className="pl-9"
                  />
                </div>
                <div className="mt-3 divide-y divide-paper-border/25 rounded-lg border border-paper-border/35">
                  {entries.loading ? (
                    <p className="p-4 text-sm text-muted-foreground">
                      {tc("loading")}
                    </p>
                  ) : (
                    visibleModels.map((model) => (
                      <div
                        key={model.id}
                        className="flex flex-wrap items-center justify-between gap-3 px-4 py-3"
                      >
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="truncate text-sm font-medium">
                              {model.name}
                            </span>
                            {model.catalog_model_id ? (
                              <Badge variant="outline">models.dev</Badge>
                            ) : (
                              <Badge variant="secondary">{t("manual")}</Badge>
                            )}
                            {!model.is_enabled ? (
                              <Badge variant="secondary">{t("disabled")}</Badge>
                            ) : null}
                          </div>
                          <p className="mt-1 break-all font-mono text-xs text-muted-foreground">
                            {model.model_name}
                          </p>
                        </div>
                        <div className="flex gap-1">
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => openModelDialog(model)}
                            aria-label={t("editModel", { name: model.name })}
                            title={t("editModel", { name: model.name })}
                          >
                            <Pencil className="size-4" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => void removeModel(model)}
                            aria-label={t("deleteModel", { name: model.name })}
                            title={t("deleteModel", { name: model.name })}
                          >
                            <Trash2 className="size-4 text-destructive" />
                          </Button>
                        </div>
                      </div>
                    ))
                  )}
                  {!entries.loading && visibleModels.length === 0 ? (
                    <p className="p-4 text-sm text-muted-foreground">
                      {t("noModels")}
                    </p>
                  ) : null}
                </div>
              </section>

              <section className="border-t border-paper-border/35 pt-5">
                <div className="flex flex-wrap items-end justify-between gap-3">
                  <div>
                    <h2 className="text-base font-semibold">{t("catalog")}</h2>
                    <p className="mt-1 text-sm text-muted-foreground">
                      {t("catalogDescription")}
                    </p>
                  </div>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => void catalog.syncNow()}
                    disabled={catalog.loading}
                  >
                    <RefreshCw
                      className={`size-4 ${catalog.loading ? "animate-spin" : ""}`}
                    />
                    {t("syncCatalog")}
                  </Button>
                </div>
                <div className="mt-3 flex gap-2">
                  <Input
                    aria-label={t("searchCatalog")}
                    value={catalogQuery}
                    onChange={(event) => setCatalogQuery(event.target.value)}
                    placeholder={t("searchCatalog")}
                  />
                  <Button
                    variant="outline"
                    onClick={() => void catalog.refresh(catalogQuery)}
                  >
                    <Search className="size-4" />
                    {t("search")}
                  </Button>
                </div>
                <div className="mt-3 max-h-64 divide-y divide-paper-border/25 overflow-y-auto rounded-lg border border-paper-border/35">
                  {visibleCatalogModels.map((model) => (
                    <div
                      key={`${model.provider_id}:${model.model_id}`}
                      className="flex items-center justify-between gap-3 px-3 py-2.5"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium">
                          {model.name}
                        </p>
                        <p className="truncate text-xs text-muted-foreground">
                          {model.provider_name} · {model.model_id}
                        </p>
                      </div>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => void importCatalogModel(model)}
                      >
                        <Plus className="size-4" />
                        {t("import")}
                      </Button>
                    </div>
                  ))}
                </div>
              </section>
            </CardContent>
          </Card>
        ) : (
          <Card className="flex items-center justify-center rounded-[1.25rem] border-dashed border-paper-border/50 bg-paper/55 shadow-none">
            <CardContent className="py-20 text-center">
              <p className="text-sm font-medium">{t("selectProvider")}</p>
              <p className="mt-2 text-sm text-muted-foreground">
                {t("selectProviderDescription")}
              </p>
            </CardContent>
          </Card>
        )}
      </div>

      <HindsightEnvironmentSection />
      <ModelTaskDefaultsSection
        presets={presets}
        presetsVersion={providers.length + entries.models.length}
      />

      <Dialog open={providerDialogOpen} onOpenChange={setProviderDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t("addProvider")}</DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label>{t("displayName")}</Label>
              <Input
                value={providerForm.display_name}
                onChange={(event) =>
                  setProviderForm((current) => ({
                    ...current,
                    display_name: event.target.value,
                  }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label>{t("providerKey")}</Label>
              <Input
                value={providerForm.provider_key}
                onChange={(event) =>
                  setProviderForm((current) => ({
                    ...current,
                    provider_key: event.target.value,
                  }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label>{t("adapter")}</Label>
              <Select
                value={providerForm.adapter_kind}
                onValueChange={(value) =>
                  setProviderForm((current) => ({
                    ...current,
                    adapter_kind: value,
                  }))
                }
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {ADAPTERS.map(([value, label]) => (
                    <SelectItem key={value} value={value}>
                      {label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label>{t("baseUrl")}</Label>
              <Input
                value={providerForm.base_url}
                onChange={(event) =>
                  setProviderForm((current) => ({
                    ...current,
                    base_url: event.target.value,
                  }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label>{t("apiKey")}</Label>
              <Input
                type="password"
                value={providerForm.api_key}
                onChange={(event) =>
                  setProviderForm((current) => ({
                    ...current,
                    api_key: event.target.value,
                  }))
                }
              />
            </div>
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setProviderDialogOpen(false)}
            >
              {tc("cancel")}
            </Button>
            <Button
              onClick={() => void saveProvider()}
              disabled={savingProvider || !providerForm.api_key.trim()}
            >
              {savingProvider ? (
                <Loader2 className="size-4 animate-spin" />
              ) : (
                <Plus className="size-4" />
              )}
              {t("create")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={modelDialogOpen} onOpenChange={setModelDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              {editingModel ? t("editModelTitle") : t("addModel")}
            </DialogTitle>
          </DialogHeader>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5 sm:col-span-2">
              <Label>{t("modelDisplayName")}</Label>
              <Input
                value={modelForm.name}
                onChange={(event) =>
                  setModelForm((current) => ({
                    ...current,
                    name: event.target.value,
                  }))
                }
                placeholder="GPT-5.6 Sol"
              />
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label>{t("modelId")}</Label>
              <Input
                value={modelForm.model_id}
                onChange={(event) =>
                  setModelForm((current) => ({
                    ...current,
                    model_id: event.target.value,
                  }))
                }
                placeholder="gpt-5.6-sol"
              />
            </div>
            <div className="space-y-1.5">
              <Label>{t("modelType")}</Label>
              <Select
                value={modelForm.preset_type}
                onValueChange={(value) =>
                  setModelForm((current) => ({
                    ...current,
                    preset_type: value,
                  }))
                }
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="text">{t("textModel")}</SelectItem>
                  <SelectItem value="image_generation">
                    {t("imageModel")}
                  </SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label>{t("maxOutputTokens")}</Label>
              <Input
                type="number"
                min={1}
                value={modelForm.max_output_tokens}
                onChange={(event) =>
                  setModelForm((current) => ({
                    ...current,
                    max_output_tokens: event.target.value,
                  }))
                }
              />
            </div>
            <div className="grid gap-3 sm:col-span-2 sm:grid-cols-2">
              <div><Label>Top K</Label><Input type="number" min={1} value={modelForm.topK} onChange={(event) => setModelForm((current) => ({ ...current, topK: event.target.value }))} /></div>
              <div><Label>Reasoning budget</Label><Input type="number" min={1} value={modelForm.reasoningBudget} onChange={(event) => setModelForm((current) => ({ ...current, reasoningBudget: event.target.value }))} /></div>
              <label className="flex items-center gap-2 text-sm"><Checkbox checked={modelForm.parallelToolCalls} onCheckedChange={(checked) => setModelForm((current) => ({ ...current, parallelToolCalls: checked === true }))} />Parallel tool calls</label>
              <div><Label>Response format</Label><Input value={modelForm.responseFormat} onChange={(event) => setModelForm((current) => ({ ...current, responseFormat: event.target.value }))} placeholder="json_object" /></div>
              <div className="sm:col-span-2"><Label>Provider extensions JSON</Label><textarea className="min-h-20 w-full rounded-md border bg-background p-2 text-xs" value={modelForm.extensions} onChange={(event) => setModelForm((current) => ({ ...current, extensions: event.target.value }))} /></div>
            </div>
            <div className="flex items-center gap-2 sm:col-span-2">
              <Checkbox
                checked={modelForm.temperature}
                onCheckedChange={(checked) =>
                  setModelForm((current) => ({
                    ...current,
                    temperature: checked === true,
                  }))
                }
              />
              <Label>{t("temperature")}</Label>
              <Checkbox
                checked={modelForm.reasoning}
                onCheckedChange={(checked) =>
                  setModelForm((current) => ({
                    ...current,
                    reasoning: checked === true,
                  }))
                }
              />
              <Label>{t("reasoning")}</Label>
            </div>
            <div className="space-y-1.5">
              <Label>{t("inputPrice")}</Label>
              <Input
                type="number"
                min={0}
                step="any"
                value={modelForm.input_price_per_million}
                onChange={(event) =>
                  setModelForm((current) => ({
                    ...current,
                    input_price_per_million: event.target.value,
                  }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label>{t("outputPrice")}</Label>
              <Input
                type="number"
                min={0}
                step="any"
                value={modelForm.output_price_per_million}
                onChange={(event) =>
                  setModelForm((current) => ({
                    ...current,
                    output_price_per_million: event.target.value,
                  }))
                }
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setModelDialogOpen(false)}>
              {tc("cancel")}
            </Button>
            <Button
              onClick={() => void saveModel()}
              disabled={
                savingModel ||
                !modelForm.name.trim() ||
                !modelForm.model_id.trim()
              }
            >
              {savingModel ? (
                <Loader2 className="size-4 animate-spin" />
              ) : (
                <Save className="size-4" />
              )}
              {tc("save")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
