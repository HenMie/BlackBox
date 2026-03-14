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
import type { PromptInspectData } from "@/stores/chat-store";

interface PromptInspectorProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  data: PromptInspectData | null;
  thinking?: string | null;
}
const SECTION_ICONS: Record<string, React.ReactNode> = {
  system_prompt: <Server className="h-4 w-4" />,
  memory: <Brain className="h-4 w-4" />,
  rag: <Search className="h-4 w-4" />,
  chat_history: <MessageSquare className="h-4 w-4" />,
  template_messages: <MessageSquare className="h-4 w-4" />,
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
    border: "border-amber-200 dark:border-amber-500/30",
    bg: "bg-amber-50/50 dark:bg-amber-500/10",
    text: "text-amber-950 dark:text-amber-200",
    accent: "bg-amber-500 dark:bg-amber-400",
  },
  template_messages: {
    border: "border-amber-200 dark:border-amber-500/30",
    bg: "bg-amber-50/50 dark:bg-amber-500/10",
    text: "text-amber-950 dark:text-amber-200",
    accent: "bg-amber-500 dark:bg-amber-400",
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

export function PromptInspector({ open, onOpenChange, data, thinking }: PromptInspectorProps) {
  const t = useTranslations("chat.promptInspector");
  const ct = useTranslations("chat");
  const [copiedAll, setCopiedAll] = useState(false);

  function handleCopyAll() {
    if (!data) return;
    const text = data.messages
      .map((m) => `[${m.role}]\n${m.content}`)
      .join("\n\n---\n\n");
    navigator.clipboard.writeText(text);
    setCopiedAll(true);
    setTimeout(() => setCopiedAll(false), 2000);
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl h-[90vh] max-h-[90vh] min-h-0 flex flex-col p-0 gap-0 overflow-hidden sm:rounded-xl border-border/60">
        <DialogHeader className="px-6 py-4 pr-16 border-b border-border/40 bg-muted/20 sm:pr-18">
          <div className="flex items-center justify-between">
            <DialogTitle className="flex items-center gap-2.5 text-base font-semibold">
              <Cpu className="h-5 w-5 text-primary/80" />
              {t("title")}
            </DialogTitle>
            {data && (
              <Button
                size="sm"
                variant="outline"
                onClick={handleCopyAll}
                className="h-8 gap-2 text-xs font-medium border-border/50 hover:bg-muted/50 transition-all"
              >
                {copiedAll ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                {copiedAll ? t("copied") : t("copyAll")}
              </Button>
            )}
          </div>
        </DialogHeader>

        {!data ? (
          <div className="flex items-center justify-center py-20 text-sm text-muted-foreground">
            {t("noData")}
          </div>
        ) : (
          <Tabs defaultValue="overview" className="flex-1 min-h-0 flex flex-col overflow-hidden">
            <TabsList className="px-6 py-2 h-auto bg-transparent border-b border-border/20 justify-start gap-1 rounded-none">
              <TabsTrigger
                value="overview"
                className="px-4 py-2 text-xs font-medium rounded-full data-[state=active]:bg-primary/10 data-[state=active]:text-primary data-[state=active]:shadow-none transition-all"
              >
                {t("overview")}
              </TabsTrigger>
              <TabsTrigger
                value="raw"
                className="px-4 py-2 text-xs font-medium rounded-full data-[state=active]:bg-primary/10 data-[state=active]:text-primary data-[state=active]:shadow-none transition-all"
              >
                {t("rawPrompt")}
              </TabsTrigger>
              {thinking && (
                <TabsTrigger
                  value="thinking"
                  className="px-4 py-2 text-xs font-medium rounded-full data-[state=active]:bg-primary/10 data-[state=active]:text-primary data-[state=active]:shadow-none transition-all"
                >
                  <Brain className="h-3.5 w-3.5 mr-1.5" />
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
                        <div className="mt-3 flex items-start gap-2 px-3 py-2 rounded-lg bg-muted/30 border border-border/20">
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
                      <div className="mt-6 p-4 rounded-xl bg-primary/5 border border-primary/10 flex items-center justify-between">
                        <div className="flex items-center gap-3">
                          <div className="p-2 rounded-lg bg-primary/10">
                            <Cpu className="h-4 w-4 text-primary" />
                          </div>
                          <span className="text-sm font-semibold text-foreground">
                            {t("totalTokens")}
                          </span>
                        </div>
                        <Badge
                          variant="secondary"
                          className="bg-primary/10 text-primary border-primary/20 hover:bg-primary/20 px-3 py-1 text-sm font-mono"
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
                          <IndividualCopyButton content={msg.content} label={ct("copy")} />
                        </div>
                        <div className="relative">
                          <pre className="text-xs leading-relaxed whitespace-pre-wrap break-all rounded-lg bg-muted/40 p-4 border border-border/40 font-mono max-h-[400px] overflow-auto">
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
                      <div className="text-xs leading-relaxed rounded-xl bg-primary/5 border border-primary/10 p-5 shadow-sm">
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
}: {
  content: string;
  label: string;
}) {
  const [copied, setCopied] = useState(false);

  function handleCopy() {
    navigator.clipboard.writeText(content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <Button
      size="icon"
      variant="ghost"
      onClick={handleCopy}
      aria-label={label}
      className="h-7 w-7 text-muted-foreground hover:text-foreground opacity-100 md:opacity-0 md:group-hover:opacity-100 transition-opacity"
      title={label}
    >
      {copied ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
    </Button>
  );
}

function InfoCell({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-muted/30 border border-border/20 px-4 py-3 hover:bg-muted/50 transition-colors">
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
    bg: "bg-muted/40",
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
        <div className={cn("p-1.5 rounded-lg bg-background/50 group-hover:bg-background transition-colors", style.text)}>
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
    <div className="group flex items-start gap-4 rounded-xl bg-muted/20 border border-border/10 p-4 transition-all hover:bg-muted/40 hover:border-border/20">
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
