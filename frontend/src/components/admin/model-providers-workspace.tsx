"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { toast } from "sonner";
import {
  AlertTriangle,
  Ban,
  Check,
  Copy,
  Eye,
  EyeOff,
  KeyRound,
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
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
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
import { useAdminSystemSettings, updateAdminSystemSettings } from "@/hooks/use-admin";
import { useAdminModelCatalog } from "@/hooks/use-admin-model-catalog";
import {
  createAdminModelEntry,
  createAdminModelProvider,
  decryptAdminModelProviderKey,
  deleteAdminModelEntry,
  deleteAdminModelProvider,
  fetchAdminModelPresetImpact,
  fetchAdminModelProviderImpact,
  type ModelEntry,
  type ModelReferenceImpact,
  type ProviderConfig,
  type ProviderConfigUpdate,
  updateAdminModelEntry,
  updateAdminModelProvider,
  useAdminModelEntries,
  useAdminModelProviders,
  validateAdminModelProvider,
} from "@/hooks/use-admin-model-providers";
import { useAdminModelPresets } from "@/hooks/use-admin-model-presets";
import { registerSessionReset } from "@/lib/session-reset";

const ADAPTERS = [
  ["openai", "OpenAI"],
  ["openai_responses", "OpenAI Responses"],
  ["openai_compat", "OpenAI Compatible"],
  ["openai_compat_litellm", "OpenAI Compatible · LiteLLM"],
  ["gemini", "Gemini"],
  ["claude", "Claude"],
  ["novelai", "NovelAI"],
] as const;

type ProviderForm = {
  provider_key: string;
  display_name: string;
  adapter_kind: string;
  base_url: string;
  api_key: string;
  is_enabled: boolean;
};

type PendingDeleteTarget =
  | { kind: "provider"; id: string; name: string }
  | { kind: "model"; providerId: string; id: string; name: string };

const DEFAULT_PROVIDER_FORM: ProviderForm = {
  provider_key: "openai",
  display_name: "OpenAI",
  adapter_kind: "openai",
  base_url: "https://api.openai.com/v1",
  api_key: "",
  is_enabled: true,
};

type ModelForm = {
  name: string;
  model_id: string;
  preset_type: string;
  max_output_tokens: string;
  is_enabled: boolean;
  temperature: boolean;
  topP: boolean;
  thinking: boolean;
  reasoning: boolean;
  reasoningEfforts: string;
  topK: string;
  reasoningBudget: string;
  parallelToolCalls: boolean;
  responseFormat: string;
  extensions: string;
  input_price_per_million: string;
  cache_write_input_price_per_million: string;
  cache_read_input_price_per_million: string;
  output_price_per_million: string;
};

const EMPTY_MODEL: ModelForm = {
  name: "",
  model_id: "",
  preset_type: "text",
  max_output_tokens: "65535",
  is_enabled: true,
  temperature: true,
  topP: false,
  thinking: false,
  reasoning: false,
  reasoningEfforts: "",
  topK: "",
  reasoningBudget: "",
  parallelToolCalls: false,
  responseFormat: "",
  extensions: "{}",
  input_price_per_million: "0",
  cache_write_input_price_per_million: "0",
  cache_read_input_price_per_million: "0",
  output_price_per_million: "0",
};

function modelFormFromEntry(entry: ModelEntry): ModelForm {
  const efforts = Array.isArray(entry.capabilities.reasoning_efforts)
    ? entry.capabilities.reasoning_efforts
        .filter((item): item is string => typeof item === "string" && item.trim().length > 0)
        .join(", ")
    : "";
  return {
    name: entry.name,
    model_id: entry.model_name,
    preset_type: entry.preset_type,
    max_output_tokens: String(entry.max_output_tokens),
    is_enabled: entry.is_enabled,
    temperature: entry.capabilities.temperature !== false,
    topP: entry.capabilities.top_p === true,
    thinking: entry.capabilities.thinking === true,
    reasoning: entry.capabilities.reasoning === true,
    reasoningEfforts: efforts,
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
    cache_write_input_price_per_million: String(
      entry.cache_write_input_price_per_million ?? 0,
    ),
    cache_read_input_price_per_million: String(
      entry.cache_read_input_price_per_million ?? 0,
    ),
    output_price_per_million: String(entry.output_price_per_million),
  };
}

function getProviderStatusKind(
  provider: ProviderConfig,
  failedValidationIds: ReadonlySet<string>,
): "disabled" | "valid" | "invalid" | "unverified" {
  if (!provider.is_enabled) return "disabled";
  if (provider.is_valid) return "valid";
  if (failedValidationIds.has(provider.id)) return "invalid";
  return "unverified";
}

function ProviderStatusBadge({
  provider,
  failedValidationIds,
  compact = false,
}: {
  provider: ProviderConfig;
  failedValidationIds: ReadonlySet<string>;
  compact?: boolean;
}) {
  const t = useTranslations("admin.modelProviders");
  const kind = getProviderStatusKind(provider, failedValidationIds);
  const className =
    kind === "valid"
      ? "gap-1 border-moss/35 bg-moss/10 text-foreground"
      : kind === "invalid"
        ? "gap-1 border-destructive/30 bg-destructive/10 text-destructive"
        : kind === "disabled"
          ? "gap-1 border-paper-border/70 bg-paper-muted/70 text-muted-foreground"
          : "gap-1 border-primary/25 bg-gold-soft/50 text-foreground";
  return (
    <Badge
      variant="outline"
      className={`${className} ${compact ? "shrink-0 px-2 py-0.5 text-[11px]" : ""}`}
    >
      {kind === "valid" ? (
        <Check className="size-3 shrink-0 text-moss" aria-hidden="true" />
      ) : kind === "invalid" ? (
        <XCircle className="size-3 shrink-0" aria-hidden="true" />
      ) : kind === "disabled" ? (
        <Ban className="size-3 shrink-0" aria-hidden="true" />
      ) : (
        <AlertTriangle className="size-3 shrink-0 text-primary" aria-hidden="true" />
      )}
      {kind === "valid"
        ? t("valid")
        : kind === "invalid"
          ? t("statusInvalid")
          : kind === "disabled"
            ? t("statusDisabled")
            : t("unverified")}
    </Badge>
  );
}

function modelCapabilityBadges(capabilities: Record<string, unknown>): string[] {
  const tags: string[] = [];
  if (capabilities.top_p === true) tags.push("top_p");
  if (typeof capabilities.top_k === "number") tags.push(`top_k:${capabilities.top_k}`);
  if (capabilities.thinking === true) tags.push("thinking");
  if (capabilities.reasoning === true) tags.push("reasoning");
  if (Array.isArray(capabilities.reasoning_efforts) && capabilities.reasoning_efforts.length > 0) {
    tags.push(`efforts:${capabilities.reasoning_efforts.join("/")}`);
  }
  if (typeof capabilities.response_format === "string" && capabilities.response_format.trim()) {
    tags.push(capabilities.response_format.trim());
  }
  if (capabilities.parallel_tool_calls === true) tags.push("parallel_tool_calls");
  return tags;
}

const CATALOG_VISIBLE_LIMIT = 40;
const CATALOG_FETCH_LIMIT = 100;

function numeric(value: string, fallback = 0) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
}

