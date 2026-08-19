"use client";

import { useEffect, useState } from "react";
import { BrainIcon, Check, Cpu, Loader2, Sparkles } from "lucide-react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";

import { Thread } from "@/components/assistant-ui/thread";
import { ModelPicker } from "@/components/assistant-ui/model-picker";
import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button";
import { Button } from "@/components/ui/button";
import { BlackBoxAssistantRuntimeProvider } from "@/lib/assistant-ui/runtime";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useModelPresets } from "@/hooks/use-model-presets";
import type { GenerationConfig } from "@/hooks/use-providers";
import {
  defaultGenerationConfig,
  normalizeGenerationConfigForPreset,
} from "@/lib/generation-config";
import { useChatStore, type Conversation } from "@/stores/chat-store";

function Welcome({ name }: { name?: string }) {
  const t = useTranslations("chat");
  return (
    <div className="mx-auto flex w-full max-w-md flex-col items-center px-6 py-12 text-center sm:py-16">
      <div className="mb-5 grid size-14 place-items-center rounded-full bg-primary/10 text-primary shadow-sm">
        <Sparkles aria-hidden="true" className="size-6" />
      </div>
      <h2 className="max-w-full text-balance text-lg font-semibold tracking-tight sm:text-xl">
        {name ? t("welcomeTitle", { name }) : t("welcomeTitleGeneric")}
      </h2>
      <p className="mt-2 text-pretty text-sm leading-6 text-muted-foreground">
        {t("welcomeDescription")}
      </p>
    </div>
  );
}

function MemoryComposerButton({ onOpen }: { onOpen: () => void }) {
  const t = useTranslations("memory");
  return (
    <TooltipIconButton
      type="button"
      variant="ghost"
      size="icon"
      onClick={onOpen}
      className="size-9 rounded-full text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground"
      tooltip={t("manageMemory")}
      side="bottom"
      aria-label={t("manageMemory")}
    >
      <BrainIcon className="size-4" />
    </TooltipIconButton>
  );
}

