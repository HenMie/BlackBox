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
  system_prompt: <Server className="h-3.5 w-3.5" />,
  memory: <Brain className="h-3.5 w-3.5" />,
  rag: <Search className="h-3.5 w-3.5" />,
  chat_history: <MessageSquare className="h-3.5 w-3.5" />,
  template_messages: <MessageSquare className="h-3.5 w-3.5" />,
};

const SECTION_COLORS: Record<string, string> = {
  system_prompt: "bg-blue-500/15 text-blue-400 border-blue-500/30",
  memory: "bg-purple-500/15 text-purple-400 border-purple-500/30",
  rag: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
  chat_history: "bg-amber-500/15 text-amber-400 border-amber-500/30",
  template_messages: "bg-amber-500/15 text-amber-400 border-amber-500/30",
};

const ROLE_COLORS: Record<string, string> = {
  system: "bg-blue-500/20 text-blue-300",
  user: "bg-green-500/20 text-green-300",
  assistant: "bg-violet-500/20 text-violet-300",
};

export function PromptInspector({ open, onOpenChange, data, thinking }: PromptInspectorProps) {
  const t = useTranslations("chat.promptInspector");
  const ct = useTranslations("chat");
  const [copied, setCopied] = useState(false);

  function handleCopyAll() {
    if (!data) return;
    const text = data.messages
      .map((m) => `[${m.role}]\n${m.content}`)
      .join("\n\n---\n\n");
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl max-h-[85vh] flex flex-col p-0 gap-0 overflow-hidden">
        <DialogHeader className="px-5 pt-5 pb-3 border-b border-border/50">
          <div className="flex items-center justify-between">
            <DialogTitle className="flex items-center gap-2">
              <Cpu className="h-4.5 w-4.5 text-primary" />
              {t("title")}
            </DialogTitle>
            {data && (
              <Button
                size="sm"
                variant="ghost"
                onClick={handleCopyAll}
                className="h-7 gap-1.5 text-xs text-muted-foreground"
              >
                {copied ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
                {copied ? t("copied") : t("copyAll")}
              </Button>
            )}
          </div>
        </DialogHeader>

        {!data ? (
          <div className="flex items-center justify-center py-12 text-sm text-muted-foreground">
            {t("noData")}
          </div>
        ) : (
          <Tabs defaultValue="overview" className="flex-1 min-h-0">
            <TabsList className="mx-5 mt-3">
              <TabsTrigger value="overview">{t("overview")}</TabsTrigger>
              <TabsTrigger value="raw">{t("rawPrompt")}</TabsTrigger>
              {thinking && (
                <TabsTrigger value="thinking">
                  <Brain className="h-3 w-3 mr-1" />
                  {ct("thinkingTab")}
                </TabsTrigger>
              )}
            </TabsList>

            <TabsContent value="overview" className="flex-1 min-h-0 mt-0">
              <ScrollArea className="h-[calc(85vh-140px)]">
                <div className="px-5 py-4 space-y-5">
                  {/* Model Info Card */}
                  <section>
                    <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-2.5">
                      {t("modelInfo")}
                    </h3>
                    <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                      <InfoCell label={t("provider")} value={data.model_info.provider} />
                      <InfoCell label={t("model")} value={data.model_info.model} />
                      {data.model_info.base_url && (
                        <InfoCell label={t("baseUrl")} value={data.model_info.base_url} />
                      )}
                      <InfoCell label={t("temperature")} value={String(data.model_info.temperature)} />
                      <InfoCell label={t("maxTokens")} value={data.model_info.max_tokens.toLocaleString()} />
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
                      <p className="mt-2 text-xs text-muted-foreground">
                        {t("tokenEstimateReason")}: {data.model_info.token_estimate_reason}
                      </p>
                    )}
                  </section>

                  {/* Sections Breakdown */}
                  <section>
                    <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-2.5">
                      {t("sections")}
                    </h3>
                    <div className="space-y-2">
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
                    <div className="mt-3 pt-3 border-t border-border/50 flex items-center justify-between text-sm">
                      <span className="font-medium">{t("totalTokens")}</span>
                      <Badge variant="secondary" className="font-mono text-xs">
                        ~{data.total_token_estimate.toLocaleString()}
                      </Badge>
                    </div>
                  </section>

                  {/* Messages List */}
                  <section>
                    <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-2.5">
                      {t("messages")} ({data.messages.length})
                    </h3>
                    <div className="space-y-1.5">
                      {data.messages.map((msg, i) => (
                        <MessageRow
                          key={i}
                          role={msg.role}
                          contentPreview={msg.content.slice(0, 120) + (msg.content.length > 120 ? "..." : "")}
                          tokenEstimate={msg.token_estimate}
                          t={t}
                        />
                      ))}
                    </div>
                  </section>
                </div>
              </ScrollArea>
            </TabsContent>

            <TabsContent value="raw" className="flex-1 min-h-0 mt-0">
              <ScrollArea className="h-[calc(85vh-140px)]">
                <div className="px-5 py-4 space-y-4">
                  {data.messages.map((msg, i) => (
                    <div key={i} className="space-y-1.5">
                      <div className="flex items-center gap-2">
                        <Badge
                          className={cn(
                            "text-[10px] font-medium border-0",
                            ROLE_COLORS[msg.role] || "bg-muted text-muted-foreground",
                          )}
                        >
                          {t(msg.role as "system" | "user" | "assistant")}
                        </Badge>
                        <span className="text-[10px] text-muted-foreground font-mono">
                          ~{msg.token_estimate.toLocaleString()} tokens
                        </span>
                      </div>
                      <pre className="text-xs leading-relaxed whitespace-pre-wrap break-all rounded-lg bg-muted/50 p-3 border border-border/30 font-mono max-h-80 overflow-auto">
                        {msg.content}
                      </pre>
                    </div>
                  ))}
                </div>
              </ScrollArea>
            </TabsContent>

            {thinking && (
              <TabsContent value="thinking" className="flex-1 min-h-0 mt-0">
                <ScrollArea className="h-[calc(85vh-140px)]">
                  <div className="px-5 py-4">
                    <div className="text-xs leading-relaxed rounded-lg bg-primary/5 border border-primary/10 p-4 max-h-[70vh] overflow-auto">
                      <MarkdownRenderer content={thinking} />
                    </div>
                  </div>
                </ScrollArea>
              </TabsContent>
            )}
          </Tabs>
        )}
      </DialogContent>
    </Dialog>
  );
}

