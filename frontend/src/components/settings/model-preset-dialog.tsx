"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { Eye, EyeOff, Loader2 } from "lucide-react";
import {
  DialogDescription,
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  createAdminModelPreset,
  decryptAdminPresetKey,
  updateAdminModelPreset,
  type AdminModelPresetCreate,
  type AdminModelPresetUpdate,
} from "@/hooks/use-admin-model-presets";
import {
  normalizePriceInput,
  parsePriceInput,
} from "@/lib/model-preset-pricing";
import { type ModelPreset } from "@/hooks/use-model-presets";
import { ModelPresetPricingEditor } from "@/components/settings/model-preset-pricing-editor";

const PROVIDERS = [
  { key: "openai", label: "OpenAI" },
  { key: "gemini", label: "Gemini" },
  { key: "claude", label: "Claude" },
  { key: "novelai", label: "NovelAI" },
] as const;

const PRESET_TYPES = [
  { key: "text", labelKey: "typeText" },
  { key: "image_generation", labelKey: "typeImageGeneration" },
] as const;

const PROVIDER_MODELS: Record<string, string[]> = {
  openai: ["gpt-5.3", "gpt-5.2"],
  gemini: [
    "gemini-3.1-pro-preview",
    "gemini-3-pro-preview",
    "gemini-3-flash-preview",
    "gemini-2.5-pro",
    "gemini-2.5-flash",
  ],
  claude: [
    "claude-opus-4-6",
    "claude-sonnet-4-6",
    "claude-opus-4-5",
    "claude-sonnet-4-5-20250929",
  ],
  novelai: ["nai-diffusion-4-5-full", "nai-diffusion-4-5-curated"],
};

const PROVIDER_DEFAULT_URLS: Record<string, string> = {
  openai: "https://api.openai.com/v1",
  gemini: "https://generativelanguage.googleapis.com/v1beta/models",
  claude: "https://api.anthropic.com",
  novelai: "https://image.novelai.net",
};

const CUSTOM_MODEL_VALUE = "__custom__";
type CapabilityKey = "temperature" | "top_p" | "reasoning" | "thinking";

interface ModelPresetDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  preset: ModelPreset | null;
  onSaved: () => void;
}

type ModelPresetDialogError = Readonly<{
  title: string;
  detail: string;
}>;

