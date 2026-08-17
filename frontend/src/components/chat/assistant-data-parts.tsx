"use client";

import {
  type DataMessagePartComponent,
  useAssistantDataUI,
  useAui,
} from "@assistant-ui/react";
import {
  AlertTriangle,
  CheckCircle2,
  Coins,
  Database,
  FileSearch,
  Loader2,
  Sparkles,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";

import { ImageGenPlaceholder } from "@/components/chat/image-gen-placeholder";
import {
  PromptInspector,
  type PromptInspectData,
} from "@/components/chat/prompt-inspector";
import { TableFillPreview } from "@/components/memory/table-fill-preview";
import { Button } from "@/components/ui/button";
import { getMediaUrl } from "@/hooks/use-media";
import { useTableFill, type FillInstruction } from "@/hooks/use-table-fill";
import { useChatStore } from "@/stores/chat-store";
import { cn } from "@/lib/utils";

type UnknownRecord = Readonly<Record<string, unknown>>;

function asRecord(value: unknown): UnknownRecord {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? value as UnknownRecord
    : {};
}

function textValue(value: unknown): string | undefined {
  return typeof value === "string" && value.trim() ? value : undefined;
}

function numberValue(value: unknown): number | undefined {
  return typeof value === "number" && Number.isFinite(value) ? value : undefined;
}

function isPromptInspectData(value: unknown): value is PromptInspectData {
  const data = asRecord(value);
  return (
    typeof data.model_info === "object"
    && Array.isArray(data.sections)
    && Array.isArray(data.messages)
    && typeof data.total_token_estimate === "number"
  );
}

function isFillInstruction(value: unknown): value is FillInstruction {
  const instruction = asRecord(value);
  return (
    ["insert", "update", "delete"].includes(String(instruction.op))
    && typeof instruction.table === "string"
  );
}

const StickerPart: DataMessagePartComponent = ({ data }) => {
  const value = asRecord(data);
  const mediaAssetId = textValue(value.media_asset_id);
  const label = textValue(value.tags) ?? "sticker";

  if (!mediaAssetId) return <InvalidDataPart name="sticker" />;
  return (
    <a
      href={getMediaUrl(mediaAssetId)}
      target="_blank"
      rel="noreferrer"
      className="inline-flex rounded-2xl p-1 outline-none transition-transform hover:scale-[1.02] focus-visible:ring-2 focus-visible:ring-ring motion-reduce:transition-none"
      aria-label={label}
    >
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={getMediaUrl(mediaAssetId)}
        alt={label}
        className="size-28 object-contain sm:size-32"
        loading="lazy"
      />
    </a>
  );
};

const MemoryRecallPart: DataMessagePartComponent = ({ data }) => {
  const t = useTranslations("chat");
  const value = asRecord(data);
  const status = textValue(value.status) ?? "running";
  const step = textValue(value.step);
  const isError = status === "error";
  const isDone = status === "completed" || step === "done";
  const Icon = isError ? AlertTriangle : isDone ? CheckCircle2 : Loader2;

  return (
    <PartStatus
      icon={<Icon className={cn("size-3.5", !isError && !isDone && "animate-spin motion-reduce:animate-none")} />}
      label={isDone ? t("recallComplete") : t("recallInProgress")}
      detail={step}
      tone={isError ? "danger" : "neutral"}
    />
  );
};

const MemoryWritePart: DataMessagePartComponent = ({ data }) => {
  const t = useTranslations("chat");
  const value = asRecord(data);
  const status = textValue(value.status) ?? "running";
  const isError = status === "error" || status === "failed";
  const isDone = status === "completed" || status === "done";
  return (
    <PartStatus
      icon={<Database className="size-3.5" />}
      label={isDone ? t("writeComplete") : t("writeInProgress")}
      detail={status}
      tone={isError ? "danger" : "neutral"}
    />
  );
};

const TokenUsagePart: DataMessagePartComponent = ({ data }) => {
  const value = asRecord(data);
  const provider = textValue(value.provider);
  const model = textValue(value.model);
  const total = numberValue(value.total_tokens);
  const completion = numberValue(value.completion_tokens);
  const amount = total ?? completion;
  return (
    <PartStatus
      icon={<Coins className="size-3.5" />}
      label={[provider, model].filter(Boolean).join(" · ") || "Token usage"}
      detail={amount === undefined ? undefined : `${amount.toLocaleString()} tokens`}
      tone="neutral"
    />
  );
};

const PromptInspectPart: DataMessagePartComponent = ({ data }) => {
  const t = useTranslations("chat.promptInspector");
  const [open, setOpen] = useState(false);
  if (!isPromptInspectData(data)) return <InvalidDataPart name="prompt-inspect" />;
  return (
    <>
      <Button
        type="button"
        variant="ghost"
        size="sm"
        className="h-7 gap-1.5 rounded-full px-2.5 text-xs text-muted-foreground hover:text-foreground"
        onClick={() => setOpen(true)}
      >
        <FileSearch className="size-3.5" />
        {t("title")}
        <span className="tabular-nums">{data.total_token_estimate}</span>
      </Button>
      <PromptInspector open={open} onOpenChange={setOpen} data={data} />
    </>
  );
};

const ImageJobPart: DataMessagePartComponent = ({ data }) => {
  const value = asRecord(data);
  const jobId = textValue(value.job_id);
  const status = textValue(value.status);
  if (!jobId || !status || !["pending", "running", "completed", "failed"].includes(status)) {
    return <InvalidDataPart name="image-job" />;
  }
  return (
    <ImageGenPlaceholder
      jobId={jobId}
      status={status as "pending" | "running" | "completed" | "failed"}
      url={textValue(value.url)}
      width={numberValue(value.width)}
      height={numberValue(value.height)}
      error={textValue(value.error)}
    />
  );
};

const TableEditSuggestionPart: DataMessagePartComponent = ({ data }) => {
  const t = useTranslations("memory");
  const characterId = useChatStore(
    (state) => state.currentConversation?.character_id ?? null,
  );
  const [previewOpen, setPreviewOpen] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const value = asRecord(data);
  const instructions = Array.isArray(value.instructions)
    ? value.instructions.filter(isFillInstruction)
    : [];
  if (instructions.length === 0) return <InvalidDataPart name="table-edit-suggestion" />;
  if (dismissed) return null;
  if (!characterId) {
    return (
      <div role="alert" className="rounded-lg bg-destructive/10 px-3 py-2 text-xs text-destructive">
        {t("tableFillMissingCharacter")}
      </div>
    );
  }
  return (
    <InteractiveTableEditSuggestion
      instructions={instructions}
      characterId={characterId}
      previewOpen={previewOpen}
      onPreviewOpenChange={setPreviewOpen}
      onDismiss={() => setDismissed(true)}
    />
  );
};

function InteractiveTableEditSuggestion({
  instructions,
  characterId,
  previewOpen,
  onPreviewOpenChange,
  onDismiss,
}: {
  instructions: FillInstruction[];
  characterId: string;
  previewOpen: boolean;
  onPreviewOpenChange: (open: boolean) => void;
  onDismiss: () => void;
}) {
  const t = useTranslations("memory");
  const [activeInstructions, setActiveInstructions] = useState(instructions);
  const { applying, applyResult, error, apply, reset } = useTableFill(characterId);
  function unappliedInstructions() {
    if (!applyResult) return activeInstructions;
    return activeInstructions.filter(
      (_, index) => applyResult.results.find((result) => result.index === index)?.success !== true,
    );
  }

  function closePreview() {
    onPreviewOpenChange(false);
    if (applyResult) {
      const remaining = unappliedInstructions();
      if (remaining.length === 0) onDismiss();
      else setActiveInstructions(remaining);
    }
    reset();
  }

  return (
    <>
      <button
        type="button"
        className="flex w-full items-center gap-2 rounded-xl bg-primary/[0.06] px-3 py-2 text-left text-sm text-foreground ring-1 ring-primary/10 transition-colors hover:bg-primary/[0.1] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        aria-expanded={previewOpen}
        aria-haspopup="dialog"
        onClick={() => onPreviewOpenChange(true)}
      >
        <Sparkles className="size-4 shrink-0 text-primary" />
        <span>{t("aiTableFill")}</span>
        <span className="ms-auto rounded-full bg-background/80 px-2 py-0.5 text-xs tabular-nums text-muted-foreground">
          {activeInstructions.length}
        </span>
      </button>
      <TableFillPreview
        open={previewOpen}
        onOpenChange={(open) => {
          if (open) onPreviewOpenChange(true);
          else closePreview();
        }}
        response={{ instructions: activeInstructions }}
        onApply={() => apply(activeInstructions)}
        onRetryFailed={() => {
          const remaining = unappliedInstructions();
          setActiveInstructions(remaining);
          reset();
          void apply(remaining);
        }}
        applying={applying}
        applyResult={applyResult}
        error={error}
      />
    </>
  );
}

const UnknownDataPart: DataMessagePartComponent = ({ name }) => (
  <UnknownDataPartAlert name={name} />
);

function UnknownDataPartAlert({ name }: { name: string }) {
  const t = useTranslations("chat");
  return (
    <div role="alert" className="flex items-center gap-2 rounded-lg border border-amber-500/25 bg-amber-500/8 px-3 py-2 text-xs text-amber-800 dark:text-amber-200">
      <AlertTriangle className="size-3.5 shrink-0" />
      <span>{t("unsupportedDataPart", { name })}</span>
    </div>
  );
}

function InvalidDataPart({ name }: { name: string }) {
  return (
    <UnknownDataPart
      type="data"
      name={name}
      data={null}
      status={{ type: "complete" }}
    />
  );
}

function PartStatus({
  icon,
  label,
  detail,
  tone,
}: {
  icon: React.ReactNode;
  label: string;
  detail?: string;
  tone: "neutral" | "danger";
}) {
  return (
    <div
      role={tone === "danger" ? "alert" : "status"}
      className={cn(
        "inline-flex max-w-full items-center gap-1.5 rounded-full px-2.5 py-1 text-xs",
        tone === "danger"
          ? "bg-destructive/10 text-destructive"
          : "bg-muted/70 text-muted-foreground",
      )}
    >
      {icon}
      <span className="truncate">{label}</span>
      {detail && <span className="truncate opacity-70">· {detail}</span>}
    </div>
  );
}

export const blackBoxDataPartComponents = {
  by_name: {
    sticker: StickerPart,
    "memory-recall": MemoryRecallPart,
    "memory-write": MemoryWritePart,
    "token-usage": TokenUsagePart,
    "prompt-inspect": PromptInspectPart,
    "image-job": ImageJobPart,
    "table-edit-suggestion": TableEditSuggestionPart,
  },
  Fallback: UnknownDataPart,
} as const;

export function BlackBoxDataPartRegistry() {
  const aui = useAui();
  useAssistantDataUI({ name: "sticker", render: StickerPart });
  useAssistantDataUI({ name: "memory-recall", render: MemoryRecallPart });
  useAssistantDataUI({ name: "memory-write", render: MemoryWritePart });
  useAssistantDataUI({ name: "token-usage", render: TokenUsagePart });
  useAssistantDataUI({ name: "prompt-inspect", render: PromptInspectPart });
  useAssistantDataUI({ name: "image-job", render: ImageJobPart });
  useAssistantDataUI({
    name: "table-edit-suggestion",
    render: TableEditSuggestionPart,
  });
  useEffect(
    () => aui.dataRenderers.setFallbackDataUI(UnknownDataPart),
    [aui],
  );
  return null;
}
