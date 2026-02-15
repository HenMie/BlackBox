"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useMemoryVectors, type VectorRecord } from "@/hooks/use-memory";
import { useRelativeTime } from "@/hooks/use-relative-time";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Separator } from "@/components/ui/separator";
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
import { Trash2, Database } from "lucide-react";
import { cn } from "@/lib/utils";

// ── Types ─────────────────────────────────────────────────

interface MemoryVectorViewerProps {
  characterId: string;
}

// ── Helpers ───────────────────────────────────────────────

function getImportanceColor(importance: number): string {
  if (importance >= 0.66) return "bg-emerald-500";
  if (importance >= 0.33) return "bg-amber-400";
  return "bg-muted-foreground/40";
}

function getImportanceLabel(importance: number, t: (key: string) => string): string {
  if (importance >= 0.66) return t("vectorsImportanceHigh");
  if (importance >= 0.33) return t("vectorsImportanceMedium");
  return t("vectorsImportanceLow");
}

// ── Sub-components ────────────────────────────────────────

function RelativeTimeLabel({ dateStr }: { dateStr: string }) {
  const label = useRelativeTime(dateStr);
  return <span className="text-[10px] text-muted-foreground shrink-0">{label}</span>;
}

function VectorCard({
  record,
  expanded,
  onToggle,
}: {
  record: VectorRecord;
  expanded: boolean;
  onToggle: () => void;
}) {
  const t = useTranslations("memory");

  return (
    <div className={cn("rounded-lg border transition-colors", expanded && "ring-1 ring-ring")}>
      <div
        className="flex flex-col gap-2 p-3 cursor-pointer hover:bg-muted/50 transition-colors"
        onClick={onToggle}
      >
        {/* Content preview */}
        <p className={cn("text-sm leading-relaxed break-words", !expanded && "line-clamp-3")}>
          {record.content}
        </p>

        {/* Metadata row */}
        <div className="flex items-center gap-2 flex-wrap">
          <Badge variant="outline" className="text-[10px] px-1.5 py-0">
            {record.source_type}
          </Badge>

          {/* Importance indicator */}
          <div
            className="flex items-center gap-1.5"
            title={getImportanceLabel(record.importance, t)}
          >
            <div className="h-1.5 w-16 rounded-full bg-muted overflow-hidden">
              <div
                className={cn(
                  "h-full rounded-full transition-all",
                  getImportanceColor(record.importance),
                )}
                style={{ width: `${Math.round(record.importance * 100)}%` }}
              />
            </div>
            <span className="text-[10px] text-muted-foreground">
              {Math.round(record.importance * 100)}%
            </span>
          </div>

          <span className="flex-1" />

          <RelativeTimeLabel dateStr={record.created_at} />
        </div>

        {/* Expanded: chunk metadata */}
        {expanded && record.chunk_metadata && (
          <pre className="mt-1 rounded bg-muted p-2 text-xs overflow-x-auto max-h-48">
            {(() => {
              try {
                return JSON.stringify(JSON.parse(record.chunk_metadata), null, 2);
              } catch {
                return record.chunk_metadata;
              }
            })()}
          </pre>
        )}
      </div>
    </div>
  );
}

// ── Loading Skeleton ──────────────────────────────────────

function VectorSkeleton() {
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <Skeleton className="h-5 w-32" />
        <Skeleton className="h-7 w-20" />
      </div>
      <Separator />
      <div className="space-y-2">
        {Array.from({ length: 3 }).map((_, i) => (
          <div key={i} className="rounded-lg border p-3 space-y-2">
            <Skeleton className="h-4 w-full" />
            <Skeleton className="h-4 w-3/4" />
            <div className="flex items-center gap-2">
              <Skeleton className="h-4 w-12 rounded-full" />
              <Skeleton className="h-1.5 w-16 rounded-full" />
              <Skeleton className="h-3 w-16" />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

// ── Main Component ────────────────────────────────────────

export function MemoryVectorViewer({ characterId }: MemoryVectorViewerProps) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const { vectors, loading, clearing, clearAll } = useMemoryVectors(characterId);
  const [confirmClear, setConfirmClear] = useState(false);
  const [expandedIds, setExpandedIds] = useState<Set<string>>(new Set());

  function toggleExpanded(id: string) {
    setExpandedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  async function handleClearAll() {
    await clearAll();
    setConfirmClear(false);
  }

  if (loading) return <VectorSkeleton />;

  return (
    <>
      <div className="space-y-3">
        {/* ── Header ─── */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <h3 className="text-sm font-medium">{t("vectorsTitle")}</h3>
            <Badge variant="secondary" className="text-[10px] px-1.5 py-0">
              {vectors.length}
            </Badge>
          </div>
          {vectors.length > 0 && (
            <Button
              variant="outline"
              size="sm"
              className="h-7 text-xs text-destructive hover:text-destructive hover:bg-destructive/10 cursor-pointer gap-1.5"
              onClick={() => setConfirmClear(true)}
              disabled={clearing}
            >
              <Trash2 className="h-3 w-3" />
              {t("vectorsClearAll")}
            </Button>
          )}
        </div>
        <Separator />

        {/* ── Empty state ─── */}
        {vectors.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-8 text-center">
            <Database className="h-8 w-8 text-muted-foreground/30 mb-3" />
            <p className="text-sm text-muted-foreground">{t("vectorsEmpty")}</p>
            <p className="text-xs text-muted-foreground/70 mt-1">{t("vectorsEmptyHint")}</p>
          </div>
        ) : (
          /* ── Vector list ─── */
          <div className="space-y-2">
            {vectors.map((record) => (
              <VectorCard
                key={record.id}
                record={record}
                expanded={expandedIds.has(record.id)}
                onToggle={() => toggleExpanded(record.id)}
              />
            ))}
          </div>
        )}
      </div>

      {/* ── Clear-all confirmation ─── */}
      <AlertDialog open={confirmClear} onOpenChange={setConfirmClear}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tc("confirm")}</AlertDialogTitle>
            <AlertDialogDescription>{t("vectorsClearConfirm")}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel className="cursor-pointer">{tc("cancel")}</AlertDialogCancel>
            <AlertDialogAction
              onClick={handleClearAll}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90 cursor-pointer"
            >
              {tc("delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
