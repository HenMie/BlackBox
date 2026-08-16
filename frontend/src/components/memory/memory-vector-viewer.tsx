"use client";

import { useEffect, useMemo, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { toast } from "sonner";
import {
  type VectorOrderType,
  type VectorRecord,
  type VectorSourceType,
  useMemoryVectors,
} from "@/hooks/use-memory";
import { useRelativeTime } from "@/hooks/use-relative-time";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Separator } from "@/components/ui/separator";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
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
import {
  ArrowUpDown,
  Copy,
  Database,
  Filter,
  MessageSquareText,
  Search,
  Trash2,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { MemoryInlineError } from "./memory-inline-error";
import { MemoryLoadingStatus } from "./memory-loading-status";

const DEFAULT_PAGE_SIZE = 50;
const SEARCH_DEBOUNCE_MS = 300;
const FALLBACK_PREVIEW_CHARS = 180;

interface MemoryVectorViewerProps {
  characterId: string;
}

function buildPreviewText(record: VectorRecord): string {
  const preview = record.content_preview?.trim();
  if (preview) return preview;
  const normalized = (record.content || "").replace(/\s+/g, " ").trim();
  if (normalized.length <= FALLBACK_PREVIEW_CHARS) return normalized;
  return `${normalized.slice(0, FALLBACK_PREVIEW_CHARS).trimEnd()}…`;
}

function parseChunkMetadata(raw: string | null): unknown {
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return raw;
  }
}