function ModelComposerButton({ conversation }: { conversation: Conversation | null | undefined }) {
  const t = useTranslations("chat");
  const { presets } = useModelPresets();
  const updateConversation = useChatStore((state) => state.updateConversation);
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [presetId, setPresetId] = useState(conversation?.model_preset_id ?? "");
  const [config, setConfig] = useState<GenerationConfig>(conversation?.generation_config ?? defaultGenerationConfig());

  useEffect(() => {
    if (!open) return;
    const nextPresetId = conversation?.model_preset_id ?? "";
    const nextPreset = presets.find((item) => item.id === nextPresetId);
    const nextConfig = conversation?.generation_config ?? defaultGenerationConfig(nextPreset);
    setPresetId(nextPresetId);
    setConfig(nextPreset ? normalizeGenerationConfigForPreset(nextConfig, nextPreset) : nextConfig);
  }, [conversation, open, presets]);

  const preset = presets.find((item) => item.id === presetId);
  const unsupported = !preset || conversation?.model_configuration_invalidated_at || conversation?.model_available === false;
  const label = preset?.name ?? t("modelNotConfigured");

  async function apply() {
    if (!conversation || !preset) return;
    setSaving(true);
    try {
      await updateConversation(conversation.id, {
        model_preset_id: presetId,
        generation_config: normalizeGenerationConfigForPreset(config, preset),
      });
      setOpen(false);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : t("modelApplyFailed"));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <TooltipIconButton
          type="button"
          variant="ghost"
          size="icon"
          className="h-9 max-w-40 rounded-full px-2 text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground"
          tooltip={t("configureModel")}
          side="bottom"
          aria-label={t("configureModel")}
        >
          <Cpu className="size-4 shrink-0" />
          <span className="truncate text-xs">{label}</span>
        </TooltipIconButton>
      </DialogTrigger>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>{t("configureModel")}</DialogTitle>
        </DialogHeader>
        {unsupported ? <p className="text-sm text-destructive">{t("modelUnavailable")}</p> : null}
        <div className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="conversation-model">{t("conversationModel")}</Label>
            <ModelPicker
              models={presets.map((item) => ({
                id: item.id,
                name: item.name,
                family: item.provider,
                context: `${Math.round((item.max_output_tokens ?? 65_535) / 1000)}K out`,
                price: `$${item.output_price_per_million.toFixed(2)} / 1M`,
                capabilities: [
                  item.model_name,
                  ...(item.capabilities?.reasoning ? [t("reasoningCapability")] : []),
                  ...(item.capabilities?.thinking ? [t("thinkingCapability")] : []),
                  ...(item.capabilities?.top_p ? ["top_p"] : []),
                ],
                disabled: item.is_enabled === false || item.is_valid === false || item.catalog_available === false,
              }))}
              selectedId={presetId}
              onSelect={(value) => {
                setPresetId(value);
                setConfig(defaultGenerationConfig(presets.find((item) => item.id === value)));
              }}
              aria-label={t("selectModel")}
            />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5"><Label htmlFor="conversation-temperature">{t("temperature")}</Label><Input id="conversation-temperature" type="number" min={0} max={2} step={0.1} disabled={preset?.capabilities?.temperature !== true} value={config.temperature ?? ""} placeholder={preset?.capabilities?.temperature === true ? t("modelAuto") : t("modelUnsupported")} onChange={(event) => setConfig({ ...config, temperature: event.target.value === "" ? null : Number(event.target.value) })} /></div>
            <div className="space-y-1.5"><Label htmlFor="conversation-top-p">{t("topP")}</Label><Input id="conversation-top-p" type="number" min={0} max={1} step={0.05} disabled={preset?.capabilities?.top_p !== true} value={config.top_p ?? ""} placeholder={t("modelUnsupported")} onChange={(event) => setConfig({ ...config, top_p: event.target.value === "" ? null : Number(event.target.value) })} /></div>
            <div className="space-y-1.5"><Label htmlFor="conversation-max-tokens">{t("maxTokens")}</Label><Input id="conversation-max-tokens" type="number" min={1} max={Math.min(preset?.max_output_tokens ?? 65_535, 65_535)} value={config.max_tokens} onChange={(event) => setConfig({ ...config, max_tokens: Number(event.target.value) })} /></div>
            <div className="space-y-1.5">
              <Label htmlFor="conversation-reasoning">{t("reasoningEffort")}</Label>
              <Select
                value={preset?.capabilities?.reasoning ? config.reasoning_effort ?? "__auto__" : "__unsupported__"}
                disabled={preset?.capabilities?.reasoning !== true}
                onValueChange={(value) => setConfig({ ...config, reasoning_effort: value === "__auto__" ? null : value })}
              >
                <SelectTrigger id="conversation-reasoning"><SelectValue placeholder={t("modelUnsupported")} /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="__unsupported__" disabled>{t("modelUnsupported")}</SelectItem>
                  <SelectItem value="__auto__">{t("modelAuto")}</SelectItem>
                  {(preset?.reasoning_efforts ?? preset?.capabilities?.reasoning_efforts ?? []).map((option) => <SelectItem key={option} value={option}>{option}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="conversation-thinking">{t("thinkingMode")}</Label>
              <Select
                value={preset?.capabilities?.thinking ? config.thinking_mode : "__unsupported__"}
                disabled={preset?.capabilities?.thinking !== true}
                onValueChange={(value) => setConfig({ ...config, thinking_mode: value as GenerationConfig["thinking_mode"] })}
              >
                <SelectTrigger id="conversation-thinking"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="__unsupported__" disabled>{t("modelUnsupported")}</SelectItem>
                  <SelectItem value="auto">{t("modelAuto")}</SelectItem>
                  <SelectItem value="enabled">{t("thinkingEnabled")}</SelectItem>
                  <SelectItem value="disabled">{t("thinkingDisabled")}</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
          <Button type="button" className="w-full" disabled={!preset || saving} onClick={() => void apply()}>{saving ? <Loader2 className="size-4 animate-spin" /> : <Check className="size-4" />}{t("applyModelSettings")}</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

export function AssistantChatSurface({
  conversationId,
  conversation,
  assistantName,
  memoryEnabled,
  onMemoryOpen,
}: {
  conversationId: string;
  conversation?: Conversation | null;
  assistantName?: string;
  memoryEnabled: boolean;
  onMemoryOpen: () => void;
}) {
  const t = useTranslations("chat");
  const composerBlockedReason = !conversation?.model_preset_id
    ? t("modelNotConfiguredSendBlocked")
    : conversation.model_configuration_invalidated_at || conversation.model_available === false
      ? t("modelInvalidatedSendBlocked")
      : undefined;
  return (
    <BlackBoxAssistantRuntimeProvider conversationId={conversationId}>
      <section className="relative min-h-0 flex-1 overflow-hidden bg-[color:var(--chat-canvas-surface)]">
        <Thread
          components={{
            Welcome: () => <Welcome name={assistantName} />,
            composerBlockedReason,
            ComposerTools: () => (
              <>
                <ModelComposerButton conversation={conversation} />
                {memoryEnabled ? <MemoryComposerButton onOpen={onMemoryOpen} /> : null}
              </>
            ),
          }}
        />
      </section>
    </BlackBoxAssistantRuntimeProvider>
  );
}