function parsePositiveIntegerInput(
  raw: string,
  fallbackWhenEmpty: number,
): number | null {
  const trimmed = raw.trim();
  if (!trimmed) return fallbackWhenEmpty;
  if (!/^\d+$/.test(trimmed)) return null;
  const parsed = Number(trimmed);
  if (!Number.isInteger(parsed) || parsed <= 0 || parsed > 2_147_483_647) {
    return null;
  }
  return parsed;
}

export default function ModelProvidersWorkspace() {
  const locale = useLocale();
  const t = useTranslations("admin.modelProviders");
  const tc = useTranslations("common");
  const {
    providers,
    loading: providersLoading,
    error: providersError,
    refresh: refreshProviders,
  } = useAdminModelProviders();
  const {
    presets,
    loading: presetsLoading,
    error: presetsError,
    refresh: refreshPresets,
  } = useAdminModelPresets();
  const catalog = useAdminModelCatalog();
  const { data: systemSettings, refetch: refetchSystemSettings } =
    useAdminSystemSettings();

  const [presetsRevision, setPresetsRevision] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [providerQuery, setProviderQuery] = useState("");
  const [modelQuery, setModelQuery] = useState("");
  const [catalogQuery, setCatalogQuery] = useState("");
  const [catalogProviderId, setCatalogProviderId] = useState("");
  const [syncIntervalDraft, setSyncIntervalDraft] = useState("24");
  const [savingSyncInterval, setSavingSyncInterval] = useState(false);

  const [providerDialogOpen, setProviderDialogOpen] = useState(false);
  const [modelDialogOpen, setModelDialogOpen] = useState(false);
  const [editingModel, setEditingModel] = useState<ModelEntry | null>(null);
  const [savingProvider, setSavingProvider] = useState(false);
  const [validatingProvider, setValidatingProvider] = useState(false);
  const [decryptingKey, setDecryptingKey] = useState(false);
  const [revealedStoredKey, setRevealedStoredKey] = useState<string | null>(
    null,
  );
  const [deletingProvider, setDeletingProvider] = useState(false);
  const [deletingModel, setDeletingModel] = useState(false);
  const [pendingDelete, setPendingDelete] =
    useState<PendingDeleteTarget | null>(null);
  const [deleteImpact, setDeleteImpact] = useState<ModelReferenceImpact | null>(null);
  const [deleteImpactLoading, setDeleteImpactLoading] = useState(false);
  const [deleteImpactError, setDeleteImpactError] = useState(false);
  const [failedValidationIds, setFailedValidationIds] = useState<Set<string>>(
    () => new Set(),
  );
  const [savingModel, setSavingModel] = useState(false);
  const [importingModelKeys, setImportingModelKeys] = useState<Set<string>>(
    () => new Set(),
  );
  const [providerFormError, setProviderFormError] = useState("");
  const [createProviderError, setCreateProviderError] = useState("");
  const [maxOutputTokensError, setMaxOutputTokensError] = useState("");
  const [topKError, setTopKError] = useState("");
  const [reasoningBudgetError, setReasoningBudgetError] = useState("");
  const [extensionsError, setExtensionsError] = useState("");
  const [providerForm, setProviderForm] = useState<ProviderForm>(
    DEFAULT_PROVIDER_FORM,
  );
  const [createProviderForm, setCreateProviderForm] = useState<ProviderForm>(
    DEFAULT_PROVIDER_FORM,
  );
  const [providerSecretVisible, setProviderSecretVisible] = useState(false);
  const [modelForm, setModelForm] = useState<ModelForm>(EMPTY_MODEL);
  const sessionGenerationRef = useRef(0);
  const selectedProviderIdRef = useRef<string | null>(null);
  const decryptRequestRef = useRef(0);
  const impactRequestRef = useRef(0);
  const importingModelKeysRef = useRef<Set<string>>(new Set());

  const selectedProvider =
    providers.find((provider) => provider.id === selectedId) ?? null;
  const entries = useAdminModelEntries(selectedId);
  const selectedProviderId = selectedProvider?.id ?? null;
  const selectedProviderKey = selectedProvider?.provider_key ?? "";
  const selectedProviderDisplayName = selectedProvider?.display_name ?? "";
  const selectedProviderAdapterKind =
    selectedProvider?.adapter_kind ?? "openai";
  const selectedProviderBaseUrl = selectedProvider?.base_url ?? "";
  const selectedProviderEnabled = selectedProvider?.is_enabled ?? true;
  const deletingTarget = deletingProvider || deletingModel;

  const syncPresets = useCallback(async () => {
    await refreshPresets();
    setPresetsRevision((current) => current + 1);
  }, [refreshPresets]);

  useEffect(() => {
    if (systemSettings) {
      setSyncIntervalDraft(
        String(systemSettings.model_catalog_sync_interval_hours),
      );
    }
  }, [systemSettings]);

  useEffect(() => {
    if (!selectedId && providers[0]) setSelectedId(providers[0].id);
    if (selectedId && !providers.some((provider) => provider.id === selectedId))
      setSelectedId(providers[0]?.id ?? null);
  }, [providers, selectedId]);

  useEffect(
    () =>
      registerSessionReset(() => {
        sessionGenerationRef.current += 1;
        decryptRequestRef.current += 1;
        impactRequestRef.current += 1;
        selectedProviderIdRef.current = null;
        importingModelKeysRef.current.clear();
        setPresetsRevision(0);
        setSelectedId(null);
        setProviderQuery("");
        setModelQuery("");
        setCatalogQuery("");
        setCatalogProviderId("");
        setSyncIntervalDraft("24");
        setSavingSyncInterval(false);
        setProviderDialogOpen(false);
        setModelDialogOpen(false);
        setEditingModel(null);
        setSavingProvider(false);
        setValidatingProvider(false);
        setDecryptingKey(false);
        setRevealedStoredKey(null);
        setDeletingProvider(false);
        setDeletingModel(false);
        setPendingDelete(null);
        setDeleteImpact(null);
        setDeleteImpactLoading(false);
        setDeleteImpactError(false);
        setFailedValidationIds(new Set());
        setSavingModel(false);
        setImportingModelKeys(new Set());
        setProviderFormError("");
        setCreateProviderError("");
        setMaxOutputTokensError("");
        setTopKError("");
        setReasoningBudgetError("");
        setExtensionsError("");
        setProviderForm(DEFAULT_PROVIDER_FORM);
        setCreateProviderForm(DEFAULT_PROVIDER_FORM);
        setProviderSecretVisible(false);
        setModelForm(EMPTY_MODEL);
      }),
    [],
  );

  useEffect(() => {
    const providerChanged =
      selectedProviderIdRef.current !== selectedProviderId;
    selectedProviderIdRef.current = selectedProviderId;
    if (providerChanged) {
      decryptRequestRef.current += 1;
      setDecryptingKey(false);
      setProviderSecretVisible(false);
    }
    setRevealedStoredKey(null);
    setProviderFormError("");
    if (!selectedProviderId) return;
    setProviderForm({
      provider_key: selectedProviderKey,
      display_name: selectedProviderDisplayName,
      adapter_kind: selectedProviderAdapterKind,
      base_url: selectedProviderBaseUrl,
      api_key: "",
      is_enabled: selectedProviderEnabled,
    });
  }, [
    selectedProviderId,
    selectedProviderKey,
    selectedProviderDisplayName,
    selectedProviderAdapterKind,
    selectedProviderBaseUrl,
    selectedProviderEnabled,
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
  const filteredCatalogModels = useMemo(
    () =>
      catalog.models.filter((model) =>
        `${model.provider_name} ${model.name} ${model.model_id}`
          .toLowerCase()
          .includes(catalogQuery.trim().toLowerCase()),
      ),
    [catalog.models, catalogQuery],
  );
  const visibleCatalogModels = useMemo(
    () => filteredCatalogModels.slice(0, CATALOG_VISIBLE_LIMIT),
    [filteredCatalogModels],
  );
  const catalogTruncated =
    filteredCatalogModels.length > CATALOG_VISIBLE_LIMIT ||
    catalog.models.length >= CATALOG_FETCH_LIMIT;
  const importedCatalogKeys = useMemo(() => {
    const keys = new Set<string>();
    for (const model of entries.models) {
      if (model.catalog_provider_id && model.catalog_model_id) {
        keys.add(`${model.catalog_provider_id}:${model.catalog_model_id}`);
      }
    }
    return keys;
  }, [entries.models]);

  async function saveProvider(mode: "create" | "update") {
    const form = mode === "create" ? createProviderForm : providerForm;
    if (!form.display_name.trim() || !form.provider_key.trim()) {
      const message = t("requiredFieldsError");
      if (mode === "create") setCreateProviderError(message);
      else setProviderFormError(message);
      return;
    }
    if (
      (mode === "create" && !form.api_key.trim()) ||
      (mode === "update" && !selectedProvider)
    ) {
      return;
    }

    setCreateProviderError("");
    setProviderFormError("");
    const sessionGeneration = sessionGenerationRef.current;
    setSavingProvider(true);
    try {
      const trimmedDisplayName = form.display_name.trim();
      const trimmedProviderKey = form.provider_key.trim();
      const trimmedBaseUrl = form.base_url.trim();
      const trimmedApiKey = form.api_key.trim();

      let next;
      if (mode === "update" && selectedProvider) {
        const currentBaseUrl = (selectedProvider.base_url ?? "").trim();
        const patch: ProviderConfigUpdate = {
          display_name: trimmedDisplayName,
          is_enabled: form.is_enabled,
        };
        if (trimmedProviderKey !== selectedProvider.provider_key) {
          patch.provider_key = trimmedProviderKey;
        }
        if (form.adapter_kind !== selectedProvider.adapter_kind) {
          patch.adapter_kind = form.adapter_kind;
        }
        if (trimmedBaseUrl !== currentBaseUrl) {
          patch.base_url = trimmedBaseUrl ? trimmedBaseUrl : null;
        }
        if (trimmedApiKey) {
          patch.api_key = trimmedApiKey;
        }
        next = await updateAdminModelProvider(selectedProvider.id, patch);
      } else {
        next = await createAdminModelProvider({
          ...form,
          display_name: trimmedDisplayName,
          provider_key: trimmedProviderKey,
          base_url: trimmedBaseUrl || undefined,
          api_key: trimmedApiKey,
        });
      }
      if (sessionGeneration !== sessionGenerationRef.current) return;
      await refreshProviders();
      if (mode === "update") {
        await entries.refresh();
      }
      await syncPresets();
      if (sessionGeneration !== sessionGenerationRef.current) return;
      if (mode === "create") {
        setSelectedId(next.id);
        setProviderDialogOpen(false);
        setCreateProviderForm(DEFAULT_PROVIDER_FORM);
      } else {
        setFailedValidationIds((current) => {
          if (!selectedProvider || !current.has(selectedProvider.id)) return current;
          const nextSet = new Set(current);
          nextSet.delete(selectedProvider.id);
          return nextSet;
        });
        setProviderForm((current) => ({ ...current, api_key: "" }));
        if (trimmedApiKey) {
          decryptRequestRef.current += 1;
          setDecryptingKey(false);
          setRevealedStoredKey(null);
        }
      }
      toast.success(t("saved"));
    } catch (cause) {
      if (sessionGeneration !== sessionGenerationRef.current) return;
      toast.error(cause instanceof Error ? cause.message : t("saveFailed"));
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        setSavingProvider(false);
      }
    }
  }

  async function validateProvider() {
    if (!selectedProvider) return;
    const providerId = selectedProvider.id;
    const sessionGeneration = sessionGenerationRef.current;
    setValidatingProvider(true);
    try {
      const result = await validateAdminModelProvider(providerId);
      if (sessionGeneration !== sessionGenerationRef.current) return;
      setFailedValidationIds((current) => {
        const next = new Set(current);
        if (result.is_valid) next.delete(providerId);
        else next.add(providerId);
        return next;
      });
      toast[result.is_valid ? "success" : "error"](result.message);
      await refreshProviders();
      await entries.refresh();
      await syncPresets();
    } catch (cause) {
      if (sessionGeneration !== sessionGenerationRef.current) return;
      toast.error(cause instanceof Error ? cause.message : t("validateFailed"));
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        setValidatingProvider(false);
      }
    }
  }

  async function handleDecryptStoredKey() {
    if (!selectedProvider || decryptingKey) return;
    const targetProviderId = selectedProvider.id;
    const sessionGeneration = sessionGenerationRef.current;
    const requestId = ++decryptRequestRef.current;
    setDecryptingKey(true);
    try {
      const result = await decryptAdminModelProviderKey(targetProviderId);
      if (
        sessionGeneration !== sessionGenerationRef.current ||
        decryptRequestRef.current !== requestId ||
        selectedProviderIdRef.current !== targetProviderId
      ) {
        return;
      }
      setRevealedStoredKey(result.api_key);
    } catch (cause) {
      if (
        sessionGeneration !== sessionGenerationRef.current ||
        decryptRequestRef.current !== requestId ||
        selectedProviderIdRef.current !== targetProviderId
      ) {
        return;
      }
      toast.error(cause instanceof Error ? cause.message : t("decryptFailed"));
    } finally {
      if (
        sessionGeneration === sessionGenerationRef.current &&
        decryptRequestRef.current === requestId &&
        selectedProviderIdRef.current === targetProviderId
      ) {
        setDecryptingKey(false);
      }
    }
  }

  async function handleCopyStoredKey() {
    if (!revealedStoredKey) return;
    try {
      await navigator.clipboard.writeText(revealedStoredKey);
      toast.success(tc("copied"));
    } catch {
      toast.error(tc("copyFailed"));
    }
  }

  async function loadDeleteImpact(target: PendingDeleteTarget) {
    const requestId = ++impactRequestRef.current;
    const sessionGeneration = sessionGenerationRef.current;
    setDeleteImpact(null);
    setDeleteImpactError(false);
    setDeleteImpactLoading(true);
    try {
      const impact =
        target.kind === "provider"
          ? await fetchAdminModelProviderImpact(target.id)
          : await fetchAdminModelPresetImpact(target.id);
      if (
        sessionGeneration !== sessionGenerationRef.current ||
        impactRequestRef.current !== requestId
      ) {
        return;
      }
      setDeleteImpact(impact);
    } catch {
      if (
        sessionGeneration !== sessionGenerationRef.current ||
        impactRequestRef.current !== requestId
      ) {
        return;
      }
      setDeleteImpactError(true);
    } finally {
      if (
        sessionGeneration === sessionGenerationRef.current &&
        impactRequestRef.current === requestId
      ) {
        setDeleteImpactLoading(false);
      }
    }
  }

  function requestDeleteProvider() {
    if (!selectedProvider) return;
    const target: PendingDeleteTarget = {
      kind: "provider",
      id: selectedProvider.id,
      name: selectedProvider.display_name,
    };
    setPendingDelete(target);
    void loadDeleteImpact(target);
  }

  function requestDeleteModel(model: ModelEntry) {
    if (!selectedProvider) return;
    const target: PendingDeleteTarget = {
      kind: "model",
      providerId: selectedProvider.id,
      id: model.id,
      name: model.name,
    };
    setPendingDelete(target);
    void loadDeleteImpact(target);
  }

  async function confirmDelete() {
    if (!pendingDelete) return;
    const sessionGeneration = sessionGenerationRef.current;
    if (pendingDelete.kind === "provider") {
      setDeletingProvider(true);
      try {
        await deleteAdminModelProvider(pendingDelete.id);
        if (sessionGeneration !== sessionGenerationRef.current) return;
        await refreshProviders();
        await syncPresets();
        if (sessionGeneration !== sessionGenerationRef.current) return;
        impactRequestRef.current += 1;
        setPendingDelete(null);
        setDeleteImpact(null);
        setDeleteImpactError(false);
        setDeleteImpactLoading(false);
        toast.success(t("deleted"));
      } catch (cause) {
        if (sessionGeneration !== sessionGenerationRef.current) return;
        toast.error(cause instanceof Error ? cause.message : t("deleteFailed"));
      } finally {
        if (sessionGeneration === sessionGenerationRef.current) {
          setDeletingProvider(false);
        }
      }
      return;
    }

    setDeletingModel(true);
    try {
      await deleteAdminModelEntry(pendingDelete.providerId, pendingDelete.id);
      if (sessionGeneration !== sessionGenerationRef.current) return;
      await entries.refresh();
      await refreshProviders();
      await syncPresets();
      if (sessionGeneration !== sessionGenerationRef.current) return;
      impactRequestRef.current += 1;
      setPendingDelete(null);
      setDeleteImpact(null);
      setDeleteImpactError(false);
      setDeleteImpactLoading(false);
      toast.success(t("modelDeleted"));
    } catch (cause) {
      if (sessionGeneration !== sessionGenerationRef.current) return;
      toast.error(
        cause instanceof Error ? cause.message : t("modelDeleteFailed"),
      );
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        setDeletingModel(false);
      }
    }
  }

  function openModelDialog(model?: ModelEntry) {
    setEditingModel(model ?? null);
    setModelForm(model ? modelFormFromEntry(model) : EMPTY_MODEL);
    setMaxOutputTokensError("");
    setTopKError("");
    setReasoningBudgetError("");
    setExtensionsError("");
    setModelDialogOpen(true);
  }

  async function saveModel() {
    if (
      !selectedProvider ||
      !modelForm.name.trim() ||
      !modelForm.model_id.trim()
    )
      return;
    setMaxOutputTokensError("");
    setTopKError("");
    setReasoningBudgetError("");
    setExtensionsError("");
    const sessionGeneration = sessionGenerationRef.current;
    setSavingModel(true);
    try {
      const parsedMaxOutputTokens = parsePositiveIntegerInput(
        modelForm.max_output_tokens,
        65535,
      );
      if (parsedMaxOutputTokens === null) {
        const message = t("invalidMaxOutputTokens");
        setMaxOutputTokensError(message);
        toast.error(message);
        return;
      }

      let providerExtensions: unknown;
      try {
        providerExtensions = JSON.parse(modelForm.extensions.trim() || "{}");
      } catch {
        const message = t("invalidExtensionsJson");
        setExtensionsError(message);
        toast.error(message);
        return;
      }

      if (
        !providerExtensions ||
        typeof providerExtensions !== "object" ||
        Array.isArray(providerExtensions)
      ) {
        const message = t("invalidExtensionsJson");
        setExtensionsError(message);
        toast.error(message);
        return;
      }

      const topKValue = modelForm.topK.trim();
      const reasoningBudgetValue = modelForm.reasoningBudget.trim();
      const responseFormatValue = modelForm.responseFormat.trim();
      const reasoningEffortsList = modelForm.reasoningEfforts
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean);

      const capabilities: Record<string, unknown> = {
        ...editingModel?.capabilities,
        temperature: modelForm.temperature,
        top_p: modelForm.topP,
        thinking: modelForm.thinking,
        reasoning: modelForm.reasoning,
        parallel_tool_calls: modelForm.parallelToolCalls,
        provider_extensions: providerExtensions as Record<string, unknown>,
      };

      if (reasoningEffortsList.length > 0) {
        capabilities.reasoning_efforts = reasoningEffortsList;
      } else if (editingModel) {
        capabilities.reasoning_efforts = null;
      } else {
        delete capabilities.reasoning_efforts;
      }

      if (topKValue) {
        const parsedTopK = parsePositiveIntegerInput(topKValue, 1);
        if (parsedTopK === null) {
          const message = t("invalidTopK");
          setTopKError(message);
          toast.error(message);
          return;
        }
        capabilities.top_k = parsedTopK;
      } else if (editingModel) {
        capabilities.top_k = null;
      } else {
        delete capabilities.top_k;
      }

      if (reasoningBudgetValue) {
        const parsedReasoningBudget = parsePositiveIntegerInput(
          reasoningBudgetValue,
          1,
        );
        if (parsedReasoningBudget === null) {
          const message = t("invalidReasoningBudget");
          setReasoningBudgetError(message);
          toast.error(message);
          return;
        }
        capabilities.reasoning_budget = parsedReasoningBudget;
      } else if (editingModel) {
        capabilities.reasoning_budget = null;
      } else {
        delete capabilities.reasoning_budget;
      }

      if (responseFormatValue) {
        capabilities.response_format = responseFormatValue;
      } else if (editingModel) {
        capabilities.response_format = null;
      } else {
        delete capabilities.response_format;
      }

      const body = {
        name: modelForm.name.trim(),
        model_id: modelForm.model_id.trim(),
        preset_type: modelForm.preset_type,
        max_output_tokens: parsedMaxOutputTokens,
        capabilities,
        is_enabled: modelForm.is_enabled,
        input_price_per_million: numeric(modelForm.input_price_per_million),
        cache_write_input_price_per_million: numeric(
          modelForm.cache_write_input_price_per_million,
        ),
        cache_read_input_price_per_million: numeric(
          modelForm.cache_read_input_price_per_million,
        ),
        output_price_per_million: numeric(modelForm.output_price_per_million),
      };

      if (editingModel)
        await updateAdminModelEntry(selectedProvider.id, editingModel.id, body);
      else await createAdminModelEntry(selectedProvider.id, body);
      if (sessionGeneration !== sessionGenerationRef.current) return;
      await entries.refresh();
      await refreshProviders();
      await syncPresets();
      if (sessionGeneration !== sessionGenerationRef.current) return;
      setModelDialogOpen(false);
      toast.success(t("modelSaved"));
    } catch (cause) {
      if (sessionGeneration !== sessionGenerationRef.current) return;
      toast.error(
        cause instanceof Error ? cause.message : t("modelSaveFailed"),
      );
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        setSavingModel(false);
      }
    }
  }

  async function importCatalogModel(model: (typeof catalog.models)[number]) {
    if (!selectedProvider) return;
    const providerId = selectedProvider.id;
    const importKey = `${providerId}:${model.provider_id}:${model.model_id}`;
    if (importingModelKeysRef.current.has(importKey)) return;

    const sessionGeneration = sessionGenerationRef.current;
    importingModelKeysRef.current.add(importKey);
    setImportingModelKeys((current) => {
      const next = new Set(current);
      next.add(importKey);
      return next;
    });
    try {
      await createAdminModelEntry(providerId, {
        name: model.name,
        model_id: model.model_id,
        catalog_provider_id: model.provider_id,
        catalog_model_id: model.model_id,
        is_enabled: true,
      });
      if (sessionGeneration !== sessionGenerationRef.current) return;
      await entries.refresh();
      await refreshProviders();
      await syncPresets();
      if (sessionGeneration !== sessionGenerationRef.current) return;
      toast.success(t("modelImported"));
    } catch (cause) {
      if (sessionGeneration !== sessionGenerationRef.current) return;
      toast.error(
        cause instanceof Error ? cause.message : t("modelImportFailed"),
      );
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        importingModelKeysRef.current.delete(importKey);
        setImportingModelKeys((current) => {
          if (!current.has(importKey)) return current;
          const next = new Set(current);
          next.delete(importKey);
          return next;
        });
      }
    }
  }

  async function handleSyncCatalog() {
    const sessionGeneration = sessionGenerationRef.current;
    try {
      await catalog.syncNow(catalogQuery, catalogProviderId);
      if (sessionGeneration !== sessionGenerationRef.current) return;
      toast.success(t("syncCatalogSuccess"));
    } catch (cause) {
      if (sessionGeneration !== sessionGenerationRef.current) return;
      toast.error(
        cause instanceof Error ? cause.message : t("syncCatalogFailed"),
      );
    }
  }

  async function handleSaveSyncInterval() {
    const parsed = Math.max(0, Math.min(720, Math.round(Number(syncIntervalDraft) || 0)));
    setSyncIntervalDraft(String(parsed));
    const sessionGeneration = sessionGenerationRef.current;
    setSavingSyncInterval(true);
    try {
      await updateAdminSystemSettings({
        model_catalog_sync_interval_hours: parsed,
      });
      if (sessionGeneration !== sessionGenerationRef.current) return;
      await refetchSystemSettings();
      if (sessionGeneration !== sessionGenerationRef.current) return;
      toast.success(t("catalogIntervalSaved"));
    } catch (cause) {
      if (sessionGeneration !== sessionGenerationRef.current) return;
      toast.error(cause instanceof Error ? cause.message : tc("saveFailed"));
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        setSavingSyncInterval(false);
      }
    }
  }

  const catalogStatusLabel = catalog.status
    ? t(
        `catalogStatus_${catalog.status.status}` as Parameters<typeof t>[0],
      )
    : t("catalogStatus_never");

  return (
    <div className="mx-auto max-w-[1440px] space-y-5 px-4 py-5 md:px-6 md:py-6">
      <section className="paper-panel paper-shell rounded-[1.75rem] border-transparent bg-paper/80 px-5 py-5 shadow-none">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-semibold">{t("title")}</h1>
            <p className="mt-1.5 text-sm leading-6 text-muted-foreground">
              {t("description")}
            </p>
          </div>
          <Button
            onClick={() => {
              setCreateProviderError("");
              setCreateProviderForm(DEFAULT_PROVIDER_FORM);
              setProviderDialogOpen(true);
            }}
          >
            <Plus className="size-4" aria-hidden="true" />
            {t("addProvider")}
          </Button>
        </div>
      </section>

      <div className="grid min-h-[640px] gap-4 lg:grid-cols-[280px_minmax(0,1fr)]">
        <Card className="rounded-[1.25rem] border-paper-border/40 bg-paper/75 shadow-none">
          <CardHeader className="space-y-3 pb-3">
            <CardTitle className="text-base">{t("providers")}</CardTitle>
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
                aria-hidden="true"
              />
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
                  onClick={() => {
                    selectedProviderIdRef.current = provider.id;
                    decryptRequestRef.current += 1;
                    setDecryptingKey(false);
                    setRevealedStoredKey(null);
                    setProviderSecretVisible(false);
                    setSelectedId(provider.id);
                  }}
                  className={`flex w-full items-center justify-between gap-2 rounded-lg px-3 py-3 text-left transition-colors ${provider.id === selectedId ? "bg-gold-soft/70 text-foreground" : "text-muted-foreground hover:bg-paper-muted/60 hover:text-foreground"}`}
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
                  <ProviderStatusBadge
                    provider={provider}
                    failedValidationIds={failedValidationIds}
                    compact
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
                  <CardTitle className="flex flex-wrap items-center gap-2 text-lg">
                    {selectedProvider.display_name}
                    <ProviderStatusBadge
                      provider={selectedProvider}
                      failedValidationIds={failedValidationIds}
                    />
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
                      <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                    ) : (
                      <RefreshCw className="size-4" aria-hidden="true" />
                    )}
                    {t("validate")}
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={requestDeleteProvider}
                    disabled={deletingProvider}
                    aria-label={t("deleteProvider")}
                    title={t("deleteProvider")}
                  >
                    <Trash2 className="size-4 text-destructive" aria-hidden="true" />
                  </Button>
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-6 pt-5">
              {providerFormError ? (
                <p
                  role="alert"
                  className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
                >
                  {providerFormError}
                </p>
              ) : null}
              <section className="grid gap-4 md:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="provider-edit-display-name">
                    {t("displayName")}
                  </Label>
                  <Input
                    id="provider-edit-display-name"
                    value={providerForm.display_name}
                    onChange={(event) => {
                      if (providerFormError) setProviderFormError("");
                      setProviderForm((current) => ({
                        ...current,
                        display_name: event.target.value,
                      }));
                    }}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="provider-edit-key">{t("providerKey")}</Label>
                  <Input
                    id="provider-edit-key"
                    value={providerForm.provider_key}
                    onChange={(event) => {
                      if (providerFormError) setProviderFormError("");
                      setProviderForm((current) => ({
                        ...current,
                        provider_key: event.target.value,
                      }));
                    }}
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
                    <SelectTrigger aria-label={t("adapter")}>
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
                  <Label htmlFor="provider-edit-base-url">{t("baseUrl")}</Label>
                  <Input
                    id="provider-edit-base-url"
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
                  <Label htmlFor="provider-edit-api-key">{t("apiKey")}</Label>
                  <div className="flex flex-wrap gap-2">
                    <Input
                      id="provider-edit-api-key"
                      className="min-w-[200px] flex-1"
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
                        <EyeOff className="size-4" aria-hidden="true" />
                      ) : (
                        <Eye className="size-4" aria-hidden="true" />
                      )}
                    </Button>
                    {selectedProvider.key_hint ? (
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={decryptingKey}
                        onClick={() => void handleDecryptStoredKey()}
                        className="gap-1.5"
                      >
                        {decryptingKey ? (
                          <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                        ) : (
                          <KeyRound className="size-4" aria-hidden="true" />
                        )}
                        {t("decryptStoredKey")}
                      </Button>
                    ) : null}
                  </div>
                  {revealedStoredKey ? (
                    <div className="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-paper-border/50 bg-paper-muted/50 px-3 py-2 text-xs">
                      <div className="min-w-0 flex-1 space-y-0.5">
                        <p className="text-muted-foreground">
                          {t("storedKeyRevealed")}
                        </p>
                        <p className="break-all font-mono text-foreground">
                          {revealedStoredKey}
                        </p>
                      </div>
                      <div className="flex shrink-0 gap-1">
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={() => void handleCopyStoredKey()}
                          className="h-7 gap-1 px-2 text-xs"
                        >
                          <Copy className="size-3.5" aria-hidden="true" />
                          {tc("copy")}
                        </Button>
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={() => setRevealedStoredKey(null)}
                          className="h-7 px-2 text-xs"
                        >
                          {t("hideStoredKey")}
                        </Button>
                      </div>
                    </div>
                  ) : null}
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
                  onClick={() => void saveProvider("update")}
                  disabled={savingProvider}
                >
                  {savingProvider ? (
                    <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                  ) : (
                    <Save className="size-4" aria-hidden="true" />
                  )}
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
                    <Plus className="size-4" aria-hidden="true" />
                    {t("addModel")}
                  </Button>
                </div>
                <div className="relative mt-4">
                  <Search
                    className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
                    aria-hidden="true"
                  />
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
                  ) : entries.error ? (
                    <p role="alert" className="p-4 text-sm text-destructive">
                      {entries.error}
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
                          {modelCapabilityBadges(model.capabilities).length > 0 ? (
                            <div className="mt-1.5 flex flex-wrap gap-1">
                              {modelCapabilityBadges(model.capabilities).map((tag) => (
                                <span
                                  key={tag}
                                  className="rounded-full bg-paper-muted/70 px-2 py-0.5 font-mono text-[10px] text-muted-foreground"
                                >
                                  {tag}
                                </span>
                              ))}
                            </div>
                          ) : null}
                        </div>
                        <div className="flex gap-1">
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => openModelDialog(model)}
                            aria-label={t("editModel", { name: model.name })}
                            title={t("editModel", { name: model.name })}
                          >
                            <Pencil className="size-4" aria-hidden="true" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => requestDeleteModel(model)}
                            aria-label={t("deleteModel", { name: model.name })}
                            title={t("deleteModel", { name: model.name })}
                          >
                            <Trash2 className="size-4 text-destructive" aria-hidden="true" />
                          </Button>
                        </div>
                      </div>
                    ))
                  )}
                  {!entries.loading &&
                  !entries.error &&
                  visibleModels.length === 0 ? (
                    <p className="p-4 text-sm text-muted-foreground">
                      {t("noModels")}
                    </p>
                  ) : null}
                </div>
              </section>

              <section className="border-t border-paper-border/35 pt-5">
                <div className="flex flex-wrap items-end justify-between gap-3">
                  <div className="space-y-1">
                    <h2 className="text-base font-semibold">{t("catalog")}</h2>
                    <p className="text-sm text-muted-foreground">
                      {t("catalogDescription")}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {t("catalogStatusSummary", {
                        status: catalogStatusLabel,
                        providers: catalog.status?.provider_count ?? 0,
                        models: catalog.status?.model_count ?? 0,
                      })}
                      {catalog.status?.last_success_at
                        ? ` · ${t("catalogLastSynced", {
                            time: new Date(
                              catalog.status.last_success_at,
                            ).toLocaleString(locale),
                          })}`
                        : ""}
                    </p>
                  </div>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => void handleSyncCatalog()}
                    disabled={catalog.loading || catalog.syncing}
                  >
                    <RefreshCw
                      className={`size-4 ${catalog.loading || catalog.syncing ? "animate-spin" : ""}`}
                      aria-hidden="true"
                    />
                    {t("syncCatalog")}
                  </Button>
                </div>

                <div className="mt-3 flex flex-wrap items-center gap-2 rounded-lg border border-paper-border/35 bg-paper-muted/35 px-3 py-2">
                  <Label
                    htmlFor="catalog-sync-interval"
                    className="text-xs text-muted-foreground"
                  >
                    {t("catalogIntervalLabel")}
                  </Label>
                  <Input
                    id="catalog-sync-interval"
                    type="number"
                    min={0}
                    max={720}
                    value={syncIntervalDraft}
                    onChange={(event) =>
                      setSyncIntervalDraft(event.target.value)
                    }
                    className="h-8 w-20 text-xs tabular-nums"
                  />
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={savingSyncInterval}
                    onClick={() => void handleSaveSyncInterval()}
                    className="h-8 px-3 text-xs"
                  >
                    {savingSyncInterval ? tc("saving") : tc("save")}
                  </Button>
                </div>

                {catalog.error || catalog.status?.error ? (
                  <p
                    role="alert"
                    className="mt-3 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
                  >
                    {catalog.error || catalog.status?.error}
                  </p>
                ) : null}

                <form
                  onSubmit={(event) => {
                    event.preventDefault();
                    void catalog.refresh(catalogQuery, catalogProviderId);
                  }}
                  className="mt-3 flex flex-col gap-2 sm:flex-row"
                >
                  {catalog.providers.length > 0 ? (
                    <Select
                      value={catalogProviderId || "all"}
                      onValueChange={(value) => {
                        const next = value === "all" ? "" : value;
                        setCatalogProviderId(next);
                        void catalog.refresh(catalogQuery, next);
                      }}
                    >
                      <SelectTrigger
                        className="w-full sm:w-[200px]"
                        aria-label={t("catalogProviderAll")}
                      >
                        <SelectValue placeholder={t("catalogProviderAll")} />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="all">
                          {t("catalogProviderAll")}
                        </SelectItem>
                        {catalog.providers.map((provider) => (
                          <SelectItem
                            key={provider.provider_id}
                            value={provider.provider_id}
                          >
                            {provider.name}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  ) : null}
                  <Input
                    aria-label={t("searchCatalog")}
                    value={catalogQuery}
                    onChange={(event) => setCatalogQuery(event.target.value)}
                    placeholder={t("searchCatalog")}
                    className="flex-1"
                  />
                  <Button type="submit" variant="outline">
                    <Search className="size-4" aria-hidden="true" />
                    {t("search")}
                  </Button>
                </form>

                {catalogTruncated ? (
                  <div
                    role="status"
                    className="mt-3 flex items-start gap-2 rounded-lg border border-primary/25 bg-gold-soft/35 px-3 py-2 text-xs text-foreground"
                  >
                    <AlertTriangle className="mt-0.5 size-3.5 shrink-0 text-primary" aria-hidden="true" />
                    <span>
                      {t("catalogTruncated", {
                        shown: visibleCatalogModels.length,
                        total: Math.max(filteredCatalogModels.length, catalog.models.length),
                      })}
                    </span>
                  </div>
                ) : null}

                <div className="mt-3 max-h-64 divide-y divide-paper-border/25 overflow-y-auto rounded-lg border border-paper-border/35">
                  {catalog.loading ? (
                    <p className="p-4 text-sm text-muted-foreground">
                      {tc("loading")}
                    </p>
                  ) : visibleCatalogModels.length === 0 ? (
                    <p className="p-4 text-sm text-muted-foreground">
                      {t("catalogEmpty")}
                    </p>
                  ) : (
                    visibleCatalogModels.map((model) => {
                      const catalogKey = `${model.provider_id}:${model.model_id}`;
                      const importKey = `${selectedProvider.id}:${catalogKey}`;
                      const isImporting = importingModelKeys.has(importKey);
                      const isImported = importedCatalogKeys.has(catalogKey);
                      return (
                        <div
                          key={catalogKey}
                          className="flex items-center justify-between gap-3 px-3 py-2.5"
                        >
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <p className="truncate text-sm font-medium">
                                {model.name}
                              </p>
                              {isImported ? (
                                <Badge variant="outline" className="gap-1 border-moss/35 bg-moss/10 text-[11px]">
                                  <Check className="size-3 text-moss" aria-hidden="true" />
                                  {t("alreadyImported")}
                                </Badge>
                              ) : null}
                            </div>
                            <p className="truncate text-xs text-muted-foreground">
                              {model.provider_name} · {model.model_id}
                            </p>
                          </div>
                          <Button
                            variant="ghost"
                            size="sm"
                            disabled={isImporting || isImported}
                            aria-busy={isImporting ? "true" : undefined}
                            onClick={() => void importCatalogModel(model)}
                          >
                            {isImporting ? (
                              <Loader2
                                className="size-4 animate-spin"
                                aria-hidden="true"
                              />
                            ) : isImported ? (
                              <Check className="size-4 text-moss" aria-hidden="true" />
                            ) : (
                              <Plus className="size-4" aria-hidden="true" />
                            )}
                            {isImported ? t("alreadyImported") : t("import")}
                          </Button>
                        </div>
                      );
                    })
                  )}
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
        presetsVersion={presetsRevision}
        presetsLoading={presetsLoading}
        presetsError={presetsError}
      />

      <Dialog
        open={providerDialogOpen}
        onOpenChange={(open) => {
          if (savingProvider) return;
          setProviderDialogOpen(open);
          if (!open) setCreateProviderError("");
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t("addProvider")}</DialogTitle>
            <DialogDescription className="sr-only">
              {t("description")}
            </DialogDescription>
          </DialogHeader>
          {createProviderError ? (
            <p
              role="alert"
              className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            >
              {createProviderError}
            </p>
          ) : null}
          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="provider-create-display-name">
                {t("displayName")}
              </Label>
              <Input
                id="provider-create-display-name"
                value={createProviderForm.display_name}
                onChange={(event) => {
                  if (createProviderError) setCreateProviderError("");
                  setCreateProviderForm((current) => ({
                    ...current,
                    display_name: event.target.value,
                  }));
                }}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="provider-create-key">{t("providerKey")}</Label>
              <Input
                id="provider-create-key"
                value={createProviderForm.provider_key}
                onChange={(event) => {
                  if (createProviderError) setCreateProviderError("");
                  setCreateProviderForm((current) => ({
                    ...current,
                    provider_key: event.target.value,
                  }));
                }}
              />
            </div>
            <div className="space-y-1.5">
              <Label>{t("adapter")}</Label>
              <Select
                value={createProviderForm.adapter_kind}
                onValueChange={(value) =>
                  setCreateProviderForm((current) => ({
                    ...current,
                    adapter_kind: value,
                  }))
                }
              >
                <SelectTrigger aria-label={t("adapter")}>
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
              <Label htmlFor="provider-create-base-url">{t("baseUrl")}</Label>
              <Input
                id="provider-create-base-url"
                value={createProviderForm.base_url}
                onChange={(event) =>
                  setCreateProviderForm((current) => ({
                    ...current,
                    base_url: event.target.value,
                  }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="provider-create-api-key">{t("apiKey")}</Label>
              <Input
                id="provider-create-api-key"
                type="password"
                value={createProviderForm.api_key}
                onChange={(event) =>
                  setCreateProviderForm((current) => ({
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
              disabled={savingProvider}
            >
              {tc("cancel")}
            </Button>
            <Button
              onClick={() => void saveProvider("create")}
              disabled={savingProvider || !createProviderForm.api_key.trim()}
            >
              {savingProvider ? (
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              ) : (
                <Plus className="size-4" aria-hidden="true" />
              )}
              {t("create")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog
        open={modelDialogOpen}
        onOpenChange={(open) => {
          if (savingModel) return;
          setModelDialogOpen(open);
          if (!open) {
            setMaxOutputTokensError("");
            setTopKError("");
            setReasoningBudgetError("");
            setExtensionsError("");
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              {editingModel ? t("editModelTitle") : t("addModel")}
            </DialogTitle>
            <DialogDescription className="sr-only">
              {t("modelsDescription")}
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="model-display-name">
                {t("modelDisplayName")}
              </Label>
              <Input
                id="model-display-name"
                value={modelForm.name}
                onChange={(event) =>
                  setModelForm((current) => ({
                    ...current,
                    name: event.target.value,
                  }))
                }
                placeholder="GPT-5.6 Terra"
              />
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="model-id-input">{t("modelId")}</Label>
              <Input
                id="model-id-input"
                value={modelForm.model_id}
                onChange={(event) =>
                  setModelForm((current) => ({
                    ...current,
                    model_id: event.target.value,
                  }))
                }
                placeholder="gpt-5.6-terra"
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
                <SelectTrigger aria-label={t("modelType")}>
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
              <Label htmlFor="model-max-output-tokens">
                {t("maxOutputTokens")}
              </Label>
              <Input
                id="model-max-output-tokens"
                type="number"
                min={1}
                step={1}
                value={modelForm.max_output_tokens}
                aria-invalid={maxOutputTokensError ? "true" : undefined}
                aria-describedby={
                  maxOutputTokensError
                    ? "model-max-output-tokens-error"
                    : undefined
                }
                onChange={(event) => {
                  if (maxOutputTokensError) setMaxOutputTokensError("");
                  setModelForm((current) => ({
                    ...current,
                    max_output_tokens: event.target.value,
                  }));
                }}
              />
              {maxOutputTokensError ? (
                <p
                  id="model-max-output-tokens-error"
                  role="alert"
                  className="text-xs text-destructive"
                >
                  {maxOutputTokensError}
                </p>
              ) : null}
            </div>
            <div className="grid gap-3 sm:col-span-2 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="model-top-k">{t("topK")}</Label>
                <Input
                  id="model-top-k"
                  type="number"
                  min={1}
                  step={1}
                  value={modelForm.topK}
                  aria-invalid={topKError ? "true" : undefined}
                  aria-describedby={topKError ? "model-top-k-error" : undefined}
                  onChange={(event) => {
                    if (topKError) setTopKError("");
                    setModelForm((current) => ({
                      ...current,
                      topK: event.target.value,
                    }));
                  }}
                />
                {topKError ? (
                  <p
                    id="model-top-k-error"
                    role="alert"
                    className="text-xs text-destructive"
                  >
                    {topKError}
                  </p>
                ) : null}
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="model-reasoning-budget">
                  {t("reasoningBudget")}
                </Label>
                <Input
                  id="model-reasoning-budget"
                  type="number"
                  min={1}
                  step={1}
                  value={modelForm.reasoningBudget}
                  aria-invalid={reasoningBudgetError ? "true" : undefined}
                  aria-describedby={
                    reasoningBudgetError
                      ? "model-reasoning-budget-error"
                      : undefined
                  }
                  onChange={(event) => {
                    if (reasoningBudgetError) setReasoningBudgetError("");
                    setModelForm((current) => ({
                      ...current,
                      reasoningBudget: event.target.value,
                    }));
                  }}
                />
                {reasoningBudgetError ? (
                  <p
                    id="model-reasoning-budget-error"
                    role="alert"
                    className="text-xs text-destructive"
                  >
                    {reasoningBudgetError}
                  </p>
                ) : null}
              </div>
              <label className="flex items-center gap-2 text-sm">
                <Checkbox
                  checked={modelForm.parallelToolCalls}
                  onCheckedChange={(checked) =>
                    setModelForm((current) => ({
                      ...current,
                      parallelToolCalls: checked === true,
                    }))
                  }
                />
                {t("parallelToolCalls")}
              </label>
              <div className="space-y-1.5">
                <Label htmlFor="model-response-format">
                  {t("responseFormat")}
                </Label>
                <Input
                  id="model-response-format"
                  value={modelForm.responseFormat}
                  onChange={(event) =>
                    setModelForm((current) => ({
                      ...current,
                      responseFormat: event.target.value,
                    }))
                  }
                  placeholder="json_object"
                />
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="model-provider-extensions">
                  {t("providerExtensionsJson")}
                </Label>
                <textarea
                  id="model-provider-extensions"
                  className="min-h-20 w-full rounded-md border bg-background p-2 font-mono text-xs"
                  value={modelForm.extensions}
                  aria-invalid={extensionsError ? "true" : undefined}
                  aria-describedby={
                    extensionsError
                      ? "model-provider-extensions-error"
                      : undefined
                  }
                  onChange={(event) => {
                    if (extensionsError) setExtensionsError("");
                    setModelForm((current) => ({
                      ...current,
                      extensions: event.target.value,
                    }));
                  }}
                />
                {extensionsError ? (
                  <p
                    id="model-provider-extensions-error"
                    role="alert"
                    className="text-xs text-destructive"
                  >
                    {extensionsError}
                  </p>
                ) : null}
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-4 sm:col-span-2">
              <label className="flex items-center gap-2 text-sm">
                <Checkbox
                  checked={modelForm.is_enabled}
                  onCheckedChange={(checked) =>
                    setModelForm((current) => ({
                      ...current,
                      is_enabled: checked === true,
                    }))
                  }
                />
                {t("modelEnabled")}
              </label>
              <label className="flex items-center gap-2 text-sm">
                <Checkbox
                  checked={modelForm.temperature}
                  onCheckedChange={(checked) =>
                    setModelForm((current) => ({
                      ...current,
                      temperature: checked === true,
                    }))
                  }
                />
                {t("temperature")}
              </label>
              <label className="flex items-center gap-2 text-sm">
                <Checkbox
                  checked={modelForm.topP}
                  onCheckedChange={(checked) =>
                    setModelForm((current) => ({
                      ...current,
                      topP: checked === true,
                    }))
                  }
                />
                {t("topP")}
              </label>
              <label className="flex items-center gap-2 text-sm">
                <Checkbox
                  checked={modelForm.thinking}
                  onCheckedChange={(checked) =>
                    setModelForm((current) => ({
                      ...current,
                      thinking: checked === true,
                    }))
                  }
                />
                {t("thinking")}
              </label>
              <label className="flex items-center gap-2 text-sm">
                <Checkbox
                  checked={modelForm.reasoning}
                  onCheckedChange={(checked) =>
                    setModelForm((current) => ({
                      ...current,
                      reasoning: checked === true,
                    }))
                  }
                />
                {t("reasoning")}
              </label>
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="model-reasoning-efforts">
                {t("reasoningEfforts")}
              </Label>
              <Input
                id="model-reasoning-efforts"
                value={modelForm.reasoningEfforts}
                onChange={(event) =>
                  setModelForm((current) => ({
                    ...current,
                    reasoningEfforts: event.target.value,
                  }))
                }
                placeholder={t("reasoningEffortsPlaceholder")}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="model-input-price">{t("inputPrice")}</Label>
              <Input
                id="model-input-price"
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
              <Label htmlFor="model-output-price">{t("outputPrice")}</Label>
              <Input
                id="model-output-price"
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
            <div className="space-y-1.5">
              <Label htmlFor="model-cache-write-price">
                {t("cacheWritePrice")}
              </Label>
              <Input
                id="model-cache-write-price"
                type="number"
                min={0}
                step="any"
                value={modelForm.cache_write_input_price_per_million}
                onChange={(event) =>
                  setModelForm((current) => ({
                    ...current,
                    cache_write_input_price_per_million: event.target.value,
                  }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="model-cache-read-price">
                {t("cacheReadPrice")}
              </Label>
              <Input
                id="model-cache-read-price"
                type="number"
                min={0}
                step="any"
                value={modelForm.cache_read_input_price_per_million}
                onChange={(event) =>
                  setModelForm((current) => ({
                    ...current,
                    cache_read_input_price_per_million: event.target.value,
                  }))
                }
              />
            </div>
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setModelDialogOpen(false)}
              disabled={savingModel}
            >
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
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              ) : (
                <Save className="size-4" aria-hidden="true" />
              )}
              {tc("save")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <AlertDialog
        open={!!pendingDelete}
        onOpenChange={(open) => {
          if (!open && !deletingTarget) {
            impactRequestRef.current += 1;
            setPendingDelete(null);
            setDeleteImpact(null);
            setDeleteImpactLoading(false);
            setDeleteImpactError(false);
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {pendingDelete?.kind === "provider"
                ? t("deleteProvider")
                : t("deleteModelTitle")}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {pendingDelete
                ? pendingDelete.kind === "provider"
                  ? t("deleteConfirm", { name: pendingDelete.name })
                  : t("modelDeleteConfirm", { name: pendingDelete.name })
                : ""}
            </AlertDialogDescription>
          </AlertDialogHeader>
          {pendingDelete ? (
            <div className="rounded-lg border border-paper-border/60 bg-paper-muted/40 px-3 py-2.5 text-xs">
              {deleteImpactLoading ? (
                <p className="flex items-center gap-2 text-muted-foreground">
                  <Loader2 className="size-3.5 animate-spin" aria-hidden="true" />
                  {t("impactLoading")}
                </p>
              ) : deleteImpactError ? (
                <p className="flex items-center gap-1.5 text-destructive">
                  <AlertTriangle className="size-3.5 shrink-0" aria-hidden="true" />
                  {t("impactLoadFailed")}
                </p>
              ) : deleteImpact ? (
                <div className="space-y-1.5">
                  <p className="font-medium text-foreground">
                    {t("impactSummaryTitle")}
                  </p>
                  <ul className="grid gap-1 tabular-nums text-muted-foreground sm:grid-cols-2">
                    {pendingDelete.kind === "provider" ? (
                      <li>
                        {t("impactModelEntries", {
                          count: deleteImpact.model_entries_count,
                        })}
                      </li>
                    ) : null}
                    <li>
                      {t("impactConversations", {
                        count: deleteImpact.conversations_count,
                      })}
                    </li>
                    <li>
                      {t("impactUserProfiles", {
                        count: deleteImpact.user_profiles_count,
                      })}
                    </li>
                    <li>
                      {t("impactTaskDefaults", {
                        count: deleteImpact.task_defaults_count,
                      })}
                    </li>
                    <li>
                      {t("impactPromptTemplates", {
                        count: deleteImpact.prompt_templates_count,
                      })}
                    </li>
                  </ul>
                </div>
              ) : null}
            </div>
          ) : null}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deletingTarget}>
              {tc("cancel")}
            </AlertDialogCancel>
            <AlertDialogAction
              onClick={(event) => {
                event.preventDefault();
                void confirmDelete();
              }}
              disabled={deletingTarget}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {deletingTarget ? tc("deleting") : tc("delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
