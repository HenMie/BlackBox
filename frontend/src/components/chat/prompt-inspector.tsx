"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { Copy, Check, Brain, MessageSquare, Server, Cpu, Search } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { MarkdownRenderer } from "@/components/chat/markdown-renderer";

export interface PromptInspectSection {
  key: string;
  content: string;
  char_count: number;
  token_estimate: number;
  message_count?: number;
}

export interface PromptInspectMessage {
  role: string;
  content: string;
  token_estimate: number;
}

export interface PromptInspectData {
  model_info: {
    model_preset_id?: string | null;
    provider: string;
    model: string;
    base_url?: string | null;
    temperature: number | null;
    max_tokens: number;
    top_p: number | null;
    reasoning_effort?: string | null;
    thinking_mode?: "auto" | "enabled" | "disabled";
    token_estimate_mode?: string;
    token_estimate_source?: string;
    token_estimate_reason?: string | null;
  };
  sections: PromptInspectSection[];
  messages: PromptInspectMessage[];
  total_token_estimate: number;
  context_usage?: {
    system_tokens: number;
    tools_tokens: number;
    messages_tokens: number;
    total_prompt_tokens: number;
    estimation_mode: string;
  };
}

interface PromptInspectorProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  data: PromptInspectData | null;
  thinking?: string | null;
}
const SECTION_ICONS: Record<string, React.ReactNode> = {
  system_prompt: <Server aria-hidden="true" className="h-4 w-4" />,
  memory: <Brain aria-hidden="true" className="h-4 w-4" />,
  rag: <Search aria-hidden="true" className="h-4 w-4" />,
  chat_history: <MessageSquare aria-hidden="true" className="h-4 w-4" />,
  template_messages: <MessageSquare aria-hidden="true" className="h-4 w-4" />,
};

const SECTION_STYLES: Record<string, { border: string; bg: string; text: string; accent: string }> = {
  system_prompt: {
    border: "border-blue-200 dark:border-blue-500/30",
    bg: "bg-blue-50/50 dark:bg-blue-500/10",
    text: "text-blue-900 dark:text-blue-200",
    accent: "bg-blue-500 dark:bg-blue-400",
  },
  memory: {
    border: "border-violet-200 dark:border-violet-500/30",
    bg: "bg-violet-50/50 dark:bg-violet-500/10",
    text: "text-violet-900 dark:text-violet-200",
    accent: "bg-violet-500 dark:bg-violet-400",
  },
  rag: {
    border: "border-emerald-200 dark:border-emerald-500/30",
    bg: "bg-emerald-50/50 dark:bg-emerald-500/10",
    text: "text-emerald-900 dark:text-emerald-200",
    accent: "bg-emerald-500 dark:bg-emerald-400",
  },
  chat_history: {
    border: "border-slate-200 dark:border-slate-500/30",
    bg: "bg-slate-50/60 dark:bg-slate-500/10",
    text: "text-slate-900 dark:text-slate-200",
    accent: "bg-slate-400 dark:bg-slate-300",
  },
  template_messages: {
    border: "border-slate-200 dark:border-slate-500/30",
    bg: "bg-slate-50/60 dark:bg-slate-500/10",
    text: "text-slate-900 dark:text-slate-200",
    accent: "bg-slate-400 dark:bg-slate-300",
  },
};

const ROLE_COLORS: Record<string, string> = {
  system:
    "border-blue-200 bg-blue-50 text-blue-900 dark:border-blue-500/30 dark:bg-blue-500/15 dark:text-blue-200",
  user:
    "border-emerald-200 bg-emerald-50 text-emerald-900 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200",
  assistant:
    "border-violet-200 bg-violet-50 text-violet-900 dark:border-violet-500/30 dark:bg-violet-500/15 dark:text-violet-200",
};

