"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { toast } from "sonner";
import {
  AlertTriangle,
  Ban,
  Check,
  Copy,
  Download,
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
  Pencil,
  Plus,
  RefreshCw,
  Save,
  Search,
  Sparkles,
  Trash2,
  Unlink,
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
import {
  type CatalogMatchCandidate,
  type CatalogModelCard,
  matchAdminModelCatalog,
  useAdminModelCatalog,
} from "@/hooks/use-admin-model-catalog";
import {
  createAdminModelEntry,
  createAdminModelProvider,
  decryptAdminModelProviderKey,
  deleteAdminModelEntry,
  deleteAdminModelProvider,
  discoverAdminModelProviderModels,
  type DiscoveredProviderModel,
  fetchAdminModelPresetImpact,
  fetchAdminModelProviderImpact,
  type ModelEntry,
  type ModelEntryCreate,
  type ModelReferenceImpact,
  type ProviderConfig,
  type ProviderConfigUpdate,
  type ProviderModelDiscoveryResult,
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

function isAbortError(cause: unknown): boolean {
  return (
    (cause instanceof DOMException && cause.name === "AbortError") ||
    (typeof cause === "object" &&
      cause !== null &&
      "name" in cause &&
      (cause as { name?: unknown }).name === "AbortError")
  );
}

function providerCatalogHint(provider: ProviderConfig | null): string | undefined {
  if (!provider) return undefined;
  if (provider.catalog_provider_id?.trim()) {
    return provider.catalog_provider_id.trim();
  }
  const key = provider.provider_key.trim().toLowerCase();
  if (
    [
      "openai",
      "anthropic",
      "claude",
      "google",
      "gemini",
      "deepseek",
      "xai",
      "alibaba",
      "zhipuai",
      "moonshotai",
    ].includes(key)
  ) {
    return key;
  }
  return undefined;
}

function readCardNumber(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function formatCompactTokens(tokens: number | null): string | null {
  if (tokens === null || tokens <= 0) return null;
  if (tokens >= 1_000_000) {
    const millions = tokens / 1_000_000;
    return `${Number.isInteger(millions) ? millions : millions.toFixed(1)}M`;
  }
  if (tokens >= 1_000) {
    const thousands = tokens / 1_000;
    return `${Number.isInteger(thousands) ? thousands : thousands.toFixed(1)}k`;
  }
  return String(tokens);
}

function formatCatalogPriceSummary(card: CatalogModelCard): string | null {
  const cost = (card.metadata?.cost ?? card.pricing ?? {}) as Record<
    string,
    unknown
  >;
  const input = readCardNumber(cost.input);
  const output = readCardNumber(cost.output);
  if (input === null && output === null) return null;
  const format = (amount: number | null) =>
    amount === null ? "-" : `$${Number(amount.toFixed(4))}`;
  return `${format(input)} / ${format(output)}`;
}

function applyCatalogCardToForm(
  card: CatalogModelCard,
  current: ModelForm,
  options: { fillName: boolean; fillModelId: boolean },
): ModelForm {
  const caps = (card.metadata?.capabilities ?? card.capabilities ?? {}) as Record<
    string,
    unknown
  >;
  const cost = (card.metadata?.cost ?? card.pricing ?? {}) as Record<
    string,
    unknown
  >;
  const limit = (card.metadata?.limit ?? {}) as Record<string, unknown>;
  const maxOutput =
    readCardNumber(limit.output) ?? card.max_output_tokens ?? 65535;
  const efforts = Array.isArray(caps.reasoning_efforts)
    ? caps.reasoning_efforts
        .filter(
          (item): item is string =>
            typeof item === "string" && item.trim().length > 0,
        )
        .join(", ")
    : "";
  return {
    ...current,
    name: options.fillName ? card.name : current.name,
    model_id: options.fillModelId ? card.model_id : current.model_id,
    preset_type:
      card.preset_type === "image_generation" ? "image_generation" : "text",
    max_output_tokens: String(maxOutput),
    temperature: caps.temperature !== false,
    topP: caps.top_p === true,
    thinking: caps.thinking === true,
    reasoning: caps.reasoning === true,
    reasoningEfforts: efforts,
    input_price_per_million: String(readCardNumber(cost.input) ?? 0),
    cache_write_input_price_per_million: String(
      readCardNumber(cost.cache_write) ?? 0,
    ),
    cache_read_input_price_per_million: String(
      readCardNumber(cost.cache_read) ?? 0,
    ),
    output_price_per_million: String(readCardNumber(cost.output) ?? 0),
  };
}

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

  // Remote provider model discovery dialog state
  const [discoveryDialogOpen, setDiscoveryDialogOpen] = useState(false);
  const [discoveryLoading, setDiscoveryLoading] = useState(false);
  const [discoveryError, setDiscoveryError] = useState<string | null>(null);
  const [discoveryResult, setDiscoveryResult] =
    useState<ProviderModelDiscoveryResult | null>(null);
  const [discoveryQuery, setDiscoveryQuery] = useState("");
  const [discoveryUnaddedOnly, setDiscoveryUnaddedOnly] = useState(false);
  const [discoveryMatchedOnly, setDiscoveryMatchedOnly] = useState(false);
  const [selectedDiscoveredIds, setSelectedDiscoveredIds] = useState<Set<string>>(
    () => new Set(),
  );
  const [batchImporting, setBatchImporting] = useState(false);

  // Manual / edit model dialog models.dev auto-match state
  const [matchedCard, setMatchedCard] = useState<CatalogModelCard | null>(null);
  const [pendingAutoMatch, setPendingAutoMatch] =
    useState<CatalogMatchCandidate | null>(null);
  const [matchSuggestions, setMatchSuggestions] = useState<
    CatalogMatchCandidate[]
  >([]);
  const [matchingCatalog, setMatchingCatalog] = useState(false);
  const [noMatchFeedback, setNoMatchFeedback] = useState(false);
  const [specsEdited, setSpecsEdited] = useState(false);
  const [displayNameEdited, setDisplayNameEdited] = useState(false);
  const [modelIdEdited, setModelIdEdited] = useState(false);
  const [dismissedMatchKey, setDismissedMatchKey] = useState<string | null>(null);

  const sessionGenerationRef = useRef(0);
  const selectedProviderIdRef = useRef<string | null>(null);
  const decryptRequestRef = useRef(0);
  const impactRequestRef = useRef(0);
  const discoveryRequestRef = useRef(0);
  const discoveryAbortRef = useRef<AbortController | null>(null);
  const matchRequestRef = useRef(0);
  const matchAbortRef = useRef<AbortController | null>(null);
  const lastAutoQueriedRef = useRef("");
  const modelDialogMetaRef = useRef({
    editingModel: null as ModelEntry | null,
    matchedCard: null as CatalogModelCard | null,
    specsEdited: false,
    displayNameEdited: false,
    modelIdEdited: false,
    dismissedMatchKey: null as string | null,
  });

  const selectedProvider =
    providers.find((provider) => provider.id === selectedId) ?? null;
  const entries = useAdminModelEntries(selectedId);
  const selectedProviderId = selectedProvider?.id ?? null;
  const selectedProviderKey = selectedProvider?.provider_key ?? "";
  const selectedProviderCatalogId = selectedProvider?.catalog_provider_id ?? null;
  const selectedProviderDisplayName = selectedProvider?.display_name ?? "";
  const selectedProviderAdapterKind =
    selectedProvider?.adapter_kind ?? "openai";
  const selectedProviderBaseUrl = selectedProvider?.base_url ?? "";
  const selectedProviderEnabled = selectedProvider?.is_enabled ?? true;
  const selectedProviderCatalogHint = useMemo(
    () => providerCatalogHint(selectedProvider),
    [selectedProvider],
  );
  const supportsRemoteDiscovery = selectedProviderAdapterKind !== "novelai";
  const deletingTarget = deletingProvider || deletingModel;

  useEffect(() => {
    modelDialogMetaRef.current = {
      editingModel,
      matchedCard,
      specsEdited,
      displayNameEdited,
      modelIdEdited,
      dismissedMatchKey,
    };
  }, [
    editingModel,
    matchedCard,
    specsEdited,
    displayNameEdited,
    modelIdEdited,
    dismissedMatchKey,
  ]);

  const syncPresets = useCallback(async () => {
    await refreshPresets();
    setPresetsRevision((current) => current + 1);
  }, [refreshPresets]);

  const resetModelMatchState = useCallback(() => {
    matchRequestRef.current += 1;
    matchAbortRef.current?.abort();
    matchAbortRef.current = null;
    lastAutoQueriedRef.current = "";
    setMatchedCard(null);
    setPendingAutoMatch(null);
    setMatchSuggestions([]);
    setMatchingCatalog(false);
    setNoMatchFeedback(false);
    setSpecsEdited(false);
    setDisplayNameEdited(false);
    setModelIdEdited(false);
    setDismissedMatchKey(null);
  }, []);

  const resetDiscoveryState = useCallback(() => {
    discoveryRequestRef.current += 1;
    discoveryAbortRef.current?.abort();
    discoveryAbortRef.current = null;
    setDiscoveryDialogOpen(false);
    setDiscoveryLoading(false);
    setDiscoveryError(null);
    setDiscoveryResult(null);
    setDiscoveryQuery("");
    setDiscoveryUnaddedOnly(false);
    setDiscoveryMatchedOnly(false);
    setSelectedDiscoveredIds(new Set());
    setBatchImporting(false);
  }, []);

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

  useEffect(() => {
    const unregister = registerSessionReset(() => {
      sessionGenerationRef.current += 1;
      decryptRequestRef.current += 1;
      impactRequestRef.current += 1;
      selectedProviderIdRef.current = null;
      resetDiscoveryState();
      resetModelMatchState();
      setPresetsRevision(0);
      setSelectedId(null);
      setProviderQuery("");
      setModelQuery("");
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
    });
    return () => {
      discoveryAbortRef.current?.abort();
      matchAbortRef.current?.abort();
      unregister();
    };
  }, [resetDiscoveryState, resetModelMatchState]);

  useEffect(() => {
    const providerChanged =
      selectedProviderIdRef.current !== selectedProviderId;
    selectedProviderIdRef.current = selectedProviderId;
    if (providerChanged) {
      decryptRequestRef.current += 1;
      setDecryptingKey(false);
      setProviderSecretVisible(false);
      resetDiscoveryState();
      resetModelMatchState();
      setModelDialogOpen(false);
      setEditingModel(null);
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
    resetDiscoveryState,
    resetModelMatchState,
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
  const existingModelIds = useMemo(
    () => new Set(entries.models.map((model) => model.model_name)),
    [entries.models],
  );
  const discoveredModelsWithStatus = useMemo(() => {
    const items = discoveryResult?.models ?? [];
    return items.map((item) => ({
      ...item,
      already_added: item.already_added || existingModelIds.has(item.model_id),
    }));
  }, [discoveryResult, existingModelIds]);
  const filteredDiscoveredModels = useMemo(() => {
    const query = discoveryQuery.trim().toLowerCase();
    return discoveredModelsWithStatus.filter((item) => {
      if (discoveryUnaddedOnly && item.already_added) return false;
      if (discoveryMatchedOnly && !item.matched_catalog) return false;
      if (!query) return true;
      return `${item.model_id} ${item.display_name} ${item.matched_catalog?.name ?? ""} ${item.matched_catalog?.provider_name ?? ""}`
        .toLowerCase()
        .includes(query);
    });
  }, [
    discoveredModelsWithStatus,
    discoveryMatchedOnly,
    discoveryQuery,
    discoveryUnaddedOnly,
  ]);
  const visibleSelectableDiscoveredIds = useMemo(
    () =>
      filteredDiscoveredModels
        .filter((item) => !item.already_added)
        .map((item) => item.model_id),
    [filteredDiscoveredModels],
  );
  const activeSelectedDiscoveredCount = useMemo(() => {
    let count = 0;
    for (const item of discoveredModelsWithStatus) {
      if (!item.already_added && selectedDiscoveredIds.has(item.model_id)) {
        count += 1;
      }
    }
    return count;
  }, [discoveredModelsWithStatus, selectedDiscoveredIds]);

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

  const formatCardSpecSummary = useCallback(
    (card: CatalogModelCard) => {
      const limit = (card.metadata?.limit ?? {}) as Record<string, unknown>;
      const contextTokens = formatCompactTokens(
        readCardNumber(limit.context) ?? card.context_window,
      );
      const outputTokens = formatCompactTokens(
        readCardNumber(limit.output) ?? card.max_output_tokens,
      );
      const priceSummary = formatCatalogPriceSummary(card);
      const parts: string[] = [];
      if (contextTokens) {
        parts.push(t("cardContextWindow", { value: contextTokens }));
      }
      if (outputTokens) {
        parts.push(t("cardMaxOutput", { value: outputTokens }));
      }
      if (priceSummary) {
        parts.push(priceSummary);
      }
      return parts.join(" · ");
    },
    [t],
  );

  const runCatalogMatch = useCallback(
    async (
      rawQuery: string,
      source: "model_id" | "name",
      explicit: boolean,
    ) => {
      const query = rawQuery.trim();
      if (query.length < 2) {
        matchRequestRef.current += 1;
        matchAbortRef.current?.abort();
        matchAbortRef.current = null;
        setMatchingCatalog(false);
        setMatchSuggestions([]);
        setPendingAutoMatch(null);
        setNoMatchFeedback(false);
        if (!modelDialogMetaRef.current.editingModel && !query) {
          setMatchedCard(null);
        }
        return;
      }

      matchAbortRef.current?.abort();
      const controller = new AbortController();
      matchAbortRef.current = controller;
      const requestId = ++matchRequestRef.current;
      const sessionGeneration = sessionGenerationRef.current;
      const providerId = selectedProviderIdRef.current;

      setMatchingCatalog(true);
      setNoMatchFeedback(false);
      try {
        const result = await matchAdminModelCatalog(query, {
          providerHint: selectedProviderCatalogHint,
          limit: 6,
          signal: controller.signal,
        });
        if (
          sessionGeneration !== sessionGenerationRef.current ||
          requestId !== matchRequestRef.current ||
          providerId !== selectedProviderIdRef.current
        ) {
          return;
        }

        const auto = result.auto_match ?? null;
        const suggestions = result.suggestions ?? [];
        setMatchSuggestions(suggestions);

        const meta = modelDialogMetaRef.current;
        if (auto) {
          const cardKey = `${auto.provider_id}:${auto.model_id}`;
          if (!explicit && meta.dismissedMatchKey === cardKey) {
            setPendingAutoMatch(null);
          } else if (!meta.editingModel && !meta.specsEdited) {
            setMatchedCard(auto);
            setPendingAutoMatch(null);
            setModelForm((current) => {
              const fillName =
                !meta.displayNameEdited || current.name.trim().length === 0;
              const fillModelId =
                source === "name" &&
                (!meta.modelIdEdited || current.model_id.trim().length === 0);
              const next = applyCatalogCardToForm(auto, current, {
                fillName,
                fillModelId,
              });
              if (fillModelId && next.model_id.trim()) {
                lastAutoQueriedRef.current = next.model_id.trim();
              }
              return next;
            });
          } else {
            setPendingAutoMatch(auto);
          }
        } else {
          setPendingAutoMatch(null);
          if (!meta.editingModel && !meta.specsEdited && meta.matchedCard) {
            setMatchedCard(null);
          }
          if (explicit && suggestions.length === 0) {
            setNoMatchFeedback(true);
          }
        }
      } catch (cause) {
        if (
          isAbortError(cause) ||
          sessionGeneration !== sessionGenerationRef.current ||
          requestId !== matchRequestRef.current ||
          providerId !== selectedProviderIdRef.current
        ) {
          return;
        }
        if (explicit) {
          setNoMatchFeedback(true);
        }
      } finally {
        if (
          sessionGeneration === sessionGenerationRef.current &&
          requestId === matchRequestRef.current
        ) {
          setMatchingCatalog(false);
        }
      }
    },
    [selectedProviderCatalogHint],
  );

  useEffect(() => {
    if (!modelDialogOpen) return;
    const trimmedModelId = modelForm.model_id.trim();
    const trimmedName = modelForm.name.trim();
    const active =
      trimmedModelId.length >= 2
        ? { query: trimmedModelId, source: "model_id" as const }
        : !trimmedModelId && trimmedName.length >= 2
          ? { query: trimmedName, source: "name" as const }
          : null;

    if (!active) {
      matchRequestRef.current += 1;
      matchAbortRef.current?.abort();
      matchAbortRef.current = null;
      lastAutoQueriedRef.current = "";
      setMatchingCatalog(false);
      setMatchSuggestions([]);
      setPendingAutoMatch(null);
      setNoMatchFeedback(false);
      if (
        !trimmedModelId &&
        !trimmedName &&
        !modelDialogMetaRef.current.editingModel
      ) {
        setMatchedCard(null);
      }
      return;
    }

    if (lastAutoQueriedRef.current === active.query) {
      return;
    }

    const timer = window.setTimeout(() => {
      lastAutoQueriedRef.current = active.query;
      void runCatalogMatch(active.query, active.source, false);
    }, 220);

    return () => {
      window.clearTimeout(timer);
    };
  }, [
    modelDialogOpen,
    modelForm.model_id,
    modelForm.name,
    selectedProviderId,
    selectedProviderCatalogId,
    selectedProviderKey,
    runCatalogMatch,
  ]);

  function openModelDialog(model?: ModelEntry) {
    resetModelMatchState();
    setEditingModel(model ?? null);
    setModelForm(model ? modelFormFromEntry(model) : EMPTY_MODEL);
    if (model) {
      lastAutoQueriedRef.current = model.model_name.trim();
      setDisplayNameEdited(true);
      setModelIdEdited(true);
    }
    setMaxOutputTokensError("");
    setTopKError("");
    setReasoningBudgetError("");
    setExtensionsError("");
    setModelDialogOpen(true);
  }

  function openModelDialogFromDiscovered(item: DiscoveredProviderModel) {
    resetModelMatchState();
    setDiscoveryDialogOpen(false);
    setEditingModel(null);
    const baseForm: ModelForm = {
      ...EMPTY_MODEL,
      model_id: item.model_id,
      name: item.display_name,
    };
    const nextForm = item.matched_catalog
      ? applyCatalogCardToForm(item.matched_catalog, baseForm, {
          fillName: item.display_name === item.model_id,
          fillModelId: false,
        })
      : baseForm;
    setModelForm(nextForm);
    setMatchedCard(item.matched_catalog);
    setModelIdEdited(true);
    setDisplayNameEdited(item.display_name !== item.model_id);
    setSpecsEdited(false);
    lastAutoQueriedRef.current = item.model_id.trim();
    setMaxOutputTokensError("");
    setTopKError("");
    setReasoningBudgetError("");
    setExtensionsError("");
    setModelDialogOpen(true);
  }

  function handleApplyCatalogCard(card: CatalogModelCard) {
    const trimmedModelId = modelForm.model_id.trim();
    const shouldFillModelId =
      trimmedModelId.length === 0 ||
      (!trimmedModelId.includes("/") &&
        (!modelIdEdited ||
          card.model_id.toLowerCase().includes(trimmedModelId.toLowerCase()) ||
          card.name.toLowerCase().includes(trimmedModelId.toLowerCase())));
    const shouldFillName =
      !displayNameEdited ||
      modelForm.name.trim().length === 0 ||
      (trimmedModelId.length === 0 &&
        card.name
          .toLowerCase()
          .includes(modelForm.name.trim().toLowerCase()));
    const nextForm = applyCatalogCardToForm(card, modelForm, {
      fillName: shouldFillName,
      fillModelId: shouldFillModelId,
    });
    setModelForm(nextForm);
    setMatchedCard(card);
    setPendingAutoMatch(null);
    setMatchSuggestions([]);
    setDismissedMatchKey(null);
    setNoMatchFeedback(false);
    setSpecsEdited(false);
    if (shouldFillModelId) {
      setModelIdEdited(true);
    }
    lastAutoQueriedRef.current = nextForm.model_id.trim();
  }

  function handleUnlinkCatalogCard() {
    if (matchedCard) {
      setDismissedMatchKey(`${matchedCard.provider_id}:${matchedCard.model_id}`);
    }
    setMatchedCard(null);
    setPendingAutoMatch(null);
  }

  function updateModelSpecForm(updater: (current: ModelForm) => ModelForm) {
    setSpecsEdited(true);
    setModelForm(updater);
  }

  async function fetchProviderModels(providerId: string) {
    discoveryAbortRef.current?.abort();
    const controller = new AbortController();
    discoveryAbortRef.current = controller;
    const requestId = ++discoveryRequestRef.current;
    const sessionGeneration = sessionGenerationRef.current;

    setDiscoveryLoading(true);
    setDiscoveryError(null);
    try {
      const result = await discoverAdminModelProviderModels(providerId, {
        signal: controller.signal,
      });
      if (
        sessionGeneration !== sessionGenerationRef.current ||
        requestId !== discoveryRequestRef.current ||
        selectedProviderIdRef.current !== providerId
      ) {
        return;
      }
      setDiscoveryResult(result);
      setSelectedDiscoveredIds(new Set());
    } catch (cause) {
      if (
        isAbortError(cause) ||
        sessionGeneration !== sessionGenerationRef.current ||
        requestId !== discoveryRequestRef.current ||
        selectedProviderIdRef.current !== providerId
      ) {
        return;
      }
      const message =
        cause instanceof Error ? cause.message : t("fetchModelsFailed");
      setDiscoveryError(message);
      toast.error(message);
    } finally {
      if (
        sessionGeneration === sessionGenerationRef.current &&
        requestId === discoveryRequestRef.current &&
        selectedProviderIdRef.current === providerId
      ) {
        setDiscoveryLoading(false);
      }
    }
  }

  function openDiscoveryDialog() {
    if (!selectedProvider || !supportsRemoteDiscovery) return;
    setDiscoveryDialogOpen(true);
    setDiscoveryQuery("");
    setDiscoveryUnaddedOnly(false);
    setDiscoveryMatchedOnly(false);
    setSelectedDiscoveredIds(new Set());
    void fetchProviderModels(selectedProvider.id);
  }

  function toggleDiscoveredSelection(modelId: string, checked: boolean) {
    setSelectedDiscoveredIds((current) => {
      const next = new Set(current);
      if (checked) next.add(modelId);
      else next.delete(modelId);
      return next;
    });
  }

  async function handleBatchImportDiscovered() {
    if (!selectedProvider || !discoveryResult || batchImporting) return;
    const providerId = selectedProvider.id;
    const targets = discoveredModelsWithStatus.filter(
      (item) => !item.already_added && selectedDiscoveredIds.has(item.model_id),
    );
    if (targets.length === 0) return;

    const sessionGeneration = sessionGenerationRef.current;
    setBatchImporting(true);
    const succeededIds = new Set<string>();
    let failedCount = 0;
    let firstErrorMessage = "";

    try {
      const batchSize = 4;
      for (let index = 0; index < targets.length; index += batchSize) {
        const chunk = targets.slice(index, index + batchSize);
        const results = await Promise.allSettled(
          chunk.map((item) => {
            const payload: ModelEntryCreate = item.matched_catalog
              ? {
                  name: item.display_name,
                  model_id: item.model_id,
                  preset_type: item.matched_catalog.preset_type,
                  catalog_provider_id: item.matched_catalog.provider_id,
                  catalog_model_id: item.matched_catalog.model_id,
                  is_enabled: true,
                }
              : {
                  name: item.display_name,
                  model_id: item.model_id,
                  preset_type: "text",
                  is_enabled: true,
                };
            return createAdminModelEntry(providerId, payload);
          }),
        );
        if (sessionGeneration !== sessionGenerationRef.current) return;
        results.forEach((outcome, offset) => {
          const item = chunk[offset];
          if (outcome.status === "fulfilled") {
            succeededIds.add(item.model_id);
          } else {
            failedCount += 1;
            if (!firstErrorMessage && outcome.reason instanceof Error) {
              firstErrorMessage = outcome.reason.message;
            }
          }
        });
      }

      if (sessionGeneration !== sessionGenerationRef.current) return;
      if (succeededIds.size > 0) {
        await entries.refresh();
        await refreshProviders();
        await syncPresets();
        if (sessionGeneration !== sessionGenerationRef.current) return;
        setDiscoveryResult((current) => {
          if (!current || current.provider_id !== providerId) return current;
          const nextModels = current.models.map((item) =>
            succeededIds.has(item.model_id)
              ? { ...item, already_added: true }
              : item,
          );
          return {
            ...current,
            models: nextModels,
            already_added_count: nextModels.filter((item) => item.already_added)
              .length,
          };
        });
        setSelectedDiscoveredIds((current) => {
          const next = new Set(current);
          for (const id of succeededIds) next.delete(id);
          return next;
        });
      }

      if (failedCount === 0) {
        setDiscoveryDialogOpen(false);
        toast.success(t("batchImportSuccess", { count: succeededIds.size }));
      } else if (succeededIds.size > 0) {
        toast.error(
          t("batchImportPartial", {
            succeeded: succeededIds.size,
            failed: failedCount,
          }),
        );
      } else {
        toast.error(firstErrorMessage || t("batchImportFailed"));
      }
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        setBatchImporting(false);
      }
    }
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

      const catalogBinding = matchedCard
        ? {
            catalog_provider_id: matchedCard.provider_id,
            catalog_model_id: matchedCard.model_id,
          }
        : {};

      if (editingModel) {
        await updateAdminModelEntry(selectedProvider.id, editingModel.id, {
          name: modelForm.name.trim(),
          model_id: modelForm.model_id.trim(),
          preset_type: modelForm.preset_type,
          ...catalogBinding,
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
        });
      } else if (matchedCard && !specsEdited) {
        await createAdminModelEntry(selectedProvider.id, {
          name: modelForm.name.trim(),
          model_id: modelForm.model_id.trim(),
          preset_type: modelForm.preset_type,
          ...catalogBinding,
          is_enabled: modelForm.is_enabled,
        });
      } else {
        await createAdminModelEntry(selectedProvider.id, {
          name: modelForm.name.trim(),
          model_id: modelForm.model_id.trim(),
          preset_type: modelForm.preset_type,
          ...catalogBinding,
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
        });
      }
      if (sessionGeneration !== sessionGenerationRef.current) return;
      await entries.refresh();
      await refreshProviders();
      await syncPresets();
      if (sessionGeneration !== sessionGenerationRef.current) return;
      setModelDialogOpen(false);
      resetModelMatchState();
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

  async function handleSyncCatalog() {
    const sessionGeneration = sessionGenerationRef.current;
    try {
      await catalog.syncNow();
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
                    resetDiscoveryState();
                    resetModelMatchState();
                    setModelDialogOpen(false);
                    setEditingModel(null);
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
                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={openDiscoveryDialog}
                      disabled={!supportsRemoteDiscovery}
                      title={
                        supportsRemoteDiscovery
                          ? undefined
                          : t("fetchModelsUnsupported")
                      }
                    >
                      <Download className="size-4" aria-hidden="true" />
                      {t("fetchModels")}
                    </Button>
                    <Button size="sm" onClick={() => openModelDialog()}>
                      <Plus className="size-4" aria-hidden="true" />
                      {t("addModel")}
                    </Button>
                  </div>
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
        open={discoveryDialogOpen}
        onOpenChange={(open) => {
          if (batchImporting) return;
          if (!open) {
            discoveryRequestRef.current += 1;
            discoveryAbortRef.current?.abort();
            discoveryAbortRef.current = null;
            setDiscoveryLoading(false);
          }
          setDiscoveryDialogOpen(open);
        }}
      >
        <DialogContent className="sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle className="flex flex-wrap items-center gap-2">
              {t("fetchModelsTitle")}
              {selectedProvider ? (
                <Badge variant="outline" className="font-normal">
                  {selectedProvider.display_name}
                </Badge>
              ) : null}
            </DialogTitle>
            <DialogDescription>
              {t("fetchModelsDescription")}
            </DialogDescription>
          </DialogHeader>

          {discoveryLoading ? (
            <div className="flex items-center justify-center gap-2 rounded-lg border border-paper-border/35 bg-paper-muted/30 py-12 text-sm text-muted-foreground">
              <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              <span>{t("fetchingModels")}</span>
            </div>
          ) : discoveryError ? (
            <div className="space-y-3 rounded-lg border border-destructive/30 bg-destructive/10 p-4 text-sm text-destructive">
              <p role="alert" className="flex items-start gap-2">
                <AlertTriangle
                  className="mt-0.5 size-4 shrink-0"
                  aria-hidden="true"
                />
                <span>{discoveryError}</span>
              </p>
              {selectedProvider ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => void fetchProviderModels(selectedProvider.id)}
                >
                  <RefreshCw className="size-3.5" aria-hidden="true" />
                  {t("refetchModels")}
                </Button>
              ) : null}
            </div>
          ) : discoveryResult ? (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-paper-border/40 bg-paper-muted/35 px-3 py-2 text-xs text-muted-foreground">
                <span>
                  {t("discoveredSummary", {
                    total: discoveredModelsWithStatus.length,
                    matched: discoveryResult.matched_count,
                    added: discoveredModelsWithStatus.filter(
                      (item) => item.already_added,
                    ).length,
                  })}
                </span>
                {selectedProvider ? (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="h-7 px-2 text-xs"
                    disabled={batchImporting}
                    onClick={() =>
                      void fetchProviderModels(selectedProvider.id)
                    }
                  >
                    <RefreshCw className="size-3.5" aria-hidden="true" />
                    {t("refetchModels")}
                  </Button>
                ) : null}
              </div>

              <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
                <div className="relative flex-1">
                  <Search
                    className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
                    aria-hidden="true"
                  />
                  <Input
                    aria-label={t("searchDiscoveredModels")}
                    value={discoveryQuery}
                    onChange={(event) => setDiscoveryQuery(event.target.value)}
                    placeholder={t("searchDiscoveredModels")}
                    className="pl-9"
                  />
                </div>
                <div className="flex flex-wrap items-center gap-3 text-xs">
                  <label className="flex items-center gap-1.5">
                    <Checkbox
                      checked={discoveryUnaddedOnly}
                      onCheckedChange={(checked) =>
                        setDiscoveryUnaddedOnly(checked === true)
                      }
                    />
                    {t("filterUnaddedOnly")}
                  </label>
                  <label className="flex items-center gap-1.5">
                    <Checkbox
                      checked={discoveryMatchedOnly}
                      onCheckedChange={(checked) =>
                        setDiscoveryMatchedOnly(checked === true)
                      }
                    />
                    {t("filterMatchedOnly")}
                  </label>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                <div className="flex items-center gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="h-7 px-2.5 text-xs"
                    disabled={
                      batchImporting ||
                      visibleSelectableDiscoveredIds.length === 0
                    }
                    onClick={() =>
                      setSelectedDiscoveredIds((current) => {
                        const next = new Set(current);
                        for (const id of visibleSelectableDiscoveredIds) {
                          next.add(id);
                        }
                        return next;
                      })
                    }
                  >
                    {t("selectAllVisible")}
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="h-7 px-2.5 text-xs"
                    disabled={
                      batchImporting || activeSelectedDiscoveredCount === 0
                    }
                    onClick={() => setSelectedDiscoveredIds(new Set())}
                  >
                    {t("clearSelection")}
                  </Button>
                </div>
                <span className="tabular-nums">
                  {t("selectedModelsCount", {
                    count: activeSelectedDiscoveredCount,
                  })}
                </span>
              </div>

              <div className="max-h-80 divide-y divide-paper-border/25 overflow-y-auto rounded-lg border border-paper-border/40">
                {filteredDiscoveredModels.length === 0 ? (
                  <p className="p-4 text-sm text-muted-foreground">
                    {t("noDiscoveredModels")}
                  </p>
                ) : (
                  filteredDiscoveredModels.map((item) => {
                    const isChecked =
                      !item.already_added &&
                      selectedDiscoveredIds.has(item.model_id);
                    const specSummary = item.matched_catalog
                      ? formatCardSpecSummary(item.matched_catalog)
                      : "";
                    const showSeparateId =
                      item.display_name.trim().toLowerCase() !==
                      item.model_id.trim().toLowerCase();
                    return (
                      <div
                        key={item.model_id}
                        className="flex items-start justify-between gap-3 px-3 py-2.5"
                      >
                        <div className="flex min-w-0 flex-1 items-start gap-2.5">
                          <Checkbox
                            className="mt-0.5"
                            checked={isChecked}
                            disabled={item.already_added || batchImporting}
                            aria-label={t("selectModelAria", {
                              id: item.model_id,
                            })}
                            onCheckedChange={(checked) =>
                              toggleDiscoveredSelection(
                                item.model_id,
                                checked === true,
                              )
                            }
                          />
                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span
                                className={`truncate text-sm font-medium ${showSeparateId ? "" : "font-mono text-xs"}`}
                              >
                                {item.display_name}
                              </span>
                              {item.already_added ? (
                                <Badge
                                  variant="outline"
                                  className="gap-1 border-moss/35 bg-moss/10 text-[11px]"
                                >
                                  <Check
                                    className="size-3 text-moss"
                                    aria-hidden="true"
                                  />
                                  {t("alreadyAdded")}
                                </Badge>
                              ) : null}
                              {item.matched_catalog ? (
                                <Badge
                                  variant="outline"
                                  className="gap-1 border-primary/30 bg-gold-soft/45 text-[11px] text-foreground"
                                >
                                  <Sparkles
                                    className="size-3 text-primary"
                                    aria-hidden="true"
                                  />
                                  {t("matchedCardBadge")}
                                </Badge>
                              ) : (
                                <Badge
                                  variant="secondary"
                                  className="text-[11px]"
                                >
                                  {t("unmatchedCardBadge")}
                                </Badge>
                              )}
                            </div>
                            {showSeparateId ? (
                              <p className="mt-0.5 break-all font-mono text-xs text-muted-foreground">
                                {item.model_id}
                              </p>
                            ) : null}
                            {item.matched_catalog ? (
                              <p className="mt-0.5 truncate text-xs tabular-nums text-muted-foreground">
                                {item.matched_catalog.provider_name} ·{" "}
                                {item.matched_catalog.name}
                                {specSummary ? ` · ${specSummary}` : ""}
                              </p>
                            ) : null}
                          </div>
                        </div>
                        {!item.already_added ? (
                          <Button
                            type="button"
                            variant="ghost"
                            size="sm"
                            className="h-7 shrink-0 px-2 text-xs"
                            disabled={batchImporting}
                            onClick={() => openModelDialogFromDiscovered(item)}
                          >
                            <Pencil className="size-3.5" aria-hidden="true" />
                            {t("editBeforeAdd")}
                          </Button>
                        ) : null}
                      </div>
                    );
                  })
                )}
              </div>
            </div>
          ) : null}

          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => setDiscoveryDialogOpen(false)}
              disabled={batchImporting}
            >
              {tc("cancel")}
            </Button>
            <Button
              type="button"
              onClick={() => void handleBatchImportDiscovered()}
              disabled={
                batchImporting ||
                discoveryLoading ||
                activeSelectedDiscoveredCount === 0
              }
            >
              {batchImporting ? (
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              ) : (
                <Plus className="size-4" aria-hidden="true" />
              )}
              {t("addSelectedModels", { count: activeSelectedDiscoveredCount })}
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
            resetModelMatchState();
            setMaxOutputTokensError("");
            setTopKError("");
            setReasoningBudgetError("");
            setExtensionsError("");
          }
        }}
      >
        <DialogContent className="sm:max-w-xl">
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
              <div className="flex items-center justify-between gap-2">
                <Label htmlFor="model-id-input">{t("modelId")}</Label>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  className="h-7 gap-1 px-2 text-xs text-muted-foreground hover:text-foreground"
                  disabled={
                    matchingCatalog ||
                    (!modelForm.model_id.trim() && !modelForm.name.trim())
                  }
                  onClick={() => {
                    const query =
                      modelForm.model_id.trim() || modelForm.name.trim();
                    const source = modelForm.model_id.trim()
                      ? "model_id"
                      : "name";
                    lastAutoQueriedRef.current = query;
                    void runCatalogMatch(query, source, true);
                  }}
                >
                  {matchingCatalog ? (
                    <Loader2
                      className="size-3.5 animate-spin"
                      aria-hidden="true"
                    />
                  ) : (
                    <Sparkles className="size-3.5" aria-hidden="true" />
                  )}
                  {matchingCatalog
                    ? t("matchingCatalogCard")
                    : t("matchCatalogCard")}
                </Button>
              </div>
              <Input
                id="model-id-input"
                value={modelForm.model_id}
                onChange={(event) => {
                  const nextValue = event.target.value;
                  setModelIdEdited(nextValue.trim().length > 0);
                  setNoMatchFeedback(false);
                  setModelForm((current) => ({
                    ...current,
                    model_id: nextValue,
                  }));
                }}
                placeholder="gpt-5.6-terra"
              />

              {matchedCard ? (
                <div className="flex flex-wrap items-start justify-between gap-2 rounded-lg border border-primary/25 bg-gold-soft/35 px-3 py-2 text-xs">
                  <div className="min-w-0 flex-1 space-y-0.5">
                    <p className="flex items-center gap-1.5 font-medium text-foreground">
                      <Sparkles
                        className="size-3.5 shrink-0 text-primary"
                        aria-hidden="true"
                      />
                      <span className="truncate">
                        {t("matchedCardBanner", {
                          provider: matchedCard.provider_name,
                          name: matchedCard.name,
                        })}
                      </span>
                    </p>
                    <p className="truncate font-mono text-[11px] tabular-nums text-muted-foreground">
                      {matchedCard.provider_id}/{matchedCard.model_id}
                      {formatCardSpecSummary(matchedCard)
                        ? ` · ${formatCardSpecSummary(matchedCard)}`
                        : ""}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-1">
                    {specsEdited || editingModel ? (
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        className="h-7 px-2 text-xs"
                        onClick={() => handleApplyCatalogCard(matchedCard)}
                      >
                        {t("applyCatalogCard")}
                      </Button>
                    ) : null}
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="h-7 gap-1 px-2 text-xs"
                      onClick={handleUnlinkCatalogCard}
                    >
                      <Unlink className="size-3" aria-hidden="true" />
                      {t("unlinkCatalogCard")}
                    </Button>
                  </div>
                </div>
              ) : editingModel?.catalog_provider_id &&
                editingModel?.catalog_model_id ? (
                <p className="text-xs text-muted-foreground">
                  {t("existingCatalogBinding", {
                    provider: editingModel.catalog_provider_id,
                    model: editingModel.catalog_model_id,
                  })}
                </p>
              ) : null}

              {pendingAutoMatch &&
              (!matchedCard ||
                matchedCard.provider_id !== pendingAutoMatch.provider_id ||
                matchedCard.model_id !== pendingAutoMatch.model_id) ? (
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-paper-border/50 bg-paper-muted/45 px-3 py-2 text-xs">
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-medium text-foreground">
                      {t("suggestedCardDetected", {
                        provider: pendingAutoMatch.provider_name,
                        name: pendingAutoMatch.name,
                      })}
                    </p>
                    {formatCardSpecSummary(pendingAutoMatch) ? (
                      <p className="truncate text-[11px] tabular-nums text-muted-foreground">
                        {formatCardSpecSummary(pendingAutoMatch)}
                      </p>
                    ) : null}
                  </div>
                  <div className="flex shrink-0 items-center gap-1">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      className="h-7 px-2 text-xs"
                      onClick={() => handleApplyCatalogCard(pendingAutoMatch)}
                    >
                      {t("applyCatalogCard")}
                    </Button>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="h-7 px-2 text-xs"
                      onClick={() => {
                        setDismissedMatchKey(
                          `${pendingAutoMatch.provider_id}:${pendingAutoMatch.model_id}`,
                        );
                        setPendingAutoMatch(null);
                      }}
                    >
                      {t("dismissSuggestion")}
                    </Button>
                  </div>
                </div>
              ) : null}

              {!matchedCard && !pendingAutoMatch && matchSuggestions.length > 0 ? (
                <div className="space-y-1.5 rounded-lg border border-paper-border/40 bg-paper-muted/30 p-2.5">
                  <p className="text-[11px] font-medium text-muted-foreground">
                    {t("catalogSuggestionsLabel")}
                  </p>
                  <div className="flex flex-col gap-1">
                    {matchSuggestions.slice(0, 5).map((candidate) => {
                      const summary = formatCardSpecSummary(candidate);
                      return (
                        <button
                          key={`${candidate.provider_id}:${candidate.model_id}`}
                          type="button"
                          onClick={() => handleApplyCatalogCard(candidate)}
                          className="flex w-full items-center justify-between gap-2 rounded-md border border-transparent bg-paper/80 px-2.5 py-1.5 text-left text-xs transition-colors hover:border-paper-border/60 hover:bg-gold-soft/35"
                        >
                          <span className="min-w-0 truncate">
                            <span className="font-medium text-foreground">
                              {candidate.name}
                            </span>{" "}
                            <span className="font-mono text-[11px] text-muted-foreground">
                              {candidate.provider_id}/{candidate.model_id}
                            </span>
                          </span>
                          {summary ? (
                            <span className="shrink-0 text-[11px] tabular-nums text-muted-foreground">
                              {summary}
                            </span>
                          ) : null}
                        </button>
                      );
                    })}
                  </div>
                </div>
              ) : null}

              {noMatchFeedback ? (
                <p className="text-xs text-muted-foreground">
                  {t("noCatalogMatchFound")}
                </p>
              ) : null}
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="model-display-name">
                {t("modelDisplayName")}
              </Label>
              <Input
                id="model-display-name"
                value={modelForm.name}
                onChange={(event) => {
                  const nextValue = event.target.value;
                  setDisplayNameEdited(nextValue.trim().length > 0);
                  setNoMatchFeedback(false);
                  setModelForm((current) => ({
                    ...current,
                    name: nextValue,
                  }));
                }}
                placeholder="GPT-5.6 Terra"
              />
            </div>
            <div className="space-y-1.5">
              <Label>{t("modelType")}</Label>
              <Select
                value={modelForm.preset_type}
                onValueChange={(value) =>
                  updateModelSpecForm((current) => ({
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
                  updateModelSpecForm((current) => ({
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
                    updateModelSpecForm((current) => ({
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
                    updateModelSpecForm((current) => ({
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
                    updateModelSpecForm((current) => ({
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
                    updateModelSpecForm((current) => ({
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
                    updateModelSpecForm((current) => ({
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
                    updateModelSpecForm((current) => ({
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
                    updateModelSpecForm((current) => ({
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
                    updateModelSpecForm((current) => ({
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
                    updateModelSpecForm((current) => ({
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
                  updateModelSpecForm((current) => ({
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
                  updateModelSpecForm((current) => ({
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
                  updateModelSpecForm((current) => ({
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
                  updateModelSpecForm((current) => ({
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
                  updateModelSpecForm((current) => ({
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