function formatTimestamp(value: string, locale: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(locale, {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

function resolveVectorActionErrorMessage(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

function RelativeTimeLabel({ dateStr }: { dateStr: string }) {
  const label = useRelativeTime(dateStr);
  return <span className="text-[11px] text-muted-foreground">{label}</span>;
}

function SourceBadge({ sourceType }: { sourceType: string }) {
  const t = useTranslations("memory");

  const sourceConfig = useMemo(() => {
    switch (sourceType) {
      case "chat":
        return { label: t("vectorsSourceChat"), className: "text-cyan-700 border-cyan-200 bg-cyan-50" };
      case "diary":
        return { label: t("vectorsSourceDiary"), className: "text-indigo-700 border-indigo-200 bg-indigo-50" };
      case "moment":
        return { label: t("vectorsSourceMoment"), className: "text-emerald-700 border-emerald-200 bg-emerald-50" };
      default:
        return { label: t("vectorsSourceUnknown"), className: "text-muted-foreground" };
    }
  }, [sourceType, t]);

  return (
    <Badge
      variant="outline"
      className={cn("text-[10px] px-2 py-0.5 font-medium", sourceConfig.className)}
    >
      {sourceConfig.label}
    </Badge>
  );
}

function VectorCard({
  record,
  locale,
  onOpen,
}: {
  record: VectorRecord;
  locale: string;
  onOpen: (item: VectorRecord) => void;
}) {
  const t = useTranslations("memory");
  const previewText = buildPreviewText(record);
  const messageCount = Array.isArray(record.source_message_ids) ? record.source_message_ids.length : 0;

  return (
    <button
      type="button"
      onClick={() => onOpen(record)}
      className="group w-full text-left rounded-lg border bg-background p-3 transition-colors hover:border-primary/40 hover:bg-muted/30"
    >
      <div className="flex flex-wrap items-center gap-2">
        <SourceBadge sourceType={record.source_type} />
        {messageCount > 0 && (
          <Badge variant="secondary" className="text-[10px] px-1.5 py-0">
            {t("vectorsMessagesCount", { count: messageCount })}
          </Badge>
        )}
        <span className="ml-auto text-[11px] text-muted-foreground">{formatTimestamp(record.created_at, locale)}</span>
      </div>

      <p className="mt-2 text-sm leading-relaxed break-words line-clamp-3">{previewText || "-"}</p>

      <div className="mt-2 flex items-center gap-2 text-muted-foreground">
        <RelativeTimeLabel dateStr={record.created_at} />
        <span className="text-[11px]">•</span>
        <span className="text-[11px]">{t("vectorsOpenDetail")}</span>
      </div>
    </button>
  );
}

function VectorSkeleton() {
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="h-8 w-24" />
      </div>
      <div className="grid gap-2">
        {Array.from({ length: 6 }).map((_, idx) => (
          <div key={idx} className="rounded-lg border p-3 space-y-2">
            <Skeleton className="h-4 w-28" />
            <Skeleton className="h-4 w-full" />
            <Skeleton className="h-4 w-4/5" />
          </div>
        ))}
      </div>
    </div>
  );
}

function VectorDetailSheet({
  record,
  open,
  onOpenChange,
}: {
  record: VectorRecord | null;
  open: boolean;
  onOpenChange: (next: boolean) => void;
}) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const locale = useLocale();

  const parsedMetadata = useMemo(() => parseChunkMetadata(record?.chunk_metadata ?? null), [record?.chunk_metadata]);
  const metadataText = useMemo(() => {
    if (!parsedMetadata) return "";
    if (typeof parsedMetadata === "string") return parsedMetadata;
    try {
      return JSON.stringify(parsedMetadata, null, 2);
    } catch {
      return String(parsedMetadata);
    }
  }, [parsedMetadata]);

  async function copyText(value: string) {
    if (!value) return;
    try {
      await navigator.clipboard.writeText(value);
      toast.success(t("vectorsCopied"));
    } catch (error) {
      toast.error(resolveVectorActionErrorMessage(error, t("vectorsCopyFailed")));
    }
  }

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="w-full sm:max-w-xl p-0">
        <SheetHeader className="border-b px-4 py-3">
          <div className="flex items-center gap-2">
            <SourceBadge sourceType={record?.source_type ?? ""} />
            <span className="text-xs text-muted-foreground">{record ? formatTimestamp(record.created_at, locale) : ""}</span>
          </div>
          <SheetTitle className="text-base">{t("vectorsDetailTitle")}</SheetTitle>
          <SheetDescription>{t("vectorsDetailHint")}</SheetDescription>
        </SheetHeader>

        <ScrollArea className="h-[calc(100vh-120px)] px-4 pb-4">
          <div className="space-y-4 pt-4">
            <section className="space-y-2">
              <div className="flex items-center justify-between">
                <h4 className="text-sm font-medium">{t("vectorsFullContent")}</h4>
                <Button
                  variant="outline"
                  size="sm"
                  className="h-7 text-xs gap-1"
                  onClick={() => copyText(record?.content ?? "")}
                >
                  <Copy className="h-3 w-3" />
                  {t("vectorsCopyContent")}
                </Button>
              </div>
              <div className="rounded-md border bg-muted/20 p-3 text-sm whitespace-pre-wrap break-words">
                {record?.content || "-"}
              </div>
            </section>

            {record?.source_message_ids && record.source_message_ids.length > 0 && (
              <section className="space-y-2">
                <div className="flex items-center justify-between">
                  <h4 className="text-sm font-medium">{t("vectorsSourceMessageIds")}</h4>
                  <Button
                    variant="outline"
                    size="sm"
                    className="h-7 text-xs gap-1"
                    onClick={() => copyText(record.source_message_ids?.join("\n") ?? "")}
                  >
                    <Copy className="h-3 w-3" />
                    {t("vectorsCopyIds")}
                  </Button>
                </div>
                <div className="rounded-md border bg-muted/20 p-3 text-xs font-mono break-all space-y-1">
                  {record.source_message_ids.map((value) => (
                    <div key={value}>{value}</div>
                  ))}
                </div>
              </section>
            )}

            {record?.user_profile_id && (
              <section className="space-y-2">
                <h4 className="text-sm font-medium">{t("vectorsUserProfileId")}</h4>
                <div className="rounded-md border bg-muted/20 p-3 text-xs font-mono break-all">
                  {record.user_profile_id}
                </div>
              </section>
            )}

            {metadataText && (
              <section className="space-y-2">
                <div className="flex items-center justify-between">
                  <h4 className="text-sm font-medium">{t("vectorsChunkMetadata")}</h4>
                  <Button
                    variant="outline"
                    size="sm"
                    className="h-7 text-xs gap-1"
                    onClick={() => copyText(metadataText)}
                  >
                    <Copy className="h-3 w-3" />
                    {t("vectorsCopyMetadata")}
                  </Button>
                </div>
                <pre className="rounded-md border bg-muted/20 p-3 text-xs overflow-auto max-h-80">
                  {metadataText}
                </pre>
              </section>
            )}
          </div>
        </ScrollArea>

        <div className="border-t px-4 py-3">
          <Button variant="outline" size="sm" onClick={() => onOpenChange(false)}>
            {tc("close")}
          </Button>
        </div>
      </SheetContent>
    </Sheet>
  );
}

export function MemoryVectorViewer({ characterId }: MemoryVectorViewerProps) {
  return <MemoryVectorViewerContent key={characterId} characterId={characterId} />;
}

function MemoryVectorViewerContent({ characterId }: MemoryVectorViewerProps) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const locale = useLocale();

  const [confirmClear, setConfirmClear] = useState(false);
  const [clearError, setClearError] = useState("");
  const [selected, setSelected] = useState<VectorRecord | null>(null);
  const [sourceType, setSourceType] = useState<VectorSourceType>("all");
  const [sortOrder, setSortOrder] = useState<VectorOrderType>("desc");
  const [searchInput, setSearchInput] = useState("");
  const [searchKeyword, setSearchKeyword] = useState("");

  useEffect(() => {
    const timer = setTimeout(() => {
      setSearchKeyword(searchInput.trim());
    }, SEARCH_DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const {
    vectors,
    total,
    loading,
    loadingMore,
    hasMore,
    clearing,
    error,
    refresh,
    loadMore,
    clearAll,
  } = useMemoryVectors(characterId, {
    sourceType,
    keyword: searchKeyword,
    order: sortOrder,
    pageSize: DEFAULT_PAGE_SIZE,
  });

  const hasFilter = sourceType !== "all" || searchKeyword.length > 0;
  const isInitialLoading = loading && vectors.length === 0;

  async function handleClearAll() {
    setClearError("");
    try {
      await clearAll();
      setConfirmClear(false);
      toast.success(t("vectorsClearSuccess"));
    } catch (error) {
      setClearError(resolveVectorActionErrorMessage(error, t("vectorsClearFailed")));
    }
  }

  if (isInitialLoading) {
    return (
      <>
        <MemoryLoadingStatus className="sr-only">{tc("loading")}</MemoryLoadingStatus>
        <VectorSkeleton />
      </>
    );
  }

  return (
    <>
      <div className="space-y-3">
        <div className="flex flex-col gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-medium">{t("vectorsTitle")}</h3>
            <Badge variant="secondary" className="text-[11px]">
              {t("vectorsCount", { count: total })}
            </Badge>
            <span className="ml-auto text-xs text-muted-foreground">
              {vectors.length}/{total}
            </span>
            {total > 0 && (
              <Button
                variant="outline"
                size="sm"
                className="h-8 text-xs text-destructive hover:text-destructive hover:bg-destructive/10 gap-1.5"
                onClick={() => {
                  setClearError("");
                  setConfirmClear(true);
                }}
                disabled={clearing}
                aria-busy={clearing ? "true" : undefined}
                aria-live={clearing ? "polite" : undefined}
                aria-atomic={clearing ? "true" : undefined}
              >
                <Trash2 className="h-3.5 w-3.5" />
                {clearing ? t("vectorsClearing") : t("vectorsClearAll")}
              </Button>
            )}
          </div>

          <div className="grid gap-2 md:grid-cols-[1fr_160px_160px]">
            <div className="relative">
              <Search className="absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
              <Input
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                disabled={clearing}
                placeholder={t("vectorsSearchPlaceholder")}
                aria-label={t("vectorsSearchPlaceholder")}
                className="h-9 pl-8 text-sm"
              />
            </div>

            <Select
              value={sourceType}
              onValueChange={(value) => setSourceType(value as VectorSourceType)}
              disabled={clearing}
            >
              <SelectTrigger className="h-9" aria-label={t("vectorsFilterSource")}>
                <div className="flex items-center gap-1.5 text-xs text-muted-foreground mr-1">
                  <Filter className="h-3.5 w-3.5" />
                  <span>{t("vectorsFilterSource")}</span>
                </div>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">{t("vectorsSourceAll")}</SelectItem>
                <SelectItem value="chat">{t("vectorsSourceChat")}</SelectItem>
                <SelectItem value="diary">{t("vectorsSourceDiary")}</SelectItem>
                <SelectItem value="moment">{t("vectorsSourceMoment")}</SelectItem>
              </SelectContent>
            </Select>

            <Select
              value={sortOrder}
              onValueChange={(value) => setSortOrder(value as VectorOrderType)}
              disabled={clearing}
            >
              <SelectTrigger className="h-9" aria-label={t("vectorsSortLabel")}>
                <div className="flex items-center gap-1.5 text-xs text-muted-foreground mr-1">
                  <ArrowUpDown className="h-3.5 w-3.5" />
                  <span>{t("vectorsSortLabel")}</span>
                </div>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="desc">{t("vectorsSortNewest")}</SelectItem>
                <SelectItem value="asc">{t("vectorsSortOldest")}</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>

        <Separator />

        {error && (
          <div className="space-y-2">
            <MemoryInlineError title={t("vectorsLoadFailed")} detail={error} />
            <Button
              variant="outline"
              size="sm"
              onClick={() => void refresh()}
              disabled={loading}
              className="w-full cursor-pointer"
            >
              {loading ? t("vectorsRetryingLoad") : t("vectorsRetryLoad")}
            </Button>
          </div>
        )}

        {vectors.length === 0 ? (
          error ? null : (
            <div className="flex flex-col items-center justify-center py-10 text-center">
              {hasFilter ? (
                <MessageSquareText className="h-8 w-8 text-muted-foreground/40 mb-2" />
              ) : (
                <Database className="h-8 w-8 text-muted-foreground/30 mb-2" />
              )}
              <p className="text-sm text-muted-foreground">
                {hasFilter ? t("vectorsNoResult") : t("vectorsEmpty")}
              </p>
              {!hasFilter && (
                <p className="text-xs text-muted-foreground/70 mt-1">{t("vectorsEmptyHint")}</p>
              )}
            </div>
          )
        ) : (
          <div className="space-y-2">
            {vectors.map((record) => (
              <VectorCard
                key={record.id}
                record={record}
                locale={locale}
                onOpen={setSelected}
              />
            ))}

            {hasMore && (
              <Button
                variant="outline"
                className="w-full h-9 text-sm"
                onClick={() => void loadMore()}
                disabled={loadingMore}
                aria-busy={loadingMore ? "true" : undefined}
                aria-live={loadingMore ? "polite" : undefined}
                aria-atomic={loadingMore ? "true" : undefined}
              >
                {loadingMore ? t("vectorsLoadingMore") : t("vectorsLoadMore")}
              </Button>
            )}
          </div>
        )}
      </div>

      <VectorDetailSheet
        open={Boolean(selected)}
        record={selected}
        onOpenChange={(open) => {
          if (!open) setSelected(null);
        }}
      />

      <AlertDialog
        open={confirmClear}
        onOpenChange={(open) => {
          if (!open && !clearing) {
            setClearError("");
            setConfirmClear(false);
          } else if (open) {
            setConfirmClear(true);
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tc("confirm")}</AlertDialogTitle>
            <AlertDialogDescription>{t("vectorsClearConfirm")}</AlertDialogDescription>
          </AlertDialogHeader>
          {clearError ? (
            <MemoryInlineError
              title={t("vectorsClearFailed")}
              detail={clearError}
              className="bg-destructive/10"
            />
          ) : null}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={clearing}>{tc("cancel")}</AlertDialogCancel>
            <AlertDialogAction
              onClick={(event) => {
                event.preventDefault();
                void handleClearAll();
              }}
              disabled={clearing}
              aria-busy={clearing ? "true" : undefined}
              aria-live={clearing ? "polite" : undefined}
              aria-atomic={clearing ? "true" : undefined}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {clearing ? t("vectorsClearing") : tc("delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