function resolveCopyErrorMessage(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

export function PromptInspector({ open, onOpenChange, data, thinking }: PromptInspectorProps) {
  const t = useTranslations("chat.promptInspector");
  const ct = useTranslations("chat");
  const commonT = useTranslations("common");
  const [copiedAll, setCopiedAll] = useState(false);
  const [copyAllError, setCopyAllError] = useState<string | null>(null);

  async function handleCopyAll() {
    if (!data) return;
    const text = data.messages
      .map((m) => `[${m.role}]\n${m.content}`)
      .join("\n\n---\n\n");
    setCopyAllError(null);
    try {
      await navigator.clipboard.writeText(text);
      setCopiedAll(true);
      setTimeout(() => setCopiedAll(false), 2000);
    } catch (error) {
      setCopiedAll(false);
      setCopyAllError(resolveCopyErrorMessage(error, commonT("copyFailed")));
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl h-[90vh] max-h-[90vh] min-h-0 flex flex-col p-0 gap-0 overflow-hidden sm:rounded-xl border-border/60">
        <DialogHeader className="border-b border-paper-border/28 bg-paper-muted/22 px-6 py-4 pr-16 sm:pr-18">
          <div className="flex items-center justify-between">
            <DialogTitle className="flex items-center gap-2.5 text-base font-semibold">
              <Cpu aria-hidden="true" className="h-5 w-5 text-primary/80" />
              {t("title")}
            </DialogTitle>
            {data && (
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => {
                  void handleCopyAll();
                }}
                aria-label={copiedAll ? t("copied") : t("copyAll")}
                title={copiedAll ? t("copied") : t("copyAll")}
                className="h-8 gap-2 border-paper-border/35 text-xs font-medium hover:bg-paper-muted/52 transition-all"
              >
                {copiedAll ? (
                  <Check aria-hidden="true" className="h-3.5 w-3.5" />
                ) : (
                  <Copy aria-hidden="true" className="h-3.5 w-3.5" />
                )}
                {copiedAll ? t("copied") : t("copyAll")}
              </Button>
            )}
          </div>
          {copyAllError ? (
            <p
              role="alert"
              aria-label={commonT("copyFailed")}
              className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
            >
              {copyAllError}
            </p>
          ) : null}
        </DialogHeader>

        {!data ? (
          <div className="flex items-center justify-center py-20 text-sm text-muted-foreground">
            {t("noData")}
          </div>
        ) : (
          <Tabs defaultValue="overview" className="flex-1 min-h-0 flex flex-col overflow-hidden">
            <TabsList className="h-auto justify-start gap-1 rounded-none border-b border-paper-border/20 bg-transparent px-6 py-2">
              <TabsTrigger
                value="overview"
                className="px-4 py-2 text-xs font-medium rounded-full data-[state=active]:bg-paper-muted/72 data-[state=active]:text-primary data-[state=active]:shadow-none transition-all"
              >
                {t("overview")}
              </TabsTrigger>
              <TabsTrigger
                value="raw"
                className="px-4 py-2 text-xs font-medium rounded-full data-[state=active]:bg-paper-muted/72 data-[state=active]:text-primary data-[state=active]:shadow-none transition-all"
              >
                {t("rawPrompt")}
              </TabsTrigger>
              {thinking && (
                <TabsTrigger
                  value="thinking"
                  className="px-4 py-2 text-xs font-medium rounded-full data-[state=active]:bg-paper-muted/72 data-[state=active]:text-primary data-[state=active]:shadow-none transition-all"
                >
                  <Brain aria-hidden="true" className="h-3.5 w-3.5 mr-1.5" />
                  {ct("thinkingTab")}
                </TabsTrigger>
              )}
            </TabsList>

            <div className="flex-1 min-h-0 overflow-hidden">
              <TabsContent value="overview" className="h-full min-h-0 m-0">
                <ScrollArea className="h-full min-h-0">
                  <div className="px-6 py-6 space-y-8">
                    {/* Model Info Card */}
                    <section>
                      <div className="flex items-center gap-2 mb-4">
                        <div className="h-1 w-1 rounded-full bg-primary" />
                        <h3 className="text-[11px] font-bold text-muted-foreground uppercase tracking-widest">
                          {t("modelInfo")}
                        </h3>
                      </div>
                      <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                        <InfoCell label={t("provider")} value={data.model_info.provider} />
                        <InfoCell label={t("model")} value={data.model_info.model} />
                        {data.model_info.base_url && (
                          <InfoCell label={t("baseUrl")} value={data.model_info.base_url} />
                        )}
                        <InfoCell label={t("temperature")} value={String(data.model_info.temperature)} />
                        <InfoCell
                          label={t("maxTokens")}
                          value={data.model_info.max_tokens.toLocaleString()}
                        />
                        <InfoCell label={t("topP")} value={String(data.model_info.top_p)} />
                        {data.model_info.token_estimate_mode && (
                          <InfoCell
                            label={t("tokenEstimateMode")}
                            value={data.model_info.token_estimate_mode}
                          />
                        )}
                        {data.model_info.token_estimate_source && (
                          <InfoCell
                            label={t("tokenEstimateSource")}
                            value={data.model_info.token_estimate_source}
                          />
                        )}
                      </div>
                      {data.model_info.token_estimate_reason && (
                        <div className="mt-3 flex items-start gap-2 rounded-lg border border-paper-border/20 bg-paper-muted/32 px-3 py-2">
                          <span className="text-[10px] font-bold text-muted-foreground uppercase shrink-0 mt-0.5">
                            {t("tokenEstimateReason")}:
                          </span>
                          <span className="text-xs text-muted-foreground">
                            {data.model_info.token_estimate_reason}
                          </span>
                        </div>
                      )}
                    </section>

                    {/* Sections Breakdown */}
                    <section>
                      <div className="flex items-center gap-2 mb-4">
                        <div className="h-1 w-1 rounded-full bg-primary" />
                        <h3 className="text-[11px] font-bold text-muted-foreground uppercase tracking-widest">
                          {t("sections")}
                        </h3>
                      </div>
                      <div className="space-y-2.5">
                        {data.sections.map((sec) => (
                          <SectionRow
                            key={sec.key}
                            sectionKey={sec.key}
                            charCount={sec.char_count}
                            tokenEstimate={sec.token_estimate}
                            messageCount={sec.message_count}
                            t={t}
                          />
                        ))}
                      </div>

                      {/* Total */}
                      <div className="mt-6 flex items-center justify-between rounded-xl border border-paper-border/24 bg-paper-muted/26 p-4">
                        <div className="flex items-center gap-3">
                          <div className="rounded-lg bg-paper/84 p-2">
                            <Cpu aria-hidden="true" className="h-4 w-4 text-primary" />
                          </div>
                          <span className="text-sm font-semibold text-foreground">
                            {t("totalTokens")}
                          </span>
                        </div>
                        <Badge
                          variant="secondary"
                          className="border-paper-border/22 bg-paper/84 px-3 py-1 text-sm font-mono text-primary hover:bg-paper-muted/60"
                        >
                          {data.total_token_estimate.toLocaleString()}
                        </Badge>
                      </div>
                    </section>

                    {/* Messages List */}
                    <section>
                      <div className="flex items-center gap-2 mb-4">
                        <div className="h-1 w-1 rounded-full bg-primary" />
                        <h3 className="text-[11px] font-bold text-muted-foreground uppercase tracking-widest">
                          {t("messages")} ({data.messages.length})
                        </h3>
                      </div>
                      <div className="space-y-2">
                        {data.messages.map((msg, i) => (
                          <MessageRow
                            key={i}
                            role={msg.role}
                            contentPreview={msg.content}
                            tokenEstimate={msg.token_estimate}
                            t={t}
                          />
                        ))}
                      </div>
                    </section>
                  </div>
                </ScrollArea>
              </TabsContent>

              <TabsContent value="raw" className="h-full min-h-0 m-0">
                <ScrollArea className="h-full min-h-0">
                  <div className="px-6 py-6 space-y-6">
                    {data.messages.map((msg, i) => (
                      <div key={i} className="group relative space-y-2">
                        <div className="flex items-center justify-between gap-3">
                          <div className="flex items-center gap-2 min-w-0">
                            <Badge
                              variant="outline"
                              className={cn(
                                "text-[10px] font-bold uppercase tracking-tight px-2 py-0",
                                ROLE_COLORS[msg.role] || "bg-muted text-muted-foreground",
                              )}
                            >
                              {t(msg.role as "system" | "user" | "assistant")}
                            </Badge>
                            <span className="text-[10px] text-muted-foreground font-mono">
                              {msg.token_estimate.toLocaleString()} tokens
                            </span>
                          </div>
                          <IndividualCopyButton
                            content={msg.content}
                            label={ct("copy")}
                            copiedLabel={t("copied")}
                            copyFailedLabel={commonT("copyFailed")}
                          />
                        </div>
                        <div className="relative">
                          <pre className="max-h-[400px] overflow-auto rounded-lg border border-paper-border/34 bg-paper-muted/44 p-4 font-mono text-xs leading-relaxed whitespace-pre-wrap break-all">
                            {msg.content}
                          </pre>
                        </div>
                      </div>
                    ))}
                  </div>
                </ScrollArea>
              </TabsContent>

              {thinking && (
                <TabsContent value="thinking" className="h-full min-h-0 m-0">
                  <ScrollArea className="h-full min-h-0">
                    <div className="px-6 py-6">
                      <div className="rounded-xl border border-paper-border/24 bg-paper-muted/24 p-5 text-xs leading-relaxed shadow-sm">
                        <MarkdownRenderer content={thinking} />
                      </div>
                    </div>
                  </ScrollArea>
                </TabsContent>
              )}
            </div>
          </Tabs>
        )}
      </DialogContent>
    </Dialog>
  );
}

function IndividualCopyButton({
  content,
  label,
  copiedLabel,
  copyFailedLabel,
}: {
  content: string;
  label: string;
  copiedLabel: string;
  copyFailedLabel: string;
}) {
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState<string | null>(null);
  const actionLabel = copied ? copiedLabel : label;

  async function handleCopy() {
    setCopyError(null);
    try {
      await navigator.clipboard.writeText(content);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (error) {
      setCopied(false);
      setCopyError(resolveCopyErrorMessage(error, copyFailedLabel));
    }
  }

  return (
    <div className="flex flex-col items-end gap-1">
      <Button
        type="button"
        size="icon"
        variant="ghost"
        onClick={() => {
          void handleCopy();
        }}
        aria-label={actionLabel}
        className="h-7 w-7 text-muted-foreground hover:text-foreground opacity-100 md:opacity-0 md:group-hover:opacity-100 transition-opacity"
        title={actionLabel}
      >
        {copied ? (
          <Check aria-hidden="true" className="h-3 w-3" />
        ) : (
          <Copy aria-hidden="true" className="h-3 w-3" />
        )}
      </Button>
      {copyError ? (
        <p
          role="alert"
          aria-label={copyFailedLabel}
          className="max-w-52 text-right text-[11px] leading-tight text-destructive"
        >
          {copyError}
        </p>
      ) : null}
    </div>
  );
}

function InfoCell({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-paper-border/20 bg-paper-muted/32 px-4 py-3 transition-colors hover:bg-paper-muted/48">
      <div className="text-[10px] font-bold text-muted-foreground/80 uppercase tracking-tight mb-1">
        {label}
      </div>
      <div className="text-sm font-semibold truncate text-foreground/90">{value}</div>
    </div>
  );
}

function SectionRow({
  sectionKey,
  charCount,
  tokenEstimate,
  messageCount,
  t,
}: {
  sectionKey: string;
  charCount: number;
  tokenEstimate: number;
  messageCount?: number;
  t: ReturnType<typeof useTranslations>;
}) {
  const sectionLabelMap: Record<string, string> = {
    system_prompt: "systemPrompt",
    memory: "memory",
    memory_structured_hits: "memoryStructuredHits",
    memory_chat_hits: "memoryChatHits",
    rag: "rag",
    chat_history: "chatHistory",
    template_messages: "templateMessages",
  };
  const label = t(sectionLabelMap[sectionKey] || sectionKey);
  const icon = SECTION_ICONS[sectionKey];
  const style = SECTION_STYLES[sectionKey] || {
    border: "border-border/30",
    bg: "bg-paper-muted/40",
    text: "text-muted-foreground",
    accent: "bg-muted-foreground/30",
  };

  return (
    <div
      className={cn(
        "group relative flex items-center justify-between rounded-xl border pl-1 pr-4 py-2.5 transition-all hover:shadow-sm",
        style.bg,
        style.border,
      )}
    >
      <div className={cn("absolute left-0 top-3 bottom-3 w-1 rounded-r-full", style.accent)} />
      <div className="flex items-center gap-3 pl-3">
        <div className={cn("rounded-lg bg-paper/58 p-1.5 transition-colors group-hover:bg-paper/74", style.text)}>
          {icon}
        </div>
        <span className={cn("text-sm font-semibold", style.text)}>{label}</span>
      </div>
      <div className="flex items-center gap-4 text-xs font-mono">
        {messageCount != null && (
          <div className="flex flex-col items-end">
            <span className="text-[9px] text-muted-foreground uppercase font-sans font-bold leading-none mb-1">
              {t("messageCount")}
            </span>
            <span className="font-medium text-foreground/80">{messageCount}</span>
          </div>
        )}
        <div className="flex flex-col items-end">
          <span className="text-[9px] text-muted-foreground uppercase font-sans font-bold leading-none mb-1">
            {t("charCount")}
          </span>
          <span className="font-medium text-foreground/80">{charCount.toLocaleString()}</span>
        </div>
        <div className="flex flex-col items-end">
          <span className="text-[9px] text-muted-foreground uppercase font-sans font-bold leading-none mb-1">
            {t("tokenEstimate")}
          </span>
          <span className={cn("font-bold", style.text)}>{tokenEstimate.toLocaleString()}</span>
        </div>
      </div>
    </div>
  );
}

function MessageRow({
  role,
  contentPreview,
  tokenEstimate,
  t,
}: {
  role: string;
  contentPreview: string;
  tokenEstimate: number;
  t: ReturnType<typeof useTranslations>;
}) {
  return (
    <div className="group flex items-start gap-4 rounded-xl border border-paper-border/12 bg-paper-muted/24 p-4 transition-all hover:border-paper-border/20 hover:bg-paper-muted/40">
      <Badge
        className={cn(
          "text-[10px] font-bold uppercase tracking-tight shrink-0 mt-0.5 px-2 py-0.5",
          ROLE_COLORS[role] || "bg-muted text-muted-foreground",
        )}
      >
        {t(role as "system" | "user" | "assistant")}
      </Badge>
      <div className="flex-1 min-w-0">
        <p className="text-xs text-foreground/80 line-clamp-2 leading-relaxed break-words italic group-hover:text-foreground transition-colors">
          &quot;{contentPreview}&quot;
        </p>
      </div>
      <div className="flex flex-col items-end gap-1 shrink-0 mt-0.5">
        <span className="text-[10px] font-bold text-muted-foreground uppercase tracking-tighter mb-1">
          Tokens
        </span>
        <span className="text-xs font-mono font-bold text-foreground/70">
          {tokenEstimate.toLocaleString()}
        </span>
      </div>
    </div>
  );
}
