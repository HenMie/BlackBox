"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { isAuthenticated } from "@/lib/auth";
import { AppLayout } from "@/components/app-layout";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Switch } from "@/components/ui/switch";
import { Plus, Trash2, ArrowLeft, Users } from "lucide-react";
import { ApiError } from "@/lib/api";
import {
  useTemplates,
  useTemplate,
  createTemplate,
  updateTemplate,
  deleteTemplate,
  type PromptTemplate,
} from "@/hooks/use-prompts";
import PromptCanvas from "@/components/prompt-canvas";

const SCOPES = ["chat", "diary", "moment"] as const;

export default function PromptsPage() {
  const router = useRouter();
  const [selectedId, setSelectedId] = useState<string | null>(null);

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/auth/login");
    }
  }, [router]);

  if (!isAuthenticated()) return null;

  return (
    <AppLayout>
      <div className="flex h-full flex-col">
        <div className="flex-1 overflow-y-auto">
          {selectedId ? (
            <TemplateEditor templateId={selectedId} onBack={() => setSelectedId(null)} />
          ) : (
            <TemplateList onSelect={setSelectedId} />
          )}
        </div>
      </div>
    </AppLayout>
  );
}

// --- Template List ---

function TemplateList({ onSelect }: { onSelect: (id: string) => void }) {
  const { templates, loading, refresh } = useTemplates();
  const [showCreate, setShowCreate] = useState(false);
  const t = useTranslations("prompts");
  const tc = useTranslations("common");

  return (
    <div className="mx-auto max-w-2xl space-y-6 p-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold">{t("title")}</h1>
          <p className="text-sm text-muted-foreground">
            {t("description")}
          </p>
        </div>
        <Dialog open={showCreate} onOpenChange={setShowCreate}>
          <DialogTrigger asChild>
            <Button>
              <Plus className="size-4 mr-1" /> {t("newTemplate")}
            </Button>
          </DialogTrigger>
          <DialogContent>
            <CreateTemplateForm
              onCreated={(tpl) => {
                setShowCreate(false);
                refresh();
                onSelect(tpl.id);
              }}
            />
          </DialogContent>
        </Dialog>
      </div>

      {loading && <p className="text-sm text-muted-foreground">{tc("loading")}</p>}

      {!loading && templates.length === 0 && (
        <p className="text-sm text-muted-foreground text-center py-12">
          {t("noTemplates")}
        </p>
      )}

      <div className="space-y-2">
        {templates.map((tpl) => (
          <TemplateRow
            key={tpl.id}
            template={tpl}
            onClick={() => onSelect(tpl.id)}
            onRefresh={refresh}
          />
        ))}
      </div>
    </div>
  );
}

