"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import {
  CheckCircle2,
  CircleAlert,
  Loader2,
  RotateCcw,
  Settings2,
} from "lucide-react";
import { useTranslations } from "next-intl";

import {
  ModelSelector,
  type ModelOption,
} from "@/components/assistant-ui/model-selector";
import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button";
import {
  ModelPicker,
  type PickableModel,
} from "@/components/elements/model-picker";
import { MOTION_DURATION, MOTION_EASE } from "@/components/motion";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Separator } from "@/components/ui/separator";
import { Slider } from "@/components/ui/slider";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import {
  isModelPresetAssignable,
  type NormalizedModelPreset,
} from "@/hooks/use-model-presets";
import { useConversationGenerationConfigAutosave } from "@/hooks/use-conversation-generation-config-autosave";
import { PROVIDERS, type GenerationConfig } from "@/hooks/use-providers";
import {
  defaultGenerationConfig,
  normalizeGenerationConfigForPreset,
} from "@/lib/generation-config";
import { formatPricePerMillion } from "@/lib/model-preset-pricing";
import { useChatStore, type Conversation } from "@/stores/chat-store";

const AUTO_EFFORT = "__auto__";
const INPUT_DEBOUNCE_MS = 300;

type SaveTiming = "draft" | "immediate" | "debounced";

function formatTokenCount(value: number | null | undefined): string {
  if (!value || value <= 0) return "-";
  if (value >= 1_000_000) return `${Number((value / 1_000_000).toFixed(1))}M`;
  return `${Number((value / 1_000).toFixed(1))}K`;
}

function providerLabel(provider: string): string {
  return PROVIDERS.find((item) => item.key === provider)?.label ?? provider;
}

function usePanelMotion() {
  const reduceMotion = Boolean(useReducedMotion());
  return {
    initial: reduceMotion ? false : { opacity: 0, y: 4, scale: 0.985 },
    animate: { opacity: 1, y: 0, scale: 1 },
    transition: reduceMotion
      ? { duration: 0 }
      : { duration: MOTION_DURATION.normal, ease: MOTION_EASE.out },
  } as const;
}

function SaveStatus({
  status,
  error,
  onRetry,
}: {
  status: "idle" | "saving" | "saved" | "error";
  error: string | null;
  onRetry: () => void;
}) {
  const t = useTranslations("chat");
  const reduceMotion = Boolean(useReducedMotion());
  if (status === "idle") return null;

  const content = status === "saving"
    ? { icon: <Loader2 className="size-3 animate-spin" />, text: t("modelSettingsSaving") }
    : status === "saved"
      ? { icon: <CheckCircle2 className="size-3" />, text: t("modelSettingsSaved") }
      : { icon: <CircleAlert className="size-3" />, text: error ?? t("modelApplyFailed") };

  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.div
        key={`${status}:${content.text}`}
        role={status === "error" ? "alert" : "status"}
        initial={reduceMotion ? false : { opacity: 0, y: 2 }}
        animate={{ opacity: 1, y: 0 }}
        exit={reduceMotion ? undefined : { opacity: 0, y: -2 }}
        transition={{ duration: reduceMotion ? 0 : MOTION_DURATION.fast }}
        className={status === "error"
          ? "flex min-w-0 items-center gap-1.5 text-[11px] text-destructive"
          : "flex items-center gap-1.5 text-[11px] text-muted-foreground"}
      >
        {content.icon}
        <span className="min-w-0 truncate">{content.text}</span>
        {status === "error" ? (
          <Button
            type="button"
            variant="ghost"
            size="icon-xs"
            onClick={onRetry}
            aria-label={t("modelSettingsRetry")}
            title={t("modelSettingsRetry")}
            className="ml-auto text-destructive hover:text-destructive"
          >
            <RotateCcw />
          </Button>
        ) : null}
      </motion.div>
    </AnimatePresence>
  );
}