export function ModelPresetDialog({
  open,
  onOpenChange,
  preset,
  onSaved,
}: ModelPresetDialogProps) {
  const t = useTranslations("admin.modelPresets");
  const tc = useTranslations("common");

  const [name, setName] = useState("");
  const [provider, setProvider] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [modelName, setModelName] = useState("");
  const [maxOutputTokens, setMaxOutputTokens] = useState("65535");
  const [capabilities, setCapabilities] = useState<Record<CapabilityKey, boolean>>({
    temperature: true,
    top_p: false,
    reasoning: false,
    thinking: false,
  });
  const [reasoningOptions, setReasoningOptions] = useState("");
  const [isCustomModel, setIsCustomModel] = useState(false);
  const [presetType, setPresetType] = useState("text");
  const [inputPrice, setInputPrice] = useState("0");
  const [cacheWriteInputPrice, setCacheWriteInputPrice] = useState("0");
  const [cacheReadInputPrice, setCacheReadInputPrice] = useState("0");
  const [outputPrice, setOutputPrice] = useState("0");
  const [showKey, setShowKey] = useState(false);
  const [saving, setSaving] = useState(false);
  const [decrypting, setDecrypting] = useState(false);
  const [error, setError] = useState<ModelPresetDialogError | null>(null);
  const [decrypted, setDecrypted] = useState(false);
  const operationSeqRef = useRef(0);

  useEffect(() => {
    operationSeqRef.current += 1;
    setSaving(false);
    setDecrypting(false);
    if (!open) {
      setError(null);
      return;
    }

    const providerKey = preset?.provider ?? "";
    const currentModel = preset?.model_name ?? "";
    const models = PROVIDER_MODELS[providerKey] ?? [];
    const isCustom =
      !!currentModel && models.length > 0 && !models.includes(currentModel);

    setName(preset?.name ?? "");
    setProvider(providerKey);
    setBaseUrl(preset?.base_url ?? "");
    setApiKey("");
    setModelName(currentModel);
    setMaxOutputTokens(String(preset?.max_output_tokens ?? 65535));
    setCapabilities({
      temperature: preset?.capabilities?.temperature !== false,
      top_p: preset?.capabilities?.top_p === true,
      reasoning: preset?.capabilities?.reasoning === true,
      thinking: preset?.capabilities?.thinking === true,
    });
    setReasoningOptions(
      (preset?.reasoning_efforts ?? preset?.capabilities?.reasoning_efforts ?? []).join(", "),
    );
    setIsCustomModel(isCustom);
    setPresetType(preset?.preset_type ?? "text");
    setInputPrice(normalizePriceInput(preset?.input_price_per_million));
    setCacheWriteInputPrice(
      normalizePriceInput(preset?.cache_write_input_price_per_million),
    );
    setCacheReadInputPrice(
      normalizePriceInput(preset?.cache_read_input_price_per_million),
    );
    setOutputPrice(normalizePriceInput(preset?.output_price_per_million));
    setShowKey(false);
    setError(null);
    setDecrypted(false);
  }, [open, preset]);

  const pricingPreviewPreset = useMemo(
    () => ({
      input_price_per_million: parsePriceInput(inputPrice) ?? 0,
      cache_write_input_price_per_million:
        parsePriceInput(cacheWriteInputPrice) ?? 0,
      cache_read_input_price_per_million:
        parsePriceInput(cacheReadInputPrice) ?? 0,
      output_price_per_million: parsePriceInput(outputPrice) ?? 0,
    }),
    [
      cacheReadInputPrice,
      cacheWriteInputPrice,
      inputPrice,
      outputPrice,
    ],
  );
  const dialogBusy = saving || decrypting;

  function handlePricingChange(
    key: "inputPrice" | "cacheWriteInputPrice" | "cacheReadInputPrice" | "outputPrice",
    value: string,
  ) {
    switch (key) {
      case "inputPrice":
        setInputPrice(value);
        return;
      case "cacheWriteInputPrice":
        setCacheWriteInputPrice(value);
        return;
      case "cacheReadInputPrice":
        setCacheReadInputPrice(value);
        return;
      case "outputPrice":
        setOutputPrice(value);
        return;
    }
  }

  function handleOpenChange(nextOpen: boolean) {
    if (!nextOpen && dialogBusy) return;
    onOpenChange(nextOpen);
  }

  function handleProviderChange(nextProvider: string) {
    setProvider(nextProvider);

    const knownDefaults = new Set(Object.values(PROVIDER_DEFAULT_URLS));
    if (!baseUrl || knownDefaults.has(baseUrl)) {
      setBaseUrl(PROVIDER_DEFAULT_URLS[nextProvider] ?? "");
    }

    const models = PROVIDER_MODELS[nextProvider] ?? [];
    if (models.length > 0) {
      setModelName(models[0]);
      setIsCustomModel(false);
      return;
    }

    setModelName("");
    setIsCustomModel(true);
  }

  function handleModelSelect(value: string) {
    if (value === CUSTOM_MODEL_VALUE) {
      setIsCustomModel(true);
      setModelName("");
      return;
    }

    setIsCustomModel(false);
    setModelName(value);
  }

  async function handleDecrypt() {
    if (!preset) {
      return;
    }

    const operationSeq = operationSeqRef.current + 1;
    operationSeqRef.current = operationSeq;
    setError(null);
    setDecrypting(true);
    try {
      const result = await decryptAdminPresetKey(preset.id);
      if (operationSeqRef.current !== operationSeq) return;

      setApiKey(result.api_key);
      setShowKey(true);
      setDecrypted(true);
    } catch (error) {
      if (operationSeqRef.current !== operationSeq) return;

      const title = t("decryptFailed");
      setError({
        title,
        detail: resolveModelPresetDialogError(error, title),
      });
    } finally {
      if (operationSeqRef.current !== operationSeq) return;

      setDecrypting(false);
    }
  }

  async function handleSave() {
    const nextName = name.trim();
    const nextProvider = provider.trim();
    const nextModelName = modelName.trim();
    const nextApiKey = apiKey.trim();
    const nextInputPrice = parsePriceInput(inputPrice);
    const nextCacheWriteInputPrice = parsePriceInput(cacheWriteInputPrice);
    const nextCacheReadInputPrice = parsePriceInput(cacheReadInputPrice);
    const nextOutputPrice = parsePriceInput(outputPrice);
    const nextCapabilities = {
      ...capabilities,
      reasoning_efforts: capabilities.reasoning
        ? reasoningOptions.split(",").map((option) => option.trim()).filter(Boolean)
        : [],
    };

    if (
      !nextName
      || !nextProvider
      || !nextModelName
      || nextInputPrice === null
      || nextCacheWriteInputPrice === null
      || nextCacheReadInputPrice === null
      || nextOutputPrice === null
    ) {
      const title = t("invalidPrice");
      setError({ title, detail: title });
      return;
    }

    const operationSeq = operationSeqRef.current + 1;
    operationSeqRef.current = operationSeq;
    setError(null);
    setSaving(true);

    try {
      if (preset) {
        const body: AdminModelPresetUpdate = {
          name: nextName,
          provider: nextProvider,
          model_name: nextModelName,
          preset_type: presetType,
          input_price_per_million: nextInputPrice,
          cache_write_input_price_per_million: nextCacheWriteInputPrice,
          cache_read_input_price_per_million: nextCacheReadInputPrice,
          output_price_per_million: nextOutputPrice,
          max_output_tokens: Number(maxOutputTokens),
          capabilities: nextCapabilities,
        };

        if (baseUrl.trim()) {
          body.base_url = baseUrl.trim();
        }
        if (nextApiKey) {
          body.api_key = nextApiKey;
        }

        await updateAdminModelPreset(preset.id, body);
      } else {
        if (!nextApiKey) {
          return;
        }

        const body: AdminModelPresetCreate = {
          name: nextName,
          provider: nextProvider,
          api_key: nextApiKey,
          model_name: nextModelName,
          preset_type: presetType,
          input_price_per_million: nextInputPrice,
          cache_write_input_price_per_million: nextCacheWriteInputPrice,
          cache_read_input_price_per_million: nextCacheReadInputPrice,
          output_price_per_million: nextOutputPrice,
          max_output_tokens: Number(maxOutputTokens),
          capabilities: nextCapabilities,
        };

        if (baseUrl.trim()) {
          body.base_url = baseUrl.trim();
        }

        await createAdminModelPreset(body);
      }

      if (operationSeqRef.current !== operationSeq) return;

      onSaved();
      onOpenChange(false);
    } catch (error) {
      if (operationSeqRef.current !== operationSeq) return;

      const title = preset ? t("updateFailed") : t("createFailed");
      setError({
        title,
        detail: resolveModelPresetDialogError(error, title),
      });
    } finally {
      if (operationSeqRef.current !== operationSeq) return;

      setSaving(false);
    }
  }

  const isEdit = !!preset;
  const canSave = !!(
    name.trim()
    && provider.trim()
    && modelName.trim()
    && parsePriceInput(inputPrice) !== null
    && parsePriceInput(cacheWriteInputPrice) !== null
    && parsePriceInput(cacheReadInputPrice) !== null
    && parsePriceInput(outputPrice) !== null
    && Number.isInteger(Number(maxOutputTokens))
    && Number(maxOutputTokens) > 0
    && (isEdit || apiKey.trim())
  );
  const providerModels = PROVIDER_MODELS[provider] ?? [];
  const defaultUrl = PROVIDER_DEFAULT_URLS[provider] ?? "";
  const apiKeyActionLabel =
    isEdit && !decrypted ? t("decryptKey") : showKey ? t("hideKey") : t("showKey");

  const cancelLabel = tc("cancel");
  const saveLabel = saving ? tc("saving") : tc("save");

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent showCloseButton={!dialogBusy}>
        <DialogHeader>
          <DialogTitle>{isEdit ? t("edit") : t("add")}</DialogTitle>
          <DialogDescription>{t("pricingDescription")}</DialogDescription>
        </DialogHeader>

        <div className="space-y-4">
          <div className="space-y-1">
            <Label className="text-xs">{t("name")}</Label>
            <Input
              value={name}
              onChange={(e) => setName(e.target.value)}
              aria-label={t("name")}
            />
          </div>

          <div className="space-y-1">
            <Label className="text-xs">{t("maxOutputTokens")}</Label>
            <Input
              type="number"
              min={1}
              max={65535}
              value={maxOutputTokens}
              onChange={(event) => setMaxOutputTokens(event.target.value)}
              aria-label={t("maxOutputTokens")}
            />
          </div>

          <fieldset className="space-y-2 rounded-md border border-border/60 p-3">
            <legend className="px-1 text-xs font-medium">{t("capabilities")}</legend>
            <div className="grid gap-2 sm:grid-cols-2">
              {(["temperature", "top_p", "reasoning", "thinking"] as const).map((capability) => {
                const capabilityId = `model-capability-${capability.replace("_", "-")}`;
                return (
                  <div key={capability} className="flex items-center gap-2">
                    <Checkbox
                      id={capabilityId}
                      checked={capabilities[capability]}
                      onCheckedChange={(checked) => setCapabilities((current) => ({ ...current, [capability]: checked === true }))}
                    />
                    <Label htmlFor={capabilityId} className="text-xs font-normal">{t(`capability_${capability}`)}</Label>
                  </div>
                );
              })}
            </div>
            {capabilities.reasoning ? (
              <div className="space-y-1">
                <Label htmlFor="model-reasoning-options" className="text-xs">{t("reasoningOptions")}</Label>
                <Input
                  id="model-reasoning-options"
                  value={reasoningOptions}
                  onChange={(event) => setReasoningOptions(event.target.value)}
                  placeholder={t("reasoningOptionsPlaceholder")}
                />
              </div>
            ) : null}
          </fieldset>

          <div className="space-y-1">
            <Label className="text-xs">{t("provider")}</Label>
            <Select value={provider} onValueChange={handleProviderChange}>
              <SelectTrigger aria-label={t("provider")}>
                <SelectValue placeholder={tc("select")} />
              </SelectTrigger>
              <SelectContent>
                {PROVIDERS.map((providerOption) => (
                  <SelectItem key={providerOption.key} value={providerOption.key}>
                    {providerOption.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-1">
            <Label className="text-xs">{t("baseUrl")}</Label>
            <Input
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder={defaultUrl || "https://..."}
              aria-label={t("baseUrl")}
            />
          </div>

          <div className="space-y-1">
            <Label className="text-xs">{t("apiKey")}</Label>
            <div className="flex gap-2">
              <Input
                type={showKey ? "text" : "password"}
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder={isEdit && !decrypted ? (preset?.key_hint ?? "") : "sk-..."}
                className="flex-1"
                aria-label={t("apiKey")}
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                disabled={dialogBusy}
                aria-busy={decrypting}
                onClick={
                  isEdit && !decrypted
                    ? handleDecrypt
                    : () => setShowKey((prev) => !prev)
                }
                title={apiKeyActionLabel}
                aria-label={apiKeyActionLabel}
              >
                {showKey ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
              </Button>
            </div>
          </div>

          <div className="space-y-2">
            <Label className="text-xs">{t("modelName")}</Label>
            {providerModels.length > 0 && (
              <Select
                value={isCustomModel ? CUSTOM_MODEL_VALUE : modelName}
                onValueChange={handleModelSelect}
              >
                <SelectTrigger aria-label={t("modelName")}>
                  <SelectValue placeholder={tc("select")} />
                </SelectTrigger>
                <SelectContent>
                  {providerModels.map((model) => (
                    <SelectItem key={model} value={model}>
                      {model}
                    </SelectItem>
                  ))}
                  <SelectItem value={CUSTOM_MODEL_VALUE}>{t("customModel")}</SelectItem>
                </SelectContent>
              </Select>
            )}
            {(isCustomModel || providerModels.length === 0) && (
              <Input
                value={modelName}
                onChange={(e) => setModelName(e.target.value)}
                placeholder={t("customModelPlaceholder")}
                aria-label={t("modelName")}
              />
            )}
          </div>

          <div className="space-y-1">
            <Label className="text-xs">{t("type")}</Label>
            <Select value={presetType} onValueChange={setPresetType}>
              <SelectTrigger aria-label={t("type")}>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {PRESET_TYPES.map((presetTypeOption) => (
                  <SelectItem key={presetTypeOption.key} value={presetTypeOption.key}>
                    {t(presetTypeOption.labelKey)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <ModelPresetPricingEditor
            values={{
              inputPrice,
              cacheWriteInputPrice,
              cacheReadInputPrice,
              outputPrice,
            }}
            onChange={handlePricingChange}
            previewPreset={pricingPreviewPreset}
          />

          {error ? (
            <ModelPresetDialogInlineAlert title={error.title} detail={error.detail} />
          ) : null}
        </div>

        <DialogFooter>
          <Button
            type="button"
            variant="outline"
            onClick={() => handleOpenChange(false)}
            disabled={dialogBusy}
            aria-label={cancelLabel}
            title={cancelLabel}
          >
            {cancelLabel}
          </Button>
          <Button
            type="button"
            onClick={handleSave}
            disabled={dialogBusy || !canSave}
            aria-busy={saving ? "true" : undefined}
            aria-live={saving ? "polite" : undefined}
            aria-atomic={saving ? "true" : undefined}
            aria-label={saveLabel}
            title={saveLabel}
            className="gap-1.5"
          >
            {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
            {saveLabel}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function ModelPresetDialogInlineAlert({
  title,
  detail,
}: {
  title: string;
  detail: string;
}) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
    >
      <p id={titleId} className="sr-only">{title}</p>
      <p id={detailId}>{detail}</p>
    </div>
  );
}

function resolveModelPresetDialogError(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}