function TemplateRow({
  template,
  onClick,
  onRefresh,
}: {
  template: PromptTemplate;
  onClick: () => void;
  onRefresh: () => void;
}) {
  const [deleting, setDeleting] = useState(false);
  const t = useTranslations("prompts");
  const tc = useTranslations("common");
  const scopeLabels = t.raw("scopes") as Record<string, string>;

  async function handleDelete(e: React.MouseEvent) {
    e.stopPropagation();
    if (!confirm(t("deleteConfirm", { name: template.name }))) return;
    setDeleting(true);
    try {
      await deleteTemplate(template.id);
      onRefresh();
    } catch {
      // ignore
    } finally {
      setDeleting(false);
    }
  }

  async function handleToggleActive(e: React.MouseEvent) {
    e.stopPropagation();
    try {
      await updateTemplate(template.id, { is_active: !template.is_active });
      onRefresh();
    } catch {
      // ignore
    }
  }

  return (
    <Card className="cursor-pointer hover:border-primary/50 transition-colors" onClick={onClick}>
      <CardContent className="flex items-center justify-between py-3 px-4">
        <div className="flex items-center gap-3">
          <span className="font-medium text-sm">{template.name}</span>
          <Badge variant="outline" className="text-xs">
            {scopeLabels[template.scope] ?? template.scope}
          </Badge>
          {template.is_active && (
            <Badge variant="secondary" className="text-xs">{tc("active")}</Badge>
          )}
          {template.bound_character_count > 0 && (
            <span className="flex items-center gap-1 text-xs text-muted-foreground">
              <Users className="size-3" />
              {template.bound_character_count}
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1.5" onClick={handleToggleActive}>
            <span className="text-xs text-muted-foreground">{tc("active")}</span>
            <Switch size="sm" checked={template.is_active} />
          </div>
          <Button
            variant="ghost"
            size="sm"
            className="text-destructive"
            onClick={handleDelete}
            disabled={deleting}
          >
            <Trash2 className="size-3.5" />
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

// --- Create Template Form ---

function CreateTemplateForm({
  onCreated,
}: {
  onCreated: (tpl: PromptTemplate) => void;
}) {
  const [name, setName] = useState("");
  const [scope, setScope] = useState("chat");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const t = useTranslations("prompts");
  const tc = useTranslations("common");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    setError("");
    setSaving(true);
    try {
      const tpl = await createTemplate({ name: name.trim(), scope });
      onCreated(tpl);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("failedToCreate"));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <DialogHeader>
        <DialogTitle>{t("newPromptTemplate")}</DialogTitle>
      </DialogHeader>
      <div className="space-y-4 py-4">
        <div className="space-y-2">
          <Label>{t("templateName")}</Label>
          <Input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder={t("templateNamePlaceholder")}
          />
        </div>
        <div className="space-y-2">
          <Label>{t("scope")}</Label>
          <Select value={scope} onValueChange={setScope}>
            <SelectTrigger>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {SCOPES.map((s) => (
                <SelectItem key={s} value={s}>
                  {t(`scopes.${s}`)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        {error && <p className="text-xs text-destructive">{error}</p>}
      </div>
      <DialogFooter>
        <Button type="submit" disabled={saving || !name.trim()}>
          {saving ? tc("creating") : tc("create")}
        </Button>
      </DialogFooter>
    </form>
  );
}

// --- Template Editor (Canvas) ---

function TemplateEditor({
  templateId,
  onBack,
}: {
  templateId: string;
  onBack: () => void;
}) {
  const { template, loading, refresh } = useTemplate(templateId);
  const [editingName, setEditingName] = useState(false);
  const [nameValue, setNameValue] = useState("");
  const t = useTranslations("prompts");
  const tc = useTranslations("common");
  const scopeLabels = t.raw("scopes") as Record<string, string>;

  if (loading || !template) {
    return (
      <div className="mx-auto max-w-5xl p-6">
        <Button variant="ghost" size="sm" onClick={onBack}>
          <ArrowLeft className="size-4 mr-1" /> {tc("back")}
        </Button>
        <p className="text-sm text-muted-foreground mt-4">{tc("loading")}</p>
      </div>
    );
  }

  async function handleNameSave() {
    if (!nameValue.trim() || !template) return;
    try {
      await updateTemplate(template.id, { name: nameValue.trim() });
      refresh();
    } catch {
      // ignore
    }
    setEditingName(false);
  }

  return (
    <div className="mx-auto max-w-5xl space-y-4 p-6">
      <div className="flex items-center gap-3">
        <Button variant="ghost" size="sm" onClick={onBack}>
          <ArrowLeft className="size-4 mr-1" /> {tc("back")}
        </Button>
        {editingName ? (
          <div className="flex items-center gap-2">
            <Input
              className="h-8 w-64"
              value={nameValue}
              onChange={(e) => setNameValue(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleNameSave()}
              autoFocus
            />
            <Button size="sm" onClick={handleNameSave}>{tc("save")}</Button>
            <Button size="sm" variant="ghost" onClick={() => setEditingName(false)}>{tc("cancel")}</Button>
          </div>
        ) : (
          <h1
            className="text-xl font-semibold cursor-pointer hover:text-primary"
            onClick={() => {
              setNameValue(template.name);
              setEditingName(true);
            }}
          >
            {template.name}
          </h1>
        )}
        <Badge variant="outline">{scopeLabels[template.scope] ?? template.scope}</Badge>
        {template.is_active && <Badge variant="secondary">{tc("active")}</Badge>}
        {template.bound_character_count > 0 && (
          <span className="flex items-center gap-1 text-xs text-muted-foreground">
            <Users className="size-3" />
            {template.bound_character_count}
          </span>
        )}
      </div>

      <PromptCanvas template={template} onRefresh={refresh} />
    </div>
  );
}
