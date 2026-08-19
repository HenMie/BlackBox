"use client";

import { useMemo, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { BookOpen, Check, ChevronDown, Copy, MoreHorizontal, RefreshCw } from "lucide-react";
import { motion } from "framer-motion";

import { MOTION_DURATION, MOTION_EASE } from "@/components/motion";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import type { DiaryEntry } from "@/hooks/use-diary";

interface JournalCharacter {
  readonly name: string;
  readonly avatar_url: string | null;
}

interface JournalTimelineProps {
  readonly entries: readonly DiaryEntry[];
  readonly characterMap: ReadonlyMap<string, JournalCharacter>;
  readonly loading: boolean;
  readonly error: string | null;
  readonly onRetry: () => void;
  readonly onLoadEarlier: () => void;
}

type CopyStatus = { readonly entryId: string; readonly kind: "copied" | "error"; readonly message: string };

export function JournalTimeline({
  entries,
  characterMap,
  loading,
  error,
  onRetry,
  onLoadEarlier,
}: JournalTimelineProps) {
  const t = useTranslations("social");

  return (
    <div className="flex-1 overflow-y-auto px-4 pb-8 sm:px-7 lg:px-10">
      <div className="mx-auto w-full max-w-[680px] pt-5 lg:pt-7">
        {error ? (
          <div
            role="alert"
            className="mb-5 flex flex-col gap-3 rounded-lg border border-destructive/25 bg-destructive/10 px-4 py-3 text-sm sm:flex-row sm:items-center sm:justify-between"
          >
            <div>
              <p className="font-medium text-foreground">{t("journalLoadFailed")}</p>
              <p className="mt-1 text-destructive">{error}</p>
            </div>
            <Button type="button" variant="outline" size="sm" onClick={onRetry} className="shrink-0">
              <RefreshCw aria-hidden="true" className="size-4" />
              {t("retry")}
            </Button>
          </div>
        ) : null}

        {loading && entries.length === 0 ? (
          <JournalTimelineSkeleton />
        ) : entries.length === 0 ? (
          <div className="flex min-h-[420px] flex-col items-center justify-center px-6 text-center">
            <span className="mb-4 flex size-14 items-center justify-center rounded-full bg-[color:var(--discovery-sage)] text-[color:var(--discovery-sage-foreground)]">
              <BookOpen aria-hidden="true" className="size-6" />
            </span>
            <h2 className="text-lg font-semibold text-foreground">{t("journalEmptyTitle")}</h2>
            <p className="mt-2 max-w-sm text-sm leading-6 text-muted-foreground">{t("journalEmptyDescription")}</p>
          </div>
        ) : (
          <div
            aria-label={t("journalTimeline")}
            className="journal-timeline relative flex flex-col gap-8 pb-1"
          >
            {entries.map((entry, index) => (
              <JournalEntryCard
                key={entry.id}
                entry={entry}
                character={characterMap.get(entry.character_id)}
                emphasized={index === 0}
              />
            ))}
          </div>
        )}

        <div className="flex justify-center pb-4 pt-8">
          <Button
            type="button"
            variant="ghost"
            className="discovery-load-earlier h-10 rounded-full px-5 text-sm shadow-none"
            onClick={onLoadEarlier}
            disabled={loading}
            aria-busy={loading}
          >
            {t("loadEarlierJournal")}
            <ChevronDown aria-hidden="true" className="size-4" />
          </Button>
        </div>
      </div>
    </div>
  );
}

function JournalEntryCard({
  entry,
  character,
  emphasized,
}: {
  readonly entry: DiaryEntry;
  readonly character?: JournalCharacter;
  readonly emphasized: boolean;
}) {
  const t = useTranslations("social");
  const locale = useLocale();
  const [copyStatus, setCopyStatus] = useState<CopyStatus | null>(null);
  const displayName = character?.name ?? t("unknownCharacter");
  const formattedDate = useMemo(() => {
    const date = new Date(`${entry.entry_date}T00:00:00`);
    return new Intl.DateTimeFormat(locale, {
      year: "numeric",
      month: "long",
      day: "numeric",
      weekday: "long",
    }).format(date);
  }, [entry.entry_date, locale]);

  const copyContent = async () => {
    try {
      if (typeof navigator === "undefined" || typeof navigator.clipboard?.writeText !== "function") {
        throw new Error(t("copyUnavailable"));
      }
      await navigator.clipboard.writeText(entry.content);
      setCopyStatus({ entryId: entry.id, kind: "copied", message: t("copySuccess") });
    } catch (copyError) {
      setCopyStatus({
        entryId: entry.id,
        kind: "error",
        message: copyError instanceof Error && copyError.message.trim()
          ? copyError.message
          : t("copyFailed"),
      });
    }
  };

  return (
    <motion.article
      initial={{ opacity: 0, x: 8 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: MOTION_DURATION.normal, ease: MOTION_EASE.out }}
      className="journal-entry relative pl-9 sm:pl-10"
    >
      <span
        aria-hidden="true"
        data-emphasized={emphasized ? "true" : "false"}
        className="journal-timeline-dot absolute left-0 top-6 z-10 size-5 rounded-full border-[3px]"
      />
      <div className="journal-entry-surface rounded-lg p-5 shadow-none sm:p-6">
        <div className="flex items-start justify-between gap-4">
          <div className="flex min-w-0 items-center gap-3">
            <Avatar className="size-11 shrink-0 border border-[color:var(--discovery-divider)]">
              <AvatarImage src={character?.avatar_url ?? undefined} alt="" />
              <AvatarFallback className={emphasized
                ? "bg-[color:var(--discovery-peach)] text-[color:var(--discovery-peach-foreground)]"
                : "bg-[color:var(--discovery-sage)] text-[color:var(--discovery-sage-foreground)]"
              }>
                {displayName[0]?.toUpperCase() ?? "?"}
              </AvatarFallback>
            </Avatar>
            <div className="min-w-0">
              <h2 className="truncate text-[15px] font-semibold text-foreground">{displayName}</h2>
              <p className="mt-0.5 text-xs text-muted-foreground">{formattedDate}</p>
            </div>
          </div>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="size-9 shrink-0 rounded-full text-muted-foreground"
                aria-label={t("journalEntryActions", { name: displayName })}
                title={t("journalEntryActions", { name: displayName })}
              >
                <MoreHorizontal aria-hidden="true" className="size-4" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="min-w-40 rounded-lg">
              <DropdownMenuItem onSelect={() => void copyContent()}>
                {copyStatus?.entryId === entry.id && copyStatus.kind === "copied" ? (
                  <Check aria-hidden="true" className="size-4" />
                ) : (
                  <Copy aria-hidden="true" className="size-4" />
                )}
                {t("copyJournal")}
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
        <div className="mt-5 space-y-4 text-[15px] leading-7 text-foreground/90">
          {entry.content.split(/\n{2,}/).filter(Boolean).map((paragraph, index) => (
            <p key={`${entry.id}-${index}`}>{paragraph}</p>
          ))}
        </div>
        {copyStatus?.entryId === entry.id ? (
          <p
            role={copyStatus.kind === "error" ? "alert" : "status"}
            aria-live={copyStatus.kind === "error" ? "assertive" : "polite"}
            className={copyStatus.kind === "error"
              ? "mt-4 text-xs text-destructive"
              : "mt-4 text-xs text-muted-foreground"
            }
          >
            {copyStatus.message}
          </p>
        ) : null}
      </div>
    </motion.article>
  );
}

function JournalTimelineSkeleton() {
  const t = useTranslations("social");
  return (
    <div role="status" aria-live="polite" aria-busy="true" className="space-y-8">
      <span className="sr-only">{t("loadingJournal")}</span>
      {[0, 1, 2].map((index) => (
        <div key={index} className="flex gap-4 pl-1">
          <Skeleton className="mt-6 size-5 shrink-0 rounded-full" />
          <div className="journal-entry-surface flex-1 rounded-lg p-6 shadow-none">
            <div className="flex items-center gap-3">
              <Skeleton className="size-11 rounded-full" />
              <div className="space-y-2">
                <Skeleton className="h-4 w-28" />
                <Skeleton className="h-3 w-40" />
              </div>
            </div>
            <div className="mt-5 space-y-3">
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-[92%]" />
              <Skeleton className="h-4 w-[74%]" />
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
