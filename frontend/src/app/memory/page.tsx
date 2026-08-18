"use client";

import { FormEvent, Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import {
  ArrowLeft,
  Brain,
  Database,
  FileText,
  History,
  Loader2,
  MessageCircleQuestion,
  Pencil,
  Play,
  RefreshCw,
  RotateCcw,
  Search,
  Trash2,
  UserRound,
  XCircle,
} from "lucide-react";

import { AppLayout } from "@/components/app-layout";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { useCharacters } from "@/hooks/use-characters";
import { useUserProfiles } from "@/hooks/use-user-profiles";
import { ApiError, api } from "@/lib/api";

type MemoryView = "memories" | "documents" | "mental-models" | "operations";
type JsonItem = Record<string, unknown>;

interface Overview {
  status: string;
  memory_enabled: boolean;
  counts: Record<string, number>;
}

function itemsFrom(payload: unknown, view: MemoryView): JsonItem[] {
  if (!payload || typeof payload !== "object") return [];
  const object = payload as Record<string, unknown>;
  const value = view === "operations" ? object.operations : object.items;
  return Array.isArray(value) ? value.filter((item): item is JsonItem => !!item && typeof item === "object") : [];
}

function textValue(item: JsonItem, ...keys: string[]): string {
  for (const key of keys) {
    const value = item[key];
    if (typeof value === "string" && value.trim()) return value;
  }
  return "";
}

function stringList(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
}

function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError || error instanceof Error) return error.message || fallback;
  return fallback;
}