function NullableSliderField({
  id,
  label,
  value,
  min,
  max,
  step,
  onChange,
}: {
  id: string;
  label: string;
  value: number | null;
  min: number;
  max: number;
  step: number;
  onChange: (value: number | null, timing: SaveTiming) => void;
}) {
  const t = useTranslations("chat");
  const [inputValue, setInputValue] = useState(value === null ? "" : String(value));
  const numericSteps = Math.round((max - min) / step);
  const sliderValue = value === null
    ? 0
    : 1 + Math.round((value - min) / step);

  const fromSlider = (index: number) => index === 0
    ? null
    : Number((min + (index - 1) * step).toFixed(4));

  return (
    <div className="space-y-2.5">
      <div className="flex items-center justify-between gap-3">
        <Label htmlFor={id} className="text-xs font-medium">{label}</Label>
        <Input
          id={id}
          type="number"
          inputMode="decimal"
          min={min}
          max={max}
          step={step}
          value={inputValue}
          placeholder={t("modelAuto")}
          className="h-7 w-20 rounded-md px-2 text-right text-xs tabular-nums"
          onChange={(event) => {
            const raw = event.target.value;
            setInputValue(raw);
            if (raw === "") {
              onChange(null, "debounced");
              return;
            }
            const next = Number(raw);
            if (Number.isFinite(next) && next >= min && next <= max) {
              onChange(next, "debounced");
            }
          }}
          onBlur={() => setInputValue(value === null ? "" : String(value))}
        />
      </div>
      <Slider
        aria-label={label}
        min={0}
        max={numericSteps + 1}
        step={1}
        value={[sliderValue]}
        onValueChange={([index]) => {
          const next = fromSlider(index);
          setInputValue(next === null ? "" : String(next));
          onChange(next, "draft");
        }}
        onValueCommit={([index]) => {
          const next = fromSlider(index);
          setInputValue(next === null ? "" : String(next));
          onChange(next, "immediate");
        }}
      />
      <div className="flex justify-between text-[10px] text-muted-foreground">
        <span>{t("modelAuto")}</span>
        <span>{min}</span>
        <span>{max}</span>
      </div>
    </div>
  );
}

function MaxTokensField({
  value,
  limit,
  onChange,
}: {
  value: number;
  limit: number;
  onChange: (value: number, timing: SaveTiming) => void;
}) {
  const t = useTranslations("chat");
  const [inputValue, setInputValue] = useState(String(value));

  return (
    <div className="flex items-center justify-between gap-3">
      <div className="min-w-0">
        <Label htmlFor="conversation-max-tokens" className="text-xs font-medium">
          {t("maxTokens")}
        </Label>
        <p className="mt-0.5 text-[10px] text-muted-foreground">
          {t("modelMaxTokensRange", { max: limit })}
        </p>
      </div>
      <Input
        id="conversation-max-tokens"
        type="number"
        inputMode="numeric"
        min={1}
        max={limit}
        step={1}
        value={inputValue}
        className="h-8 w-24 rounded-md px-2 text-right text-xs tabular-nums"
        onChange={(event) => {
          const raw = event.target.value;
          setInputValue(raw);
          const next = Number(raw);
          if (Number.isInteger(next) && next >= 1 && next <= limit) {
            onChange(next, "debounced");
          }
        }}
        onBlur={() => setInputValue(String(value))}
      />
    </div>
  );
}