function InfoCell({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-muted/40 border border-border/30 px-3 py-2">
      <div className="text-[10px] text-muted-foreground mb-0.5">{label}</div>
      <div className="text-sm font-medium truncate">{value}</div>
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
  const colorClass = SECTION_COLORS[sectionKey] || "bg-muted text-muted-foreground border-border/30";

  return (
    <div className={cn("flex items-center justify-between rounded-lg border px-3 py-2", colorClass)}>
      <div className="flex items-center gap-2">
        {icon}
        <span className="text-sm font-medium">{label}</span>
      </div>
      <div className="flex items-center gap-3 text-xs font-mono opacity-80">
        {messageCount != null && (
          <span>{messageCount} {t("messageCount")}</span>
        )}
        <span>{charCount.toLocaleString()} {t("charCount")}</span>
        <span className="font-semibold">~{tokenEstimate.toLocaleString()} {t("tokenEstimate")}</span>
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
    <div className="flex items-start gap-2 rounded-lg bg-muted/30 border border-border/20 px-3 py-2">
      <Badge
        className={cn(
          "text-[10px] font-medium shrink-0 mt-0.5 border-0",
          ROLE_COLORS[role] || "bg-muted text-muted-foreground",
        )}
      >
        {t(role as "system" | "user" | "assistant")}
      </Badge>
      <p className="flex-1 text-xs text-muted-foreground line-clamp-2 leading-relaxed">
        {contentPreview}
      </p>
      <span className="text-[10px] text-muted-foreground font-mono shrink-0 mt-0.5">
        ~{tokenEstimate.toLocaleString()}
      </span>
    </div>
  );
}