function MemoryPageContent() {
  const authed = useAuthGuard();
  const router = useRouter();
  const searchParams = useSearchParams();
  const t = useTranslations("memoryWorkspace");
  const { characters } = useCharacters();
  const { profiles } = useUserProfiles();
  const [characterId, setCharacterId] = useState(searchParams.get("character") ?? "");
  const [profileId, setProfileId] = useState("all");
  const [view, setView] = useState<MemoryView>("memories");
  const [overview, setOverview] = useState<Overview | null>(null);
  const [items, setItems] = useState<JsonItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [queryMode, setQueryMode] = useState<"recall" | "reflect">("recall");
  const [queryResult, setQueryResult] = useState<JsonItem[]>([]);
  const [selected, setSelected] = useState<JsonItem | null>(null);
  const [detail, setDetail] = useState<unknown>(null);
  const [editText, setEditText] = useState("");
  const [editTags, setEditTags] = useState("");
  const [editModelName, setEditModelName] = useState("");
  const [editModelQuery, setEditModelQuery] = useState("");
  const [modelDialogOpen, setModelDialogOpen] = useState(false);
  const [modelName, setModelName] = useState("");
  const [modelQuery, setModelQuery] = useState("");

  useEffect(() => {
    if (!characterId && characters[0]) setCharacterId(characters[0].id);
  }, [characterId, characters]);

  const profileNames = useMemo(
    () => new Map(profiles.map((profile) => [profile.id, profile.username])),
    [profiles],
  );

  const sourceName = useCallback((item: JsonItem) => {
    const metadata = item.metadata && typeof item.metadata === "object" ? item.metadata as JsonItem : {};
    const direct = textValue(metadata, "profile_name", "user_profile_name", "source_identity");
    if (direct) return direct;
    const profileTag = stringList(item.tags).find((tag) => tag.startsWith("profile:"));
    if (!profileTag) return t("sharedSource");
    const id = profileTag.slice("profile:".length);
    return profileNames.get(id) ?? id;
  }, [profileNames, t]);

  const loadView = useCallback(async () => {
    if (!characterId) return;
    setLoading(true);
    setError("");
    setSelected(null);
    setDetail(null);
    try {
      const supportsProfileTags = view !== "operations";
      const profileQuery = profileId === "all" || !supportsProfileTags
        ? ""
        : `?tags=${encodeURIComponent(`profile:${profileId}`)}&tags_match=all_strict`;
      const nextOverview = await api<Overview>(`/v1/memory/${characterId}/overview`);
      setOverview(nextOverview);
      if (!nextOverview.memory_enabled) {
        setItems([]);
        return;
      }
      const payload = await api<unknown>(`/v1/memory/${characterId}/${view}${profileQuery}`);
      setItems(itemsFrom(payload, view));
    } catch (nextError) {
      setOverview(null);
      setItems([]);
      setError(errorMessage(nextError, t("loadFailed")));
    } finally {
      setLoading(false);
    }
  }, [characterId, profileId, t, view]);

  useEffect(() => {
    void loadView();
  }, [loadView]);

  const runQuery = async (event: FormEvent) => {
    event.preventDefault();
    if (!characterId || !query.trim()) return;
    setLoading(true);
    setError("");
    try {
      const result = await api<Record<string, unknown>>(`/v1/memory/${characterId}/query`, {
        method: "POST",
        body: JSON.stringify({
          mode: queryMode,
          query: query.trim(),
          ...(profileId === "all" ? {} : { profile_id: profileId }),
        }),
      });
      const values = Array.isArray(result.results)
        ? result.results.filter((item): item is JsonItem => !!item && typeof item === "object")
        : [{ id: "reflect-result", text: textValue(result as JsonItem, "text", "content", "response"), ...result }];
      setQueryResult(values);
    } catch (nextError) {
      setQueryResult([]);
      setError(errorMessage(nextError, t("queryFailed")));
    } finally {
      setLoading(false);
    }
  };

  const openDetail = async (item: JsonItem) => {
    const id = textValue(item, "id");
    setSelected(item);
    setEditText(textValue(item, "text", "content", "original_text"));
    setEditTags(stringList(item.tags).join(", "));
    setEditModelName(textValue(item, "name"));
    setEditModelQuery(textValue(item, "source_query"));
    setDetail(null);
    if (!id) return;
    try {
      setDetail(await api(`/v1/memory/${characterId}/${view}/${encodeURIComponent(id)}`));
    } catch (nextError) {
      setError(errorMessage(nextError, t("detailFailed")));
    }
  };

  const mutate = async (path: string, method: string, body?: unknown) => {
    setLoading(true);
    setError("");
    try {
      await api(path, { method, ...(body === undefined ? {} : { body: JSON.stringify(body) }) });
      await loadView();
    } catch (nextError) {
      setError(errorMessage(nextError, t("actionFailed")));
    } finally {
      setLoading(false);
    }
  };

  const selectedId = selected ? textValue(selected, "id") : "";
  const visibleItems = view === "memories" && queryResult.length ? queryResult : items;

  if (!authed) return null;

  return (
    <AppLayout>
      <div className="flex h-full min-h-0 flex-col bg-background" data-testid="memory-workspace">
        <header className="shrink-0 border-b border-border/70 bg-background/96 px-4 py-3 md:px-6">
          <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center gap-3">
            <Button variant="ghost" size="icon" onClick={() => router.push("/")} aria-label={t("back")} title={t("back")}>
              <ArrowLeft className="size-4" />
            </Button>
            <div className="min-w-0 flex-1">
              <h1 className="truncate text-lg font-semibold">{t("title")}</h1>
              <p className="truncate text-xs text-muted-foreground">{t("subtitle")}</p>
            </div>
            <Select value={characterId} onValueChange={setCharacterId}>
              <SelectTrigger className="w-[10rem] md:w-[13rem]" aria-label={t("character")}><SelectValue placeholder={t("character")} /></SelectTrigger>
              <SelectContent>{characters.map((character) => <SelectItem key={character.id} value={character.id}>{character.name}</SelectItem>)}</SelectContent>
            </Select>
            <Select value={profileId} onValueChange={setProfileId}>
              <SelectTrigger className="w-[10rem] md:w-[13rem]" aria-label={t("identity")}><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="all">{t("allIdentities")}</SelectItem>
                {profiles.map((profile) => <SelectItem key={profile.id} value={profile.id}>{profile.username}</SelectItem>)}
              </SelectContent>
            </Select>
            <Button variant="outline" size="icon" onClick={() => void loadView()} disabled={loading || !characterId} aria-label={t("refresh")} title={t("refresh")}>
              <RefreshCw className={loading ? "size-4 animate-spin" : "size-4"} />
            </Button>
          </div>
        </header>

        <main className="min-h-0 flex-1 overflow-hidden">
          <div className="mx-auto flex h-full w-full max-w-6xl flex-col px-4 py-4 md:px-6">
            {error ? <div role="alert" className="mb-3 flex items-start gap-2 rounded-md border border-destructive/30 bg-destructive/8 px-3 py-2 text-sm text-destructive"><XCircle className="mt-0.5 size-4 shrink-0" /><span>{error}</span></div> : null}
            {overview ? (
              <div className="mb-3 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <Badge variant={overview.status === "healthy" || overview.status === "ready" ? "secondary" : "destructive"}>{overview.status}</Badge>
                <span>{overview.memory_enabled ? t("enabled") : t("disabled")}</span>
                <span>{t("summary", { memories: overview.counts.memories ?? 0, documents: overview.counts.documents ?? 0, models: overview.counts.mental_models ?? 0 })}</span>
              </div>
            ) : null}

            <Tabs value={view} onValueChange={(value) => setView(value as MemoryView)} className="min-h-0 flex-1">
              <TabsList variant="line" className="max-w-full overflow-x-auto">
                <TabsTrigger value="memories"><Brain />{t("memories")}</TabsTrigger>
                <TabsTrigger value="documents"><FileText />{t("documents")}</TabsTrigger>
                <TabsTrigger value="mental-models"><UserRound />{t("mentalModels")}</TabsTrigger>
                <TabsTrigger value="operations"><Database />{t("operations")}</TabsTrigger>
              </TabsList>

              <TabsContent value="memories" className="flex min-h-0 flex-col gap-3 pt-3">
                <form onSubmit={runQuery} className="flex flex-wrap gap-2">
                  <Select value={queryMode} onValueChange={(value) => setQueryMode(value as "recall" | "reflect")}>
                    <SelectTrigger className="w-28"><SelectValue /></SelectTrigger>
                    <SelectContent><SelectItem value="recall">Recall</SelectItem><SelectItem value="reflect">Reflect</SelectItem></SelectContent>
                  </Select>
                  <div className="relative min-w-[14rem] flex-1"><Search className="pointer-events-none absolute left-3 top-2.5 size-4 text-muted-foreground" /><Input value={query} onChange={(event) => setQuery(event.target.value)} className="pl-9" placeholder={t("queryPlaceholder")} /></div>
                  <Button type="submit" disabled={loading || !query.trim()}><MessageCircleQuestion />{t("query")}</Button>
                  {queryResult.length ? <Button type="button" variant="ghost" onClick={() => setQueryResult([])}>{t("clearResults")}</Button> : null}
                </form>
                <ResourceList items={visibleItems} view={view} sourceName={sourceName} emptyText={t("noMemories")} onOpen={openDetail} />
              </TabsContent>

              <TabsContent value="documents" className="min-h-0 pt-3">
                <ResourceList items={items} view={view} sourceName={sourceName} emptyText={t("noDocuments")} onOpen={openDetail} />
              </TabsContent>

              <TabsContent value="mental-models" className="flex min-h-0 flex-col gap-3 pt-3">
                <div className="flex justify-end"><Button onClick={() => setModelDialogOpen(true)}><Brain />{t("newModel")}</Button></div>
                <ResourceList items={items} view={view} sourceName={sourceName} emptyText={t("noModels")} onOpen={openDetail} />
              </TabsContent>

              <TabsContent value="operations" className="min-h-0 pt-3">
                <ResourceList items={items} view={view} sourceName={sourceName} emptyText={t("noOperations")} onOpen={openDetail} />
              </TabsContent>
            </Tabs>
          </div>
        </main>
      </div>

      <Dialog open={selected !== null} onOpenChange={(open) => { if (!open) setSelected(null); }}>
        <DialogContent className="max-h-[85dvh] max-w-2xl overflow-hidden p-0">
          <DialogHeader className="border-b px-5 py-4">
            <DialogTitle>{selected ? textValue(selected, "name", "text", "id") || t("detail") : t("detail")}</DialogTitle>
            <DialogDescription>{selected ? sourceName(selected) : ""}</DialogDescription>
          </DialogHeader>
          <ScrollArea className="max-h-[65dvh] px-5 py-4">
            {view === "memories" ? <Textarea value={editText} onChange={(event) => setEditText(event.target.value)} className="min-h-32" aria-label={t("memoryText")} /> : null}
            {view === "mental-models" ? <div className="space-y-3"><div className="space-y-1"><Label htmlFor="edit-model-name">{t("modelName")}</Label><Input id="edit-model-name" value={editModelName} onChange={(event) => setEditModelName(event.target.value)} /></div><div className="space-y-1"><Label htmlFor="edit-model-query">{t("modelQuery")}</Label><Textarea id="edit-model-query" value={editModelQuery} onChange={(event) => setEditModelQuery(event.target.value)} /></div><div className="whitespace-pre-wrap text-sm leading-6">{selected ? textValue(selected, "content") : ""}</div></div> : null}
            {view === "documents" ? <div className="space-y-3"><div className="whitespace-pre-wrap text-sm leading-6">{detail && typeof detail === "object" ? textValue(detail as JsonItem, "original_text") : ""}</div><div className="space-y-1"><Label htmlFor="document-tags">{t("tags")}</Label><Input id="document-tags" value={editTags} onChange={(event) => setEditTags(event.target.value)} placeholder={t("tagsPlaceholder")} /></div></div> : null}
            {view === "operations" ? <OperationDetail summary={selected} value={detail} /> : null}
            {view !== "operations" && detail ? <JsonDetail value={detail} /> : null}
          </ScrollArea>
          {selectedId ? (
            <div className="flex flex-wrap justify-end gap-2 border-t px-5 py-3">
              {view === "memories" ? <><Button variant="outline" onClick={() => void mutate(`/v1/memory/${characterId}/memories/${encodeURIComponent(selectedId)}`, "PATCH", { text: editText })}><Pencil />{t("save")}</Button><Button variant="outline" onClick={async () => setDetail(await api(`/v1/memory/${characterId}/memories/${encodeURIComponent(selectedId)}/history`))}><History />{t("history")}</Button><Button variant="outline" onClick={() => void mutate(`/v1/memory/${characterId}/memories/${encodeURIComponent(selectedId)}/observations`, "DELETE")}><RotateCcw />{t("clearObservations")}</Button></> : null}
              {view === "documents" ? <><Button variant="outline" onClick={() => void mutate(`/v1/memory/${characterId}/documents/${encodeURIComponent(selectedId)}`, "PATCH", { tags: editTags.split(",").map((tag) => tag.trim()).filter(Boolean) })}><Pencil />{t("save")}</Button><Button variant="outline" onClick={async () => setDetail(await api(`/v1/memory/${characterId}/documents/${encodeURIComponent(selectedId)}/chunks`))}><FileText />{t("chunks")}</Button><Button variant="outline" onClick={() => void mutate(`/v1/memory/${characterId}/documents/${encodeURIComponent(selectedId)}/reprocess`, "POST")}><Play />{t("reprocess")}</Button></> : null}
              {view === "mental-models" ? <><Button variant="outline" onClick={() => void mutate(`/v1/memory/${characterId}/mental-models/${encodeURIComponent(selectedId)}`, "PATCH", { name: editModelName.trim(), source_query: editModelQuery.trim() })}><Pencil />{t("save")}</Button><Button variant="outline" onClick={async () => setDetail(await api(`/v1/memory/${characterId}/mental-models/${encodeURIComponent(selectedId)}/history`))}><History />{t("history")}</Button><Button variant="outline" onClick={() => void mutate(`/v1/memory/${characterId}/mental-models/${encodeURIComponent(selectedId)}/refresh`, "POST")}><RefreshCw />{t("refresh")}</Button><Button variant="outline" onClick={() => void mutate(`/v1/memory/${characterId}/mental-models/${encodeURIComponent(selectedId)}/clear`, "POST")}><RotateCcw />{t("clear")}</Button></> : null}
              {view === "operations" && selected && textValue(selected, "status") === "failed" ? <Button variant="outline" onClick={() => void mutate(`/v1/memory/${characterId}/operations/${encodeURIComponent(selectedId)}/retry`, "POST")}><RotateCcw />{t("retry")}</Button> : null}
              {view === "operations" && selected && textValue(selected, "status") === "pending" ? <Button variant="destructive" onClick={() => void mutate(`/v1/memory/${characterId}/operations/${encodeURIComponent(selectedId)}`, "DELETE")}><XCircle />{t("cancel")}</Button> : null}
              {view === "documents" || view === "mental-models" ? <Button variant="destructive" onClick={() => void mutate(`/v1/memory/${characterId}/${view}/${encodeURIComponent(selectedId)}`, "DELETE")}><Trash2 />{t("delete")}</Button> : null}
            </div>
          ) : null}
        </DialogContent>
      </Dialog>

      <Dialog open={modelDialogOpen} onOpenChange={setModelDialogOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>{t("newModel")}</DialogTitle><DialogDescription>{t("newModelDesc")}</DialogDescription></DialogHeader>
          <div className="space-y-3"><div className="space-y-1"><Label htmlFor="model-name">{t("modelName")}</Label><Input id="model-name" value={modelName} onChange={(event) => setModelName(event.target.value)} /></div><div className="space-y-1"><Label htmlFor="model-query">{t("modelQuery")}</Label><Textarea id="model-query" value={modelQuery} onChange={(event) => setModelQuery(event.target.value)} /></div></div>
          <div className="flex justify-end"><Button disabled={!modelName.trim() || !modelQuery.trim()} onClick={async () => { await mutate(`/v1/memory/${characterId}/mental-models`, "POST", { name: modelName.trim(), source_query: modelQuery.trim(), tags: profileId === "all" ? [] : [`profile:${profileId}`] }); setModelDialogOpen(false); setModelName(""); setModelQuery(""); }}><Brain />{t("create")}</Button></div>
        </DialogContent>
      </Dialog>
    </AppLayout>
  );
}

function ResourceList({ items, view, sourceName, emptyText, onOpen }: { items: JsonItem[]; view: MemoryView; sourceName: (item: JsonItem) => string; emptyText: string; onOpen: (item: JsonItem) => void }) {
  if (!items.length) return <div className="flex min-h-56 items-center justify-center text-sm text-muted-foreground">{emptyText}</div>;
  return <ScrollArea className="min-h-0 flex-1"><div className="divide-y divide-border/70 border-y">{items.map((item, index) => {
    const title = textValue(item, "text", "name", "task_type", "operation_type", "id") || `#${index + 1}`;
    const status = textValue(item, "status", "type");
    const timestamp = textValue(item, "updated_at", "created_at", "mentioned_at", "date");
    return <button type="button" key={textValue(item, "id") || String(index)} onClick={() => void onOpen(item)} className="flex w-full min-w-0 items-start gap-3 px-2 py-3 text-left transition-colors hover:bg-muted/45 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"><div className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-md bg-muted">{view === "memories" ? <Brain className="size-4" /> : view === "documents" ? <FileText className="size-4" /> : view === "mental-models" ? <UserRound className="size-4" /> : <Database className="size-4" />}</div><div className="min-w-0 flex-1"><p className="line-clamp-2 text-sm font-medium leading-5">{title}</p><div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground"><span>{sourceName(item)}</span>{status ? <Badge variant={status === "failed" ? "destructive" : "outline"}>{status}</Badge> : null}{timestamp ? <span>{new Date(timestamp).toLocaleString()}</span> : null}</div></div></button>;
  })}</div></ScrollArea>;
}

function OperationDetail({ summary, value }: { summary: unknown; value: unknown }) {
  const summaryItem = summary && typeof summary === "object" ? summary as JsonItem : {};
  const detailItem = value && typeof value === "object" ? value as JsonItem : {};
  if (!Object.keys(summaryItem).length && !Object.keys(detailItem).length) return null;
  const item = { ...summaryItem, ...detailItem };
  return <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm"><dt className="text-muted-foreground">Status</dt><dd>{textValue(item, "status")}</dd><dt className="text-muted-foreground">Type</dt><dd>{textValue(item, "task_type", "operation_type")}</dd><dt className="text-muted-foreground">Document</dt><dd className="break-all">{textValue(item, "document_id") || "-"}</dd><dt className="text-muted-foreground">Error</dt><dd className="whitespace-pre-wrap text-destructive">{textValue(item, "error_message", "error") || "-"}</dd></dl>;
}

function JsonDetail({ value }: { value: unknown }) {
  return <pre className="mt-4 overflow-x-auto whitespace-pre-wrap border-t pt-4 text-xs leading-5 text-muted-foreground">{JSON.stringify(value, null, 2)}</pre>;
}

export default function MemoryPage() {
  return <Suspense fallback={<div className="flex h-dvh items-center justify-center"><Loader2 className="size-5 animate-spin" /></div>}><MemoryPageContent /></Suspense>;
}