function GenerationSettingsPopover({
  conversation,
  preset,
  config,
  onConfigChange,
  saveStatus,
  saveError,
  onRetry,
}: {
  conversation: Conversation | null | undefined;
  preset: NormalizedModelPreset | undefined;
  config: GenerationConfig;
  onConfigChange: (config: GenerationConfig, timing: SaveTiming) => void;
  saveStatus: "idle" | "saving" | "saved" | "error";
  saveError: string | null;
  onRetry: () => void;
}) {
  const t = useTranslations("chat");
  const [open, setOpen] = useState(false);
  const panelMotion = usePanelMotion();
  const unavailable = !preset
    || Boolean(conversation?.model_configuration_invalidated_at)
    || conversation?.model_available === false;
  const outputLimit = Math.min(preset?.max_output_tokens ?? 65_535, 65_535);
  const reasoningEfforts = preset?.capabilities?.reasoning
    ? [
        { id: AUTO_EFFORT, name: t("modelAuto") },
        ...(preset.reasoning_efforts ?? preset.capabilities.reasoning_efforts ?? []).map((effort) => ({
          id: effort,
          name: effort,
        })),
      ]
    : undefined;

  const patch = (values: Partial<GenerationConfig>, timing: SaveTiming) => {
    onConfigChange({ ...config, ...values }, timing);
  };

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <TooltipIconButton
          type="button"
          variant="ghost"
          size="icon"
          className="size-9 rounded-full text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground"
          tooltip={t("configureModel")}
          side="bottom"
          aria-label={t("configureModel")}
          disabled={!conversation}
        >
          <Settings2 className="size-4" />
        </TooltipIconButton>
      </PopoverTrigger>
      <PopoverContent
        side="top"
        align="start"
        sideOffset={10}
        collisionPadding={8}
        className="w-[min(25rem,calc(100vw-1rem))] overflow-hidden rounded-lg p-0 shadow-xl data-[state=open]:animate-none data-[state=closed]:animate-none"
      >
        <motion.div {...panelMotion} className="max-h-[min(34rem,calc(100vh-5rem))] overflow-y-auto">
          <div className="flex min-h-11 items-center justify-between gap-3 border-b px-3.5 py-2.5">
            <div className="min-w-0">
              <h3 className="truncate text-sm font-semibold">{t("configureModel")}</h3>
              {preset ? (
                <p className="truncate text-[10px] text-muted-foreground">{preset.name}</p>
              ) : null}
            </div>
            <SaveStatus status={saveStatus} error={saveError} onRetry={onRetry} />
          </div>

          {unavailable ? (
            <p role="alert" className="px-3.5 py-4 text-xs text-destructive">
              {t("modelUnavailable")}
            </p>
          ) : preset ? (
            <div key={preset.id} className="space-y-5 px-3.5 py-4">
              <MaxTokensField
                value={config.max_tokens}
                limit={outputLimit}
                onChange={(value, timing) => patch({ max_tokens: value }, timing)}
              />

              {preset.capabilities?.temperature ? (
                <NullableSliderField
                  id="conversation-temperature"
                  label={t("temperature")}
                  value={config.temperature}
                  min={0}
                  max={2}
                  step={0.1}
                  onChange={(value, timing) => patch({ temperature: value }, timing)}
                />
              ) : null}

              {preset.capabilities?.top_p ? (
                <NullableSliderField
                  id="conversation-top-p"
                  label={t("topP")}
                  value={config.top_p}
                  min={0}
                  max={1}
                  step={0.05}
                  onChange={(value, timing) => patch({ top_p: value }, timing)}
                />
              ) : null}

              {reasoningEfforts ? (
                <ModelSelector.Effort
                  label={t("reasoningEffort")}
                  efforts={reasoningEfforts}
                  value={config.reasoning_effort ?? AUTO_EFFORT}
                  onValueChange={(effort) => patch({
                    reasoning_effort: effort === AUTO_EFFORT ? null : effort,
                  }, "immediate")}
                  className="border-t-0 px-0 py-0"
                />
              ) : null}

              {preset.capabilities?.thinking ? (
                <div className="space-y-2">
                  <Label className="text-xs font-medium">{t("thinkingMode")}</Label>
                  <ToggleGroup
                    type="single"
                    variant="outline"
                    value={config.thinking_mode}
                    onValueChange={(value) => {
                      if (value) patch({ thinking_mode: value as GenerationConfig["thinking_mode"] }, "immediate");
                    }}
                    className="grid w-full grid-cols-3"
                    aria-label={t("thinkingMode")}
                  >
                    <ToggleGroupItem value="auto" className="w-full text-xs">{t("modelAuto")}</ToggleGroupItem>
                    <ToggleGroupItem value="enabled" className="w-full text-xs">{t("thinkingEnabled")}</ToggleGroupItem>
                    <ToggleGroupItem value="disabled" className="w-full text-xs">{t("thinkingDisabled")}</ToggleGroupItem>
                  </ToggleGroup>
                </div>
              ) : null}
            </div>
          ) : (
            <p className="px-3.5 py-4 text-xs text-muted-foreground">
              {t("modelSettingsEmpty")}
            </p>
          )}
        </motion.div>
      </PopoverContent>
    </Popover>
  );
}

function createModelOptions(
  presets: readonly NormalizedModelPreset[],
): ModelOption[] {
  return presets.map((preset) => ({
    id: preset.id,
    name: preset.name,
    description: preset.model_name,
    disabled: !isModelPresetAssignable(preset),
    keywords: [preset.model_name, preset.provider, providerLabel(preset.provider)],
  }));
}

