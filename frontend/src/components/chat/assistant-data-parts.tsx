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
} from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";

import { ImageGenPlaceholder } from "@/components/chat/image-gen-placeholder";
import {
  PromptInspector,
  type PromptInspectData,
} from "@/components/chat/prompt-inspector";
import { Button } from "@/components/ui/button";
import { getMediaUrl } from "@/hooks/use-media";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import { useChatStore } from "@/stores/chat-store";

type UnknownRecord = Readonly<Record<string, unknown>>;
type MemoryOperationState = Readonly<{
  operationId?: string;
  status: string;
  error?: string;
}>;

const MEMORY_OPERATION_POLL_INTERVAL_MS = 2_000;
const MEMORY_OPERATION_TERMINAL_STATUSES = new Set([
  "completed",
  "done",
  "failed",
  "error",
  "cancelled",
  "canceled",
]);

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

function useMemoryOperationState(
  initialStatus: string,
  operationId: string | undefined,
  characterId: string | undefined,
): MemoryOperationState {
  const [resolvedOperation, setResolvedOperation] = useState<MemoryOperationState | null>(null);

  useEffect(() => {
    if (initialStatus !== "processing" || !operationId) return;
    if (!characterId) return;

    let pollTimer: ReturnType<typeof setTimeout> | undefined;
    const controller = new AbortController();

    const poll = async () => {
      try {
        const result = await api<UnknownRecord>(
          `/v1/memory/${characterId}/operations/${encodeURIComponent(operationId)}`,
          { signal: controller.signal },
        );
        if (controller.signal.aborted) return;

        const nextStatus = textValue(result.status);
        if (!nextStatus) {
          setResolvedOperation({
            operationId,
            status: "error",
            error: "Memory operation response is missing status",
          });
          return;
        }

        setResolvedOperation({
          operationId,
          status: nextStatus,
          error: textValue(result.error),
        });
        if (!MEMORY_OPERATION_TERMINAL_STATUSES.has(nextStatus)) {
          pollTimer = setTimeout(poll, MEMORY_OPERATION_POLL_INTERVAL_MS);
        }
      } catch (error) {
        if (controller.signal.aborted) return;
        setResolvedOperation({
          operationId,
          status: "error",
          error: error instanceof Error ? error.message : "Failed to load memory operation",
        });
      }
    };

    void poll();
    return () => {
      controller.abort();
      if (pollTimer) clearTimeout(pollTimer);
    };
  }, [characterId, initialStatus, operationId]);

  if (initialStatus === "processing" && operationId && !characterId) {
    return {
      operationId,
      status: "error",
      error: "Memory operation is missing its character context",
    };
  }
  if (resolvedOperation && resolvedOperation.operationId === operationId) {
    return resolvedOperation;
  }
  return { operationId, status: initialStatus };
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
  if (status === "started") return null;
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
  const conversationCharacterId = useChatStore(
    (state) => state.currentConversation?.character_id,
  );
  const initialStatus = textValue(value.status) ?? "running";
  const operation = useMemoryOperationState(
    initialStatus,
    textValue(value.operation_id),
    textValue(value.character_id) ?? conversationCharacterId,
  );
  if (initialStatus === "started") return null;

  const status = operation.status;
  const isError = status === "error" || status === "failed";
  const isDone = status === "completed" || status === "done";
  const isCancelled = status === "cancelled" || status === "canceled";
  return (
    <PartStatus
      icon={<Database className="size-3.5" />}
      label={
        isDone
          ? t("writeComplete")
          : isCancelled
            ? t("writeCancelled")
            : isError
              ? t("writeFailed")
              : t("writeInProgress")
      }
      detail={operation.error ?? status}
      tone={isError || isCancelled ? "danger" : "neutral"}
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
    "memory-retain": MemoryWritePart,
    "token-usage": TokenUsagePart,
    "prompt-inspect": PromptInspectPart,
    "image-job": ImageJobPart,
  },
  Fallback: UnknownDataPart,
} as const;

export function BlackBoxDataPartRegistry() {
  const aui = useAui();
  useAssistantDataUI({ name: "sticker", render: StickerPart });
  useAssistantDataUI({ name: "memory-recall", render: MemoryRecallPart });
  useAssistantDataUI({ name: "memory-retain", render: MemoryWritePart });
  useAssistantDataUI({ name: "token-usage", render: TokenUsagePart });
  useAssistantDataUI({ name: "prompt-inspect", render: PromptInspectPart });
  useAssistantDataUI({ name: "image-job", render: ImageJobPart });
  useEffect(
    () => aui.dataRenderers.setFallbackDataUI(UnknownDataPart),
    [aui],
  );
  return null;
}
