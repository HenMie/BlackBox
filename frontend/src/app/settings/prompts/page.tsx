"use client";

import { Suspense, useState, useEffect, useRef, useCallback } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { AnimatePresence, motion } from "framer-motion";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { api } from "@/lib/api";
import { AppLayout } from "@/components/app-layout";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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
} from "@/components/ui/dialog";
import { ArrowLeft, FileText } from "lucide-react";
import {
  safeFromHref,
  resolvePromptBackAction,
} from "./navigation-utils";
import {
  useTemplates,
  useTemplate,
  createTemplate,
  updateTemplate,
  deleteTemplate,
  duplicateTemplate,
  fetchBoundCharacters,
  type PromptTemplate,
} from "@/hooks/use-prompts";
import { PromptSidebar } from "@/components/prompts/prompt-sidebar";
import { EditorHeader } from "@/components/prompts/editor-header";
import PromptCanvas, {
  type PromptCanvasRef,
} from "@/components/prompts/prompt-canvas";

const SCOPES = ["chat", "diary", "moment"] as const;

function BackLink() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const href = safeFromHref(searchParams.get("from"));

  const handleBack = useCallback(() => {
    const action = resolvePromptBackAction(
      typeof window !== "undefined" ? window.history.length : 0,
    );

    if (action === "back") {
      router.back();
      return;
    }

    router.replace(href);
  }, [router, href]);

  return (
    <Button variant="ghost" size="icon" className="h-8 w-8" onClick={handleBack}>
      <ArrowLeft className="h-4 w-4" />
    </Button>
  );
}

export default function PromptsPage() {
  const t = useTranslations("prompts");
  const ts = useTranslations("settings");
  const authed = useAuthGuard();

  if (!authed) return null;

  return (
    <AppLayout>
      <div className="flex h-full flex-col">
        <div className="border-b px-4 pt-4 pb-3 shrink-0 flex items-center gap-3">
          <Suspense fallback={<div className="h-8 w-8" />}>
            <BackLink />
          </Suspense>

          <div className="flex items-center gap-1.5">
            <span className="text-sm text-muted-foreground">{ts("title")} /</span>
            <h1 className="text-xl font-bold">{t("title")}</h1>
          </div>
        </div>
        <div className="flex-1 min-h-0">
          <Suspense fallback={<PromptsContentFallback />}>
            <PromptsContent />
          </Suspense>
        </div>
      </div>
    </AppLayout>
  );
}

function PromptsContentFallback() {
  return <div className="h-full" aria-hidden="true" />;
}

// --- Master-Detail Layout ---

function PromptsContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const selectedId = searchParams.get("id");
  const schemeId = searchParams.get("schemeId");
  const t = useTranslations("prompts");
  const te = useTranslations("prompts.editor");

  // Data
  const {
    templates,
    loading: templatesLoading,
    refresh: refreshTemplates,
  } = useTemplates();
  const { template, refresh: refreshTemplate } = useTemplate(selectedId);
  const [boundCharacters, setBoundCharacters] = useState<
    Array<{ id: string; name: string; avatar_url: string | null }>
  >([]);
  const [showCreate, setShowCreate] = useState(false);

  const from = searchParams.get("from");

  const buildUrl = useCallback(
    (params?: Record<string, string>) => {
      const sp = new URLSearchParams();
      if (params) {
        for (const [k, v] of Object.entries(params)) sp.set(k, v);
      }
      if (from) sp.set("from", from);
      const qs = sp.toString();
      return qs ? `/settings/prompts?${qs}` : "/settings/prompts";
    },
    [from],
  );

  useEffect(() => {
    if (selectedId || !schemeId) return;
    let cancelled = false;

    api<{ template_id: string | null }>(`/v1/prompt-schemes/${schemeId}`)
      .then((scheme) => {
        if (cancelled) return;
        if (scheme.template_id) {
          router.replace(buildUrl({ id: scheme.template_id }));
        } else {
          router.replace(buildUrl());
        }
      })
      .catch(() => {
        if (!cancelled) {
          router.replace(buildUrl());
        }
      });

    return () => {
      cancelled = true;
    };
  }, [selectedId, schemeId, buildUrl, router]);

  // Canvas ref for flush
  const canvasRef = useRef<PromptCanvasRef>(null);

  // Load bound characters when selectedId changes
  useEffect(() => {
    if (!selectedId) {
      return;
    }
    let cancelled = false;
    fetchBoundCharacters(selectedId)
      .then((chars) => {
        if (!cancelled) setBoundCharacters(chars);
      })
      .catch(() => {
        if (!cancelled) setBoundCharacters([]);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  // --- Sidebar callbacks ---
  function handleSelect(id: string) {
    canvasRef.current?.flushPendingSaves();
    router.replace(buildUrl({ id }));
  }

  async function handleDelete(id: string) {
    const tpl = templates.find((tpl) => tpl.id === id);
    if (tpl?.is_default) return;
    if (
      !confirm(
        t("deleteConfirm", {
          name: tpl?.name ?? "",
        })
      )
    )
      return;
    try {
      await deleteTemplate(id);
      refreshTemplates();
      if (selectedId === id) {
        router.replace(buildUrl());
      }
    } catch {
      // ignore
    }
  }

  async function handleDuplicate(id: string) {
    try {
      const newTpl = await duplicateTemplate(id);
      refreshTemplates();
      router.replace(buildUrl({ id: newTpl.id }));
    } catch {
      // ignore
    }
  }

  // --- EditorHeader callbacks ---
  async function handleNameChange(name: string) {
    if (!selectedId) return;
    if (template?.is_default) return;
    try {
      await updateTemplate(selectedId, { name });
      refreshTemplate();
      refreshTemplates();
    } catch {
      // ignore
    }
  }

  async function handleScopeChange(scope: string) {
    if (!selectedId) return;
    if (template?.is_default) return;
    try {
      await updateTemplate(selectedId, { scope });
      refreshTemplate();
      refreshTemplates();
    } catch {
      // ignore
    }
  }

  async function handleEditorDuplicate() {
    if (!selectedId) return;
    await handleDuplicate(selectedId);
  }

  async function handleTemplateUpdate(fields: Record<string, unknown>) {
    if (!selectedId) return;
    try {
      await updateTemplate(selectedId, fields as Parameters<typeof updateTemplate>[1]);
      refreshTemplate();
      refreshTemplates();
    } catch {
      // ignore
    }
  }

  return (
    <div className="flex h-full">
      {/* Sidebar */}
      <PromptSidebar
        templates={templates}
        selectedId={selectedId}
        onSelect={handleSelect}
        onCreate={() => setShowCreate(true)}
        onDelete={handleDelete}
        onDuplicate={handleDuplicate}
        loading={templatesLoading}
      />

      {/* Main editor area */}
      <div className="flex-1 flex flex-col min-w-0 h-full overflow-y-auto">
        {!selectedId || !template ? (
          // Empty state
          <div className="flex-1 flex items-center justify-center">
            <div className="text-center space-y-2">
              <div className="rounded-full bg-muted p-4 mx-auto w-fit">
                <FileText className="size-8 text-muted-foreground" />
              </div>
              <p className="text-sm font-medium">
                {te("selectTemplate")}
              </p>
              <p className="text-xs text-muted-foreground">
                {te("selectTemplateDesc")}
              </p>
            </div>
          </div>
        ) : (
          <AnimatePresence mode="wait">
            <motion.div
              key={selectedId}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.15 }}
              className="flex-1 p-4 md:p-6 space-y-4"
            >
              <EditorHeader
                template={template}
                boundCharacters={boundCharacters}
                readOnly={template.is_default}
                onNameChange={handleNameChange}
                onScopeChange={handleScopeChange}
                onDuplicate={handleEditorDuplicate}
                onTemplateUpdate={handleTemplateUpdate}
              />
              <PromptCanvas
                ref={canvasRef}
                template={template}
                readOnly={template.is_default}
                onRefresh={() => {
                  refreshTemplate();
                  refreshTemplates();
                }}
              />
            </motion.div>
          </AnimatePresence>
        )}
      </div>

      {/* Create Template Dialog */}
      <Dialog open={showCreate} onOpenChange={setShowCreate}>
        <DialogContent>
          <CreateTemplateForm
            onCreated={(tpl) => {
              setShowCreate(false);
              refreshTemplates();
              router.replace(buildUrl({ id: tpl.id }));
            }}
          />
        </DialogContent>
      </Dialog>
    </div>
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
    } catch {
      setError(t("failedToCreate"));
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
