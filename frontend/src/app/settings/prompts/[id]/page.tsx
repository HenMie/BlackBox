"use client";

import { useState, useEffect } from "react";
import { useParams, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { isAuthenticated } from "@/lib/auth";
import { AppLayout } from "@/components/app-layout";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Switch } from "@/components/ui/switch";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ArrowLeft, Copy, Users } from "lucide-react";
import {
  useTemplate,
  updateTemplate,
  duplicateTemplate,
  fetchBoundCharacters,
} from "@/hooks/use-prompts";
import PromptCanvas from "@/components/prompt-canvas";

const SCOPES = ["chat", "diary", "moment"] as const;

export default function PromptEditorPage() {
  const router = useRouter();
  const params = useParams();
  const templateId = params.id as string;
  const [authed, setAuthed] = useState(false);

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/auth/login");
    } else {
      setAuthed(true);
    }
  }, [router]);

  if (!authed) return null;

  return (
    <AppLayout>
      <div className="flex h-full flex-col">
        <div className="flex-1 overflow-y-auto">
          <TemplateEditorContent templateId={templateId} />
        </div>
      </div>
    </AppLayout>
  );
}

function TemplateEditorContent({ templateId }: { templateId: string }) {
  const router = useRouter();
  const { template, loading, refresh } = useTemplate(templateId);
  const [editingName, setEditingName] = useState(false);
  const [nameValue, setNameValue] = useState("");
  const [duplicating, setDuplicating] = useState(false);
  const [boundCharacters, setBoundCharacters] = useState<
    Array<{ id: string; name: string; avatar_url: string | null }>
  >([]);
  const t = useTranslations("prompts");
  const tc = useTranslations("common");
  const scopeLabels = t.raw("scopes") as Record<string, string>;

  // Load bound characters
  useEffect(() => {
    if (!templateId) return;
    let cancelled = false;
    fetchBoundCharacters(templateId)
      .then((chars) => {
        if (!cancelled) setBoundCharacters(chars);
      })
      .catch(() => {
        if (!cancelled) setBoundCharacters([]);
      });
    return () => {
      cancelled = true;
    };
  }, [templateId]);

  if (loading) {
    return (
      <div className="mx-auto max-w-6xl p-6">
        <Button variant="ghost" size="sm" onClick={() => router.push("/settings/prompts")}>
          <ArrowLeft className="size-4 mr-1" /> {tc("back")}
        </Button>
        <p className="text-sm text-muted-foreground mt-4">{tc("loading")}</p>
      </div>
    );
  }

  if (!template) {
    return (
      <div className="mx-auto max-w-6xl p-6">
        <Button variant="ghost" size="sm" onClick={() => router.push("/settings/prompts")}>
          <ArrowLeft className="size-4 mr-1" /> {tc("back")}
        </Button>
        <div className="text-center py-12 space-y-2">
          <p className="text-sm text-destructive">{t("templateNotFound")}</p>
          <p className="text-xs text-muted-foreground">{t("templateNotFoundDesc")}</p>
        </div>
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

  async function handleScopeChange(newScope: string) {
    if (!template) return;
    try {
      await updateTemplate(template.id, { scope: newScope });
      refresh();
    } catch {
      // ignore
    }
  }

  async function handleToggleActive() {
    if (!template) return;
    try {
      await updateTemplate(template.id, { is_active: !template.is_active });
      refresh();
    } catch {
      // ignore
    }
  }

  async function handleDuplicate() {
    if (!template) return;
    setDuplicating(true);
    try {
      const newTpl = await duplicateTemplate(template.id);
      router.push(`/settings/prompts/${newTpl.id}`);
    } catch {
      // ignore
    } finally {
      setDuplicating(false);
    }
  }

  return (
    <div className="mx-auto max-w-6xl p-6 space-y-4">
      {/* Header */}
      <div className="flex items-center gap-3 flex-wrap">
        <Button variant="ghost" size="sm" onClick={() => router.push("/settings/prompts")}>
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
            className="text-xl font-semibold cursor-pointer hover:text-primary transition-colors"
            onClick={() => {
              setNameValue(template.name);
              setEditingName(true);
            }}
          >
            {template.name}
          </h1>
        )}

        <Select value={template.scope} onValueChange={handleScopeChange}>
          <SelectTrigger className="h-7 w-auto text-xs">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {SCOPES.map((s) => (
              <SelectItem key={s} value={s}>
                {scopeLabels[s] ?? s}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <div className="flex items-center gap-1.5">
          <span className="text-xs text-muted-foreground">{tc("active")}</span>
          <Switch size="sm" checked={template.is_active} onCheckedChange={handleToggleActive} />
        </div>

        {template.bound_character_count > 0 && (
          <span className="flex items-center gap-1 text-xs text-muted-foreground">
            <Users className="size-3" />
            {template.bound_character_count}
          </span>
        )}

        <Button
          variant="outline"
          size="sm"
          onClick={handleDuplicate}
          disabled={duplicating}
          className="ml-auto"
        >
          <Copy className="size-3.5 mr-1" />
          {duplicating ? "..." : t("duplicate")}
        </Button>
      </div>

      {/* Main content: Canvas + Sidebar */}
      <div className="flex gap-6">
        {/* Left: PromptCanvas */}
        <div className="flex-1 min-w-0">
          <PromptCanvas template={template} onRefresh={refresh} />
        </div>

        {/* Right: Bound Characters Sidebar */}
        <div className="hidden lg:block w-64 shrink-0">
          <BoundCharactersSidebar characters={boundCharacters} />
        </div>
      </div>

      {/* Mobile: Bound Characters (below canvas) */}
      <div className="block lg:hidden">
        <BoundCharactersSidebar characters={boundCharacters} />
      </div>
    </div>
  );
}

function BoundCharactersSidebar({
  characters,
}: {
  characters: Array<{ id: string; name: string; avatar_url: string | null }>;
}) {
  const t = useTranslations("prompts");

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm flex items-center gap-1.5">
          <Users className="size-3.5" />
          {t("boundCharacters")}
        </CardTitle>
      </CardHeader>
      <CardContent>
        {characters.length === 0 ? (
          <p className="text-xs text-muted-foreground">{t("noBoundCharacters")}</p>
        ) : (
          <div className="space-y-2">
            {characters.map((c) => (
              <div key={c.id} className="flex items-center gap-2">
                <Avatar className="h-6 w-6">
                  <AvatarImage src={c.avatar_url ?? undefined} />
                  <AvatarFallback className="text-[10px]">
                    {c.name[0]?.toUpperCase()}
                  </AvatarFallback>
                </Avatar>
                <span className="text-sm truncate">{c.name}</span>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