function createPickableModels(
  presets: readonly NormalizedModelPreset[],
  capabilities: {
    context: string;
    output: string;
    input: string;
    outputPrice: string;
    temperature: string;
    topP: string;
    reasoning: string;
    thinking: string;
  },
  switching: boolean,
): PickableModel[] {
  return presets.map((preset) => ({
    id: preset.id,
    name: preset.name,
    model: preset.model_name,
    family: providerLabel(preset.provider),
    context: `${formatTokenCount(preset.context_window)} ${capabilities.context}`,
    output: `${formatTokenCount(preset.max_output_tokens)} ${capabilities.output}`,
    price: `${capabilities.input} $${formatPricePerMillion(preset.input_price_per_million)} / ${capabilities.outputPrice} $${formatPricePerMillion(preset.output_price_per_million)}`,
    capabilities: [
      preset.capabilities?.temperature ? capabilities.temperature : null,
      preset.capabilities?.top_p ? capabilities.topP : null,
      preset.capabilities?.reasoning ? capabilities.reasoning : null,
      preset.capabilities?.thinking ? capabilities.thinking : null,
    ].filter((value): value is string => value !== null),
    disabled: switching || !isModelPresetAssignable(preset),
  }));
}

function DetailedModelSelector({
  conversation,
  presets,
  loading,
  catalogError,
  onModelChanged,
}: {
  conversation: Conversation | null | undefined;
  presets: readonly NormalizedModelPreset[];
  loading: boolean;
  catalogError: string;
  onModelChanged: (preset: NormalizedModelPreset) => void;
}) {
  const t = useTranslations("chat");
  const updateConversation = useChatStore((state) => state.updateConversation);
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [switchingId, setSwitchingId] = useState<string | null>(null);
  const [selectionError, setSelectionError] = useState<string | null>(null);
  const autoSelectionAttemptRef = useRef<string | null>(null);
  const panelMotion = usePanelMotion();
  const modelOptions = useMemo(() => createModelOptions(presets), [presets]);
  const pickableModels = useMemo(() => createPickableModels(presets, {
    context: t("contextWindowShort"),
    output: t("modelOutputShort"),
    input: t("modelInputPriceShort"),
    outputPrice: t("modelOutputPriceShort"),
    temperature: t("temperature"),
    topP: t("topP"),
    reasoning: t("reasoningEffort"),
    thinking: t("thinkingMode"),
  }, switchingId !== null), [presets, switchingId, t]);
  const filteredModels = useMemo(() => {
    const normalizedQuery = query.trim().toLocaleLowerCase();
    if (!normalizedQuery) return pickableModels;
    return pickableModels.filter((model) =>
      [model.name, model.model, model.family]
        .some((value) => value.toLocaleLowerCase().includes(normalizedQuery)),
    );
  }, [pickableModels, query]);

  const selectModel = useCallback(async (preset: NormalizedModelPreset) => {
    if (!conversation || preset.id === conversation.model_preset_id) {
      setOpen(false);
      return;
    }
    setSwitchingId(preset.id);
    setSelectionError(null);
    try {
      await updateConversation(conversation.id, {
        model_preset_id: preset.id,
        generation_config: defaultGenerationConfig(preset),
      });
      onModelChanged(preset);
      setOpen(false);
    } catch (error) {
      setSelectionError(error instanceof Error ? error.message : t("modelApplyFailed"));
    } finally {
      setSwitchingId(null);
    }
  }, [conversation, onModelChanged, t, updateConversation]);

  useEffect(() => {
    if (!conversation || conversation.model_preset_id || loading || catalogError) return;
    const firstPreset = presets.find(isModelPresetAssignable);
    if (!firstPreset) return;
    const key = `${conversation.id}:${firstPreset.id}`;
    if (autoSelectionAttemptRef.current === key) return;
    autoSelectionAttemptRef.current = key;
    void selectModel(firstPreset);
  }, [catalogError, conversation, loading, presets, selectModel]);

  useEffect(() => {
    if (!open) setQuery("");
  }, [open]);

  return (
    <ModelSelector.Root
      models={modelOptions}
      value={conversation?.model_preset_id ?? undefined}
      open={open}
      onOpenChange={setOpen}
    >
      <ModelSelector.Trigger
        variant="ghost"
        size="sm"
        aria-label={t("selectModel")}
        disabled={!conversation}
        className="max-w-40 shrink-0 rounded-full px-2 text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground sm:max-w-56"
      >
        {switchingId ? <Loader2 className="size-3.5 animate-spin" /> : null}
        <ModelSelector.Value placeholder={conversation?.preset_name ?? t("modelNotConfigured")} />
      </ModelSelector.Trigger>
      <ModelSelector.Content
        searchable={false}
        commandLabel={t("modelSearchPlaceholder")}
        side="top"
        align="start"
        sideOffset={10}
        collisionPadding={8}
        className="w-[min(25rem,calc(100vw-1rem))] rounded-lg shadow-xl data-[state=open]:animate-none data-[state=closed]:animate-none"
      >
        <motion.div {...panelMotion}>
          <ModelSelector.Search
            value={query}
            onValueChange={setQuery}
            placeholder={t("modelSearchPlaceholder")}
            aria-label={t("modelSearchPlaceholder")}
          />
          <ModelSelector.List className="max-h-[min(23rem,calc(100vh-10rem))]">
            {loading ? (
              <p role="status" className="px-3 py-4 text-xs text-muted-foreground">{t("modelCatalogLoading")}</p>
            ) : catalogError ? (
              <p role="alert" className="px-3 py-4 text-xs text-destructive">{catalogError}</p>
            ) : filteredModels.length === 0 ? (
              <p className="px-3 py-5 text-center text-xs text-muted-foreground">
                {presets.length === 0 ? t("modelCatalogEmpty") : t("modelSearchEmpty")}
              </p>
            ) : (
              <ModelPicker
                models={filteredModels}
                selectedId={conversation?.model_preset_id ?? undefined}
                role="group"
                aria-label={t("selectModel")}
                onSelect={(id) => {
                  const preset = presets.find((item) => item.id === id);
                  if (preset) void selectModel(preset);
                }}
              />
            )}
            {selectionError ? (
              <p role="alert" className="border-t px-3 py-2 text-xs text-destructive">{selectionError}</p>
            ) : null}
          </ModelSelector.List>
        </motion.div>
      </ModelSelector.Content>
    </ModelSelector.Root>
  );
}

