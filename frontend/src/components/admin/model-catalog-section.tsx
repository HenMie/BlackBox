"use client";

import { useEffect, useState } from "react";
import { Database, Loader2, Plus, RefreshCw, Search } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { createAdminModelPreset } from "@/hooks/use-admin-model-presets";
import { updateAdminSystemSettings, type AdminSystemSettings } from "@/hooks/use-admin";
import { useAdminModelCatalog, type ModelCatalogModel } from "@/hooks/use-admin-model-catalog";
import { api } from "@/lib/api";

export function ModelCatalogSection({ onPresetCreated }: { onPresetCreated: () => void | Promise<void> }) {
  const { status, models, loading, error, refresh, syncNow } = useAdminModelCatalog();
  const [query, setQuery] = useState("");
  const [syncing, setSyncing] = useState(false);
  const [selected, setSelected] = useState<ModelCatalogModel | null>(null);
  const [name, setName] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [creating, setCreating] = useState(false);
  const [intervalHours, setIntervalHours] = useState("24");
  const [savingInterval, setSavingInterval] = useState(false);

  useEffect(() => {
    void api<AdminSystemSettings>("/v1/admin/system-settings")
      .then((settings) => setIntervalHours(String(settings.model_catalog_sync_interval_hours)))
      .catch((cause) => toast.error(cause instanceof Error ? cause.message : "同步周期加载失败"));
  }, []);

  async function sync() {
    setSyncing(true);
    try { await syncNow(); } catch (cause) { toast.error(cause instanceof Error ? cause.message : "目录同步失败"); } finally { setSyncing(false); }
  }

  async function createPreset() {
    if (!selected || !name.trim() || !apiKey.trim()) return;
    setCreating(true);
    try {
      await createAdminModelPreset({
        name: name.trim(),
        provider: selected.provider_id,
        api_key: apiKey.trim(),
        model_name: selected.model_id,
        catalog_provider_id: selected.provider_id,
        catalog_model_id: selected.model_id,
        preset_type: "text",
      });
      setSelected(null);
      setName("");
      setApiKey("");
      await onPresetCreated();
    } catch (cause) {
      toast.error(cause instanceof Error ? cause.message : "创建模型方案失败");
    } finally {
      setCreating(false);
    }
  }

  async function saveInterval() {
    const value = Number(intervalHours);
    if (!Number.isInteger(value) || value < 0) return;
    setSavingInterval(true);
    try { await updateAdminSystemSettings({ model_catalog_sync_interval_hours: value }); }
    catch (cause) { toast.error(cause instanceof Error ? cause.message : "同步周期保存失败"); }
    finally { setSavingInterval(false); }
  }

  return (
    <section className="space-y-3 border-y border-paper-border/25 py-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex items-center gap-2"><Database className="size-4 text-primary" aria-hidden="true" /><h2 className="text-sm font-semibold">models.dev 模型目录</h2>{status ? <Badge variant="outline">{status.status}</Badge> : null}</div>
          <p className="text-xs text-muted-foreground">{status ? `${status.provider_count} 个提供方 · ${status.model_count} 个模型 · ${status.source_hash?.slice(0, 12) ?? "尚无哈希"}` : "正在读取目录状态"}</p>
          {status?.last_success_at ? <p className="text-xs text-muted-foreground">最近成功：{new Date(status.last_success_at).toLocaleString()}</p> : null}
          {status?.error ? <p className="max-w-3xl break-words text-xs text-destructive" role="alert">{status.error}</p> : null}
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <div className="space-y-1"><Label htmlFor="catalog-sync-interval" className="text-xs text-muted-foreground">周期同步（小时，0 为关闭）</Label><Input id="catalog-sync-interval" type="number" min={0} className="h-8 w-36" value={intervalHours} onChange={(event) => setIntervalHours(event.target.value)} /></div>
          <Button variant="outline" size="sm" onClick={() => void saveInterval()} disabled={savingInterval}>{savingInterval ? <Loader2 className="size-3.5 animate-spin" /> : null}保存周期</Button>
          <Button variant="outline" size="sm" onClick={() => void sync()} disabled={syncing}>{syncing ? <Loader2 className="size-3.5 animate-spin" /> : <RefreshCw className="size-3.5" />}立即同步</Button>
        </div>
      </div>
      <form className="flex gap-2" onSubmit={(event) => { event.preventDefault(); void refresh(query); }}>
        <div className="relative flex-1"><Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" /><Input value={query} onChange={(event) => setQuery(event.target.value)} className="pl-9" placeholder="搜索模型 ID 或名称" aria-label="搜索模型目录" /></div>
        <Button variant="outline" type="submit">搜索</Button>
      </form>
      {error ? <p className="text-sm text-destructive" role="alert">{error}</p> : null}
      <div className="max-h-80 divide-y divide-paper-border/20 overflow-y-auto rounded-md border border-paper-border/25">
        {loading ? <p className="p-4 text-sm text-muted-foreground">加载目录中...</p> : models.map((model) => (
          <div key={`${model.provider_id}:${model.model_id}`} className="flex items-center justify-between gap-3 px-3 py-2.5">
            <div className="min-w-0"><p className="truncate text-sm font-medium">{model.name}</p><p className="truncate text-xs text-muted-foreground">{model.provider_name} · {model.model_id}{model.max_output_tokens ? ` · 输出 ${model.max_output_tokens}` : ""}</p></div>
            <Button variant="ghost" size="sm" onClick={() => { setSelected(model); setName(model.name); }}><Plus className="size-3.5" />创建方案</Button>
          </div>
        ))}
      </div>
      <Dialog open={selected !== null} onOpenChange={(open) => { if (!open && !creating) setSelected(null); }}>
        <DialogContent>
          <DialogHeader><DialogTitle>从目录创建模型方案</DialogTitle></DialogHeader>
          <p className="text-sm text-muted-foreground">{selected?.provider_name} · {selected?.model_id}</p>
          <div className="space-y-3"><div className="space-y-1.5"><Label htmlFor="catalog-preset-name">方案名称</Label><Input id="catalog-preset-name" value={name} onChange={(event) => setName(event.target.value)} /></div><div className="space-y-1.5"><Label htmlFor="catalog-api-key">API 密钥</Label><Input id="catalog-api-key" type="password" value={apiKey} onChange={(event) => setApiKey(event.target.value)} /></div></div>
          <DialogFooter><Button variant="outline" onClick={() => setSelected(null)} disabled={creating}>取消</Button><Button onClick={() => void createPreset()} disabled={creating || !name.trim() || !apiKey.trim()}>{creating ? <Loader2 className="size-4 animate-spin" /> : <Plus className="size-4" />}创建</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
}
