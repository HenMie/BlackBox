"use client";

import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { AlertTriangle, CalendarDays, ChevronLeft, ChevronRight, Plus, RefreshCw, Trash2, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { type CalendarItem, useCalendar } from "@/hooks/use-calendar";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";

interface AnniversaryCalendarProps {
  characterId: string | null;
  festivalsEnabled: boolean;
  onFestivalsEnabledChange: (enabled: boolean) => void;
}

interface AnniversaryFormState {
  id?: string;
  title: string;
  date: string;
  note: string;
}

interface CalendarActionErrorState {
  readonly title: string;
  readonly message: string;
}

function resolveCalendarActionError(error: unknown, fallback: string) {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message;
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

export function AnniversaryCalendar({ characterId, festivalsEnabled, onFestivalsEnabledChange }: AnniversaryCalendarProps) {
  const t = useTranslations("calendar");
  const tc = useTranslations("common");
  const fieldIdPrefix = useId();
  const anniversaryTitleId = `${fieldIdPrefix}-anniversary-title`;
  const anniversaryDateId = `${fieldIdPrefix}-anniversary-date`;
  const anniversaryNoteId = `${fieldIdPrefix}-anniversary-note`;
  const monthLoadErrorTitleId = `${fieldIdPrefix}-month-load-error-title`;
  const monthLoadErrorDetailId = `${fieldIdPrefix}-month-load-error-detail`;
  const actionErrorTitleId = `${fieldIdPrefix}-action-error-title`;
  const actionErrorDetailId = `${fieldIdPrefix}-action-error-detail`;
  const {
    items,
    loading,
    error,
    refreshMonth,
    createAnniversary,
    updateAnniversary,
    deleteAnniversary,
    retryAnniversaryMemorySync,
  } = useCalendar(characterId);

  const today = useMemo(() => new Date(), []);
  const [year, setYear] = useState(today.getFullYear());
  const [month, setMonth] = useState(today.getMonth() + 1);
  const [selectedDate, setSelectedDate] = useState(
    toDateString(today.getFullYear(), today.getMonth() + 1, today.getDate()),
  );
  const [dialogOpen, setDialogOpen] = useState(false);
  const [pendingAction, setPendingAction] = useState<"save" | "delete" | null>(null);
  const [retryingMemoryId, setRetryingMemoryId] = useState<string | null>(null);
  const [memorySyncError, setMemorySyncError] = useState<string | null>(null);
  const [form, setForm] = useState<AnniversaryFormState>({
    title: "",
    date: toDateString(today.getFullYear(), today.getMonth() + 1, today.getDate()),
    note: "",
  });
  const [actionError, setActionError] = useState<CalendarActionErrorState | null>(null);
  const characterIdRef = useRef(characterId);
  const saveRequestSeqRef = useRef(0);
  const deleteRequestSeqRef = useRef(0);

  useEffect(() => {
    characterIdRef.current = characterId;
    saveRequestSeqRef.current += 1;
    deleteRequestSeqRef.current += 1;
    setPendingAction(null);
    setDialogOpen(false);
    setActionError(null);
    setMemorySyncError(null);
  }, [characterId]);

  const isCurrentCalendarRequest = useCallback((requestSeq: number, requestCharacterId: string, seqRef: { current: number }) => (
    seqRef.current === requestSeq && characterIdRef.current === requestCharacterId
  ), []);

  useEffect(() => {
    if (!characterId) return;
    void refreshMonth(year, month);
  }, [characterId, festivalsEnabled, month, refreshMonth, year]);

  const itemsByDay = useMemo(() => {
    const map = new Map<string, CalendarItem[]>();
    for (const item of items) {
      if (!festivalsEnabled && item.type === "festival") continue;
      const key = item.date;
      const list = map.get(key) ?? [];
      list.push(item);
      map.set(key, list);
    }
    return map;
  }, [items, festivalsEnabled]);

  const selectedItems = useMemo(() => itemsByDay.get(selectedDate) ?? [], [itemsByDay, selectedDate]);
  const visibleItemsCount = useMemo(() => Array.from(itemsByDay.values()).flat().length, [itemsByDay]);

  const monthDays = getDaysInMonth(year, month);
  const firstWeekday = getFirstDayOfWeek(year, month);
  const weekdays = t.raw("weekdays") as string[];

  const openCreateDialog = useCallback(() => {
    setActionError(null);
    setForm({ title: "", date: selectedDate, note: "" });
    setDialogOpen(true);
  }, [selectedDate]);

  const openEditDialog = useCallback((item: CalendarItem) => {
    if (!item.code.startsWith("anniversary:")) return;
    setActionError(null);
    setForm({
      id: item.code.replace("anniversary:", ""),
      title: item.title,
      date: item.date,
      note: item.note ?? "",
    });
    setDialogOpen(true);
  }, []);

  const handleSave = useCallback(async () => {
    if (!characterId || !form.title.trim()) return;
    const requestCharacterId = characterId;
    const requestSeq = saveRequestSeqRef.current + 1;
    const requestYear = year;
    const requestMonth = month;
    const requestForm = form;
    saveRequestSeqRef.current = requestSeq;
    setPendingAction("save");
    setActionError(null);
    try {
      if (requestForm.id) {
        await updateAnniversary(requestForm.id, {
          title: requestForm.title,
          date: requestForm.date,
          note: requestForm.note,
        });
      } else {
        await createAnniversary({
          title: requestForm.title,
          date: requestForm.date,
          note: requestForm.note,
        });
      }
      if (!isCurrentCalendarRequest(requestSeq, requestCharacterId, saveRequestSeqRef)) return;
      await refreshMonth(requestYear, requestMonth);
      if (!isCurrentCalendarRequest(requestSeq, requestCharacterId, saveRequestSeqRef)) return;
      setDialogOpen(false);
    } catch (error) {
      if (!isCurrentCalendarRequest(requestSeq, requestCharacterId, saveRequestSeqRef)) return;
      const title = tc("saveFailed");
      setActionError({
        title,
        message: resolveCalendarActionError(error, title),
      });
    } finally {
      if (isCurrentCalendarRequest(requestSeq, requestCharacterId, saveRequestSeqRef)) {
        setPendingAction(null);
      }
    }
  }, [characterId, createAnniversary, form, isCurrentCalendarRequest, month, refreshMonth, tc, updateAnniversary, year]);

  const handleDelete = useCallback(async () => {
    if (!characterId || !form.id) return;
    const requestCharacterId = characterId;
    const requestSeq = deleteRequestSeqRef.current + 1;
    const requestYear = year;
    const requestMonth = month;
    const requestAnniversaryId = form.id;
    deleteRequestSeqRef.current = requestSeq;
    setPendingAction("delete");
    setActionError(null);
    try {
      await deleteAnniversary(requestAnniversaryId);
      if (!isCurrentCalendarRequest(requestSeq, requestCharacterId, deleteRequestSeqRef)) return;
      await refreshMonth(requestYear, requestMonth);
      if (!isCurrentCalendarRequest(requestSeq, requestCharacterId, deleteRequestSeqRef)) return;
      setDialogOpen(false);
    } catch (error) {
      if (!isCurrentCalendarRequest(requestSeq, requestCharacterId, deleteRequestSeqRef)) return;
      const title = tc("deleteFailed");
      setActionError({
        title,
        message: resolveCalendarActionError(error, title),
      });
    } finally {
      if (isCurrentCalendarRequest(requestSeq, requestCharacterId, deleteRequestSeqRef)) {
        setPendingAction(null);
      }
    }
  }, [characterId, deleteAnniversary, form.id, isCurrentCalendarRequest, month, refreshMonth, tc, year]);

  const handleDialogOpenChange = useCallback((open: boolean) => {
    if (!open && pendingAction) return;
    if (!open) {
      setActionError(null);
    }
    setDialogOpen(open);
  }, [pendingAction]);

  const handleMemoryRetry = useCallback(async (item: CalendarItem) => {
    if (!characterId || !item.code.startsWith("anniversary:")) return;
    const anniversaryId = item.code.replace("anniversary:", "");
    setRetryingMemoryId(anniversaryId);
    setMemorySyncError(null);
    try {
      await retryAnniversaryMemorySync(anniversaryId);
      await refreshMonth(year, month);
    } catch (error) {
      const title = t("memorySyncRetryFailed");
      setMemorySyncError(resolveCalendarActionError(error, title));
    } finally {
      setRetryingMemoryId(null);
    }
  }, [characterId, month, refreshMonth, retryAnniversaryMemorySync, t, year]);

  const isPending = pendingAction !== null;
  const isSavePending = pendingAction === "save";
  const isDeletePending = pendingAction === "delete";
  const cancelLabel = tc("cancel");
  const saveLabel = isSavePending ? tc("saving") : tc("save");
  const deleteLabel = isDeletePending ? tc("deleting") : t("deleteAnniversary");

  const prevMonth = useCallback(() => {
    if (month === 1) {
      setYear((value) => value - 1);
      setMonth(12);
      return;
    }
    setMonth((value) => value - 1);
  }, [month]);

  const nextMonth = useCallback(() => {
    if (month === 12) {
      setYear((value) => value + 1);
      setMonth(1);
      return;
    }
    setMonth((value) => value + 1);
  }, [month]);

  if (!characterId) {
    return <div className="text-sm text-muted-foreground">{t("noCharacter")}</div>;
  }

  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1.2fr)_minmax(19rem,0.8fr)] lg:items-start">
      <section className="paper-panel paper-shell overflow-hidden rounded-[1.75rem] border-transparent bg-paper/84 p-5 shadow-none">
        <div className="paper-divider mb-4 flex flex-col gap-3 border-b border-paper-border/60 pb-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-[1rem] bg-gold-soft/80 text-primary">
              <CalendarDays className="size-5" />
            </div>
            <h2 className="text-base font-semibold text-foreground">{t("title")}</h2>
          </div>
          <Button onClick={openCreateDialog} size="sm" className="gap-1.5 self-start sm:self-auto">
            <Plus className="size-3.5" />
            {t("addAnniversary")}
          </Button>
        </div>

        <div className="mb-4 space-y-3">
          <div className="flex items-center justify-between">
            <Button
              variant="ghost"
              size="icon"
              onClick={prevMonth}
              className="h-9 w-9 rounded-full"
              aria-label={t("previousMonth")}
              title={t("previousMonth")}
            >
              <ChevronLeft className="size-4" />
            </Button>
            <h3 className="text-sm font-semibold tracking-[0.02em]">{t("yearMonth", { year, month })}</h3>
            <Button
              variant="ghost"
              size="icon"
              onClick={nextMonth}
              className="h-9 w-9 rounded-full"
              aria-label={t("nextMonth")}
              title={t("nextMonth")}
            >
              <ChevronRight className="size-4" />
            </Button>
          </div>
          <div className="paper-note flex flex-wrap items-center justify-between gap-2 rounded-[1.15rem] px-3 py-2 text-xs text-muted-foreground">
            <span className="paper-chip rounded-full px-2.5 py-1">{visibleItemsCount}</span>
            <span aria-busy={loading}>{loading ? t("loadingMonth") : selectedDate}</span>
          </div>
          {error ? (
            <div
              role="alert"
              aria-labelledby={monthLoadErrorTitleId}
              aria-describedby={monthLoadErrorDetailId}
              className="space-y-2 rounded-[1rem] border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
            >
              <p id={monthLoadErrorDetailId} className="font-medium">{error}</p>
              <p id={monthLoadErrorTitleId} className="text-muted-foreground">{t("itemsLoadFailed")}</p>
              <Button
                type="button"
                title={t("retryLoad")}
                variant="outline"
                size="sm"
                className="h-8 rounded-lg bg-background/80 text-xs"
                onClick={() => void refreshMonth(year, month)}
              >
                {t("retryLoad")}
              </Button>
            </div>
          ) : null}
          <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
            <span className="inline-flex items-center gap-2"><span className="size-2 rounded-full bg-primary/55" />{t("festival")}</span>
            <span className="inline-flex items-center gap-2"><span className="size-2 rounded-full bg-rose-400" />{t("anniversary")}</span>
          </div>
        </div>

        <div className="mb-3 grid grid-cols-7 gap-1 text-center text-[11px] font-medium tracking-[0.08em] text-muted-foreground/90">
          {weekdays.map((label) => (
            <div key={label} className="py-1">
              {label}
            </div>
          ))}
        </div>

        <div className="grid grid-cols-7 gap-1.5">
          {Array.from({ length: firstWeekday }).map((_, index) => (
            <div key={`empty-${index}`} className="h-12" />
          ))}
          {Array.from({ length: monthDays }).map((_, index) => {
            const day = index + 1;
            const date = toDateString(year, month, day);
            const dayItems = itemsByDay.get(date) ?? [];
            const hasFestival = dayItems.some((item) => item.type === "festival");
            const hasAnniversary = dayItems.some((item) => item.type === "anniversary");
            const selected = selectedDate === date;

            return (
              <button
                key={date}
                type="button"
                onClick={() => setSelectedDate(date)}
                aria-label={date}
                className={cn(
                  "relative h-12 rounded-[1rem] border border-transparent text-sm transition-colors",
                  selected
                    ? "bg-primary text-primary-foreground"
                    : "bg-paper-strong/50 text-foreground hover:bg-paper-muted/70",
                )}
              >
                {day}
                <span className="absolute bottom-1.5 left-1/2 flex -translate-x-1/2 items-center gap-1.5">
                  {hasFestival && <span className="size-1.5 rounded-full bg-primary/55" />}
                  {hasAnniversary && <span className="size-1.5 rounded-full bg-rose-400" />}
                </span>
              </button>
            );
          })}
        </div>

        {loading && <p role="status" aria-busy="true" className="mt-4 text-xs text-muted-foreground">{tc("loading")}</p>}
      </section>

      <div className="space-y-5">
        <section className="paper-note rounded-[1.75rem] p-5 shadow-none">
          <div className="paper-divider mb-4 border-b border-paper-border/60 pb-4">
            <h4 className="text-sm font-semibold tracking-[0.02em]">{selectedDate}</h4>
          </div>
          {memorySyncError ? <div role="alert" className="mb-3 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive">{memorySyncError}</div> : null}
          {selectedItems.length === 0 ? (
            <div className="flex flex-col items-center gap-3 py-8 text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-[1rem] bg-gold-soft/80 text-primary">
                <Sparkles className="size-5" />
              </div>
              <p className="text-sm leading-7 text-muted-foreground">{t("noItems")}</p>
            </div>
          ) : (
            <div className="space-y-3">
              {selectedItems.map((item) => {
                const isAnniversary = item.type === "anniversary";
                const content = (
                  <>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-medium">{item.title}</span>
                      <span className="paper-chip rounded-full px-2.5 py-1 text-[11px]">
                        {isAnniversary ? t("anniversary") : t("festival")}
                      </span>
                    </div>
                    {item.note ? <p className="mt-2 text-xs leading-6 text-muted-foreground">{item.note}</p> : null}
                  </>
                );

                if (!isAnniversary) {
                  return (
                    <article
                      key={item.code}
                      aria-label={item.title}
                      className="paper-note w-full rounded-[1.3rem] border-transparent px-4 py-3 text-left"
                    >
                      {content}
                    </article>
                  );
                }

                return (
                  <article key={item.code} className="paper-note w-full rounded-[1.3rem] border-transparent px-4 py-3">
                    <button type="button" className="w-full text-left" onClick={() => openEditDialog(item)}>{content}</button>
                    {item.memory_sync_status && item.memory_sync_status !== "completed" ? (
                      <div className={cn("mt-2 flex items-start gap-2 border-t border-border/60 pt-2 text-xs", item.memory_sync_status === "failed" ? "text-destructive" : "text-muted-foreground")}>
                        {item.memory_sync_status === "failed" ? <AlertTriangle className="mt-0.5 size-3.5 shrink-0" /> : <RefreshCw className="mt-0.5 size-3.5 shrink-0 animate-spin motion-reduce:animate-none" />}
                        <span className="min-w-0 flex-1 break-words">{item.memory_sync_error || t("memorySyncStatus", { status: item.memory_sync_status })}</span>
                        {item.memory_sync_status === "failed" ? (
                          <Button type="button" variant="outline" size="sm" className="h-7 shrink-0 px-2" disabled={retryingMemoryId === item.code.replace("anniversary:", "")} onClick={() => void handleMemoryRetry(item)}>
                            <RefreshCw className={cn("size-3", retryingMemoryId === item.code.replace("anniversary:", "") && "animate-spin motion-reduce:animate-none")} />
                            {t("retryMemorySync")}
                          </Button>
                        ) : null}
                      </div>
                    ) : null}
                  </article>
                );
              })}
            </div>
          )}
        </section>

        <section className="paper-panel rounded-[1.75rem] border-transparent bg-paper/80 p-5 shadow-none">
          <div className="flex items-center justify-between gap-4">
            <div>
              <h4 className="text-sm font-semibold">{t("showFestivals")}</h4>
            </div>
            <Switch
              checked={festivalsEnabled}
              onCheckedChange={onFestivalsEnabledChange}
              aria-label={t("showFestivals")}
            />
          </div>
        </section>
      </div>

      <Dialog open={dialogOpen} onOpenChange={handleDialogOpenChange}>
        <DialogContent showCloseButton={!isPending}>
          <DialogHeader>
            <DialogTitle>{form.id ? t("editAnniversary") : t("addAnniversary")}</DialogTitle>
            <DialogDescription>
              {form.id ? t("editAnniversaryDesc") : t("addAnniversaryDesc")}
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-3">
            {actionError ? (
              <div
                role="alert"
                aria-labelledby={actionErrorTitleId}
                aria-describedby={actionErrorDetailId}
                className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
              >
                <span id={actionErrorTitleId} className="sr-only">{actionError.title}</span>
                <p id={actionErrorDetailId}>{actionError.message}</p>
              </div>
            ) : null}
            <div className="space-y-2">
              <Label htmlFor={anniversaryTitleId}>{t("anniversaryTitle")}</Label>
              <Input
                id={anniversaryTitleId}
                value={form.title}
                onChange={(event) => setForm((prev) => ({ ...prev, title: event.target.value }))}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor={anniversaryDateId}>{t("anniversaryDate")}</Label>
              <Input
                id={anniversaryDateId}
                type="date"
                value={form.date}
                onChange={(event) => setForm((prev) => ({ ...prev, date: event.target.value }))}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor={anniversaryNoteId}>{t("anniversaryNote")}</Label>
              <Input
                id={anniversaryNoteId}
                value={form.note}
                onChange={(event) => setForm((prev) => ({ ...prev, note: event.target.value }))}
              />
            </div>
          </div>

          <DialogFooter className="gap-2 sm:justify-between">
            {form.id ? (
              <Button
                type="button"
                variant="destructive"
                onClick={() => void handleDelete()}
                disabled={isPending}
                aria-busy={isDeletePending}
                aria-label={deleteLabel}
                title={deleteLabel}
                className="gap-1"
              >
                <Trash2 className="size-3.5" />
                {deleteLabel}
              </Button>
            ) : (
              <div />
            )}
            <div className="flex gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => handleDialogOpenChange(false)}
                disabled={isPending}
                aria-label={cancelLabel}
                title={cancelLabel}
              >
                {cancelLabel}
              </Button>
              <Button
                type="button"
                onClick={() => void handleSave()}
                disabled={isPending || !form.title.trim()}
                aria-busy={isSavePending}
                aria-label={saveLabel}
                title={saveLabel}
              >
                {saveLabel}
              </Button>
            </div>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function getDaysInMonth(year: number, month: number): number {
  return new Date(year, month, 0).getDate();
}

function getFirstDayOfWeek(year: number, month: number): number {
  return new Date(year, month - 1, 1).getDay();
}

function toDateString(year: number, month: number, day: number): string {
  const m = String(month).padStart(2, "0");
  const d = String(day).padStart(2, "0");
  return `${year}-${m}-${d}`;
}