export function ConversationModelControls({
  conversation,
  presets,
  loading,
  error,
}: {
  conversation: Conversation | null | undefined;
  presets: readonly NormalizedModelPreset[];
  loading: boolean;
  error: string;
}) {
  const updateConversation = useChatStore((state) => state.updateConversation);
  const selectedPreset = presets.find((item) => item.id === conversation?.model_preset_id);
  const [config, setConfig] = useState<GenerationConfig>(() => {
    const initial = conversation?.generation_config ?? defaultGenerationConfig(selectedPreset);
    return selectedPreset ? normalizeGenerationConfigForPreset(initial, selectedPreset) : initial;
  });
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const autosave = useConversationGenerationConfigAutosave({
    conversationId: conversation?.id,
    preset: selectedPreset,
    updateConversation,
  });

  useEffect(() => () => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
  }, []);

  const updateConfig = useCallback((next: GenerationConfig, timing: SaveTiming) => {
    const normalized = selectedPreset
      ? normalizeGenerationConfigForPreset(next, selectedPreset)
      : next;
    setConfig(normalized);
    if (debounceRef.current) clearTimeout(debounceRef.current);
    if (timing === "immediate") {
      autosave.save(normalized);
    } else if (timing === "debounced") {
      debounceRef.current = setTimeout(() => autosave.save(normalized), INPUT_DEBOUNCE_MS);
    }
  }, [autosave, selectedPreset]);

  const handleModelChanged = useCallback((preset: NormalizedModelPreset) => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    setConfig(defaultGenerationConfig(preset));
  }, []);

  return (
    <div className="flex min-w-0 items-center">
      <DetailedModelSelector
        conversation={conversation}
        presets={presets}
        loading={loading}
        catalogError={error}
        onModelChanged={handleModelChanged}
      />
      <Separator orientation="vertical" className="mx-1 h-4" />
      <GenerationSettingsPopover
        conversation={conversation}
        preset={selectedPreset}
        config={config}
        onConfigChange={updateConfig}
        saveStatus={autosave.status}
        saveError={autosave.error}
        onRetry={autosave.retry}
      />
    </div>
  );
}
