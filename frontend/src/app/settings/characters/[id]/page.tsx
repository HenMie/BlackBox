"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { ArrowLeft, ChevronDown, ChevronUp } from "lucide-react";
import { isAuthenticated } from "@/lib/auth";
import { api, ApiError } from "@/lib/api";
import { AppLayout } from "@/components/app-layout";
import { PageTransition } from "@/components/motion";
import { AvatarUploader } from "@/components/avatar-uploader";
import { PromptSchemeSelector } from "@/components/prompt-scheme-selector";
import { SchemeImpactWarning } from "@/components/scheme-impact-warning";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Switch } from "@/components/ui/switch";
import { Separator } from "@/components/ui/separator";
import { type Character } from "@/hooks/use-characters";
import { useTemplate, type TemplateWithBlocks } from "@/hooks/use-prompts";
import PromptCanvas from "@/components/prompt-canvas";

export default function CharacterEditPage() {
  const router = useRouter();
  const params = useParams();
  const t = useTranslations("character");
  const tc = useTranslations("common");
  const characterId = params.id as string;

  const [character, setCharacter] = useState<Character | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Form state
  const [name, setName] = useState("");
  const [avatarUrl, setAvatarUrl] = useState<string | null>(null);
  const [persona, setPersona] = useState("");
  const [memoryRecall, setMemoryRecall] = useState(true);
  const [memoryWrite, setMemoryWrite] = useState(true);
  const [promptTemplateId, setPromptTemplateId] = useState<string | null>(null);
  const [diaryTemplateId, setDiaryTemplateId] = useState<string | null>(null);
  const [momentTemplateId, setMomentTemplateId] = useState<string | null>(null);

  // Expanded prompt canvases
  const [expandedCanvas, setExpandedCanvas] = useState<string | null>(null);

  // Template data for PromptCanvas
  const { template: chatTemplate, refresh: refreshChatTemplate } = useTemplate(
    expandedCanvas === "chat" ? promptTemplateId : null
  );
  const { template: diaryTemplate, refresh: refreshDiaryTemplate } = useTemplate(
    expandedCanvas === "diary" ? diaryTemplateId : null
  );
  const { template: momentTemplate, refresh: refreshMomentTemplate } = useTemplate(
    expandedCanvas === "moment" ? momentTemplateId : null
  );

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/auth/login");
      return;
    }
    fetchCharacter();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [characterId]);

  const fetchCharacter = useCallback(async () => {
    try {
      setLoading(true);
      const data = await api<Character>(`/v1/characters/${characterId}`);
      setCharacter(data);
      setName(data.name);
      setAvatarUrl(data.avatar_url);
      setPersona(data.persona || "");
      setMemoryRecall(data.memory_recall_enabled);
      setMemoryWrite(data.memory_write_enabled);
      setPromptTemplateId(data.prompt_template_id);
      setDiaryTemplateId(data.diary_template_id);
      setMomentTemplateId(data.moment_template_id);
    } catch {
      setCharacter(null);
    } finally {
      setLoading(false);
    }
  }, [characterId]);

  const handleSave = async () => {
    if (!character) return;
    setSaving(true);
    setSaveMsg(null);

    try {
      const body: Record<string, unknown> = {};

      if (name !== character.name) body.name = name;
      if (avatarUrl !== character.avatar_url) body.avatar_url = avatarUrl;
      if (persona !== (character.persona || "")) body.persona = persona || null;
      if (memoryRecall !== character.memory_recall_enabled) body.memory_recall_enabled = memoryRecall;
      if (memoryWrite !== character.memory_write_enabled) body.memory_write_enabled = memoryWrite;
      if (promptTemplateId !== character.prompt_template_id) body.prompt_template_id = promptTemplateId;
      if (diaryTemplateId !== character.diary_template_id) body.diary_template_id = diaryTemplateId;
      if (momentTemplateId !== character.moment_template_id) body.moment_template_id = momentTemplateId;

      if (Object.keys(body).length === 0) {
        setSaveMsg({ type: "success", text: t("saveSuccess") });
        return;
      }

      // Handle memory toggles separately (different endpoint)
      const memoryChanged =
        body.memory_recall_enabled !== undefined || body.memory_write_enabled !== undefined;
      const otherFields = { ...body };
      delete otherFields.memory_recall_enabled;
      delete otherFields.memory_write_enabled;

      if (Object.keys(otherFields).length > 0) {
        await api(`/v1/characters/${characterId}`, {
          method: "PATCH",
          body: JSON.stringify(otherFields),
        });
      }

      if (memoryChanged) {
        await api(`/v1/characters/${characterId}/memory-toggles`, {
          method: "PATCH",
          body: JSON.stringify({
            memory_recall_enabled: memoryRecall,
            memory_write_enabled: memoryWrite,
          }),
        });
      }

      await fetchCharacter();
      setSaveMsg({ type: "success", text: t("saveSuccess") });
    } catch (err) {
      setSaveMsg({
        type: "error",
        text: err instanceof ApiError ? err.message : t("saveFailed"),
      });
    } finally {
      setSaving(false);
    }
  };

  const toggleCanvas = (scope: string) => {
    setExpandedCanvas((prev) => (prev === scope ? null : scope));
  };

  if (!isAuthenticated()) return null;

  return (
    <AppLayout>
      <PageTransition>
        <div className="flex h-full flex-col">
          {/* Header */}
          <div className="flex items-center gap-3 border-b px-4 pt-4 pb-3 shrink-0">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => router.back()}
              className="shrink-0"
            >
              <ArrowLeft className="size-5" />
            </Button>
            <h1 className="text-xl font-bold">{t("editPage")}</h1>
          </div>

          {/* Content */}
          <div className="flex-1 overflow-y-auto">
            <div className="mx-auto max-w-2xl space-y-6 p-4 md:p-6">
              {loading ? (
                <p className="text-sm text-muted-foreground">{tc("loading")}</p>
              ) : !character ? (
                <p className="text-sm text-destructive">Character not found</p>
              ) : (
                <>
                  {/* Avatar */}
                  <div className="flex justify-center">
                    <AvatarUploader
                      currentAvatarUrl={avatarUrl}
                      characterName={name}
                      onAvatarChange={setAvatarUrl}
                    />
                  </div>

                  {/* Basic Info */}
                  <Card>
                    <CardHeader className="pb-3">
                      <CardTitle className="text-sm">{t("basicInfo") || tc("basicInfo") || "Basic Info"}</CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-4">
                      <div className="space-y-1">
                        <Label>{tc("name")}</Label>
                        <Input
                          value={name}
                          onChange={(e) => setName(e.target.value)}
                          maxLength={100}
                        />
                      </div>
                      <div className="space-y-1">
                        <Label>{t("persona") || "Persona"}</Label>
                        <Textarea
                          value={persona}
                          onChange={(e) => setPersona(e.target.value)}
                          rows={4}
                          placeholder={t("personaPlaceholder") || ""}
                        />
                      </div>
                    </CardContent>
                  </Card>

                  {/* Memory Settings */}
                  <Card>
                    <CardHeader className="pb-3">
                      <CardTitle className="text-sm">{t("memorySettings")}</CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-4">
                      <div className="flex items-center justify-between">
                        <div className="space-y-0.5">
                          <Label>{t("memoryRecall")}</Label>
                          <p className="text-xs text-muted-foreground">
                            {t("memoryRecallDesc")}
                          </p>
                        </div>
                        <Switch
                          checked={memoryRecall}
                          onCheckedChange={setMemoryRecall}
                        />
                      </div>
                      <Separator />
                      <div className="flex items-center justify-between">
                        <div className="space-y-0.5">
                          <Label>{t("memoryWrite")}</Label>
                          <p className="text-xs text-muted-foreground">
                            {t("memoryWriteDesc")}
                          </p>
                        </div>
                        <Switch
                          checked={memoryWrite}
                          onCheckedChange={setMemoryWrite}
                        />
                      </div>
                    </CardContent>
                  </Card>

                  {/* Prompt Schemes */}
                  <Card>
                    <CardHeader className="pb-3">
                      <CardTitle className="text-sm">{t("promptScheme")}</CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-5">
                      {/* Chat scheme */}
                      <div className="space-y-2">
                        <PromptSchemeSelector
                          scope="chat"
                          value={promptTemplateId}
                          onChange={setPromptTemplateId}
                          label={t("chatScheme")}
                        />
                        {promptTemplateId && (
                          <>
                            <SchemeImpactWarning
                              templateId={promptTemplateId}
                              currentCharacterId={characterId}
                            />
                            <CanvasToggle
                              expanded={expandedCanvas === "chat"}
                              onToggle={() => toggleCanvas("chat")}
                            />
                            {expandedCanvas === "chat" && chatTemplate && (
                              <PromptCanvas
                                template={chatTemplate}
                                onRefresh={refreshChatTemplate}
                              />
                            )}
                          </>
                        )}
                      </div>

                      <Separator />

                      {/* Diary scheme */}
                      <div className="space-y-2">
                        <PromptSchemeSelector
                          scope="diary"
                          value={diaryTemplateId}
                          onChange={setDiaryTemplateId}
                          label={t("diaryScheme")}
                        />
                        {diaryTemplateId && (
                          <>
                            <SchemeImpactWarning
                              templateId={diaryTemplateId}
                              currentCharacterId={characterId}
                            />
                            <CanvasToggle
                              expanded={expandedCanvas === "diary"}
                              onToggle={() => toggleCanvas("diary")}
                            />
                            {expandedCanvas === "diary" && diaryTemplate && (
                              <PromptCanvas
                                template={diaryTemplate}
                                onRefresh={refreshDiaryTemplate}
                              />
                            )}
                          </>
                        )}
                      </div>

                      <Separator />

                      {/* Moment scheme */}
                      <div className="space-y-2">
                        <PromptSchemeSelector
                          scope="moment"
                          value={momentTemplateId}
                          onChange={setMomentTemplateId}
                          label={t("momentScheme")}
                        />
                        {momentTemplateId && (
                          <>
                            <SchemeImpactWarning
                              templateId={momentTemplateId}
                              currentCharacterId={characterId}
                            />
                            <CanvasToggle
                              expanded={expandedCanvas === "moment"}
                              onToggle={() => toggleCanvas("moment")}
                            />
                            {expandedCanvas === "moment" && momentTemplate && (
                              <PromptCanvas
                                template={momentTemplate}
                                onRefresh={refreshMomentTemplate}
                              />
                            )}
                          </>
                        )}
                      </div>
                    </CardContent>
                  </Card>

                  {/* Save */}
                  <div className="flex flex-col items-center gap-2 pb-8">
                    <Button
                      onClick={handleSave}
                      disabled={saving || !name.trim()}
                      className="w-full max-w-xs"
                    >
                      {saving ? "..." : tc("save")}
                    </Button>
                    {saveMsg && (
                      <p
                        className={`text-sm ${
                          saveMsg.type === "success"
                            ? "text-green-600"
                            : "text-destructive"
                        }`}
                      >
                        {saveMsg.text}
                      </p>
                    )}
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      </PageTransition>
    </AppLayout>
  );
}

function CanvasToggle({
  expanded,
  onToggle,
}: {
  expanded: boolean;
  onToggle: () => void;
}) {
  const t = useTranslations("character");
  return (
    <Button
      type="button"
      variant="ghost"
      size="sm"
      onClick={onToggle}
      className="text-xs text-muted-foreground"
    >
      {expanded ? (
        <>
          <ChevronUp className="size-3 mr-1" />
          {t("collapseEditor") || "Collapse editor"}
        </>
      ) : (
        <>
          <ChevronDown className="size-3 mr-1" />
          {t("expandEditor") || "Edit blocks"}
        </>
      )}
    </Button>
  );
}
