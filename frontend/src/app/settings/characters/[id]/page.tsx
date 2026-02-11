"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { ArrowLeft, ExternalLink } from "lucide-react";
import Link from "next/link";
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
import { Switch } from "@/components/ui/switch";
import { Separator } from "@/components/ui/separator";
import { type Character } from "@/hooks/use-characters";

export default function CharacterEditPage() {
  const router = useRouter();
  const params = useParams();
  const t = useTranslations("character");
  const tc = useTranslations("common");
  const ts = useTranslations("settings");
  const characterId = params.id as string;

  const [character, setCharacter] = useState<Character | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Form state
  const [name, setName] = useState("");
  const [avatarUrl, setAvatarUrl] = useState<string | null>(null);
  const [memoryRecall, setMemoryRecall] = useState(true);
  const [memoryWrite, setMemoryWrite] = useState(true);
  const [memoryRecallVisibleInChat, setMemoryRecallVisibleInChat] = useState(true);
  const [memoryWriteVisibleInChat, setMemoryWriteVisibleInChat] = useState(true);
  const [chatSchemeId, setChatSchemeId] = useState<string | null>(null);
  const [diarySchemeId, setDiarySchemeId] = useState<string | null>(null);
  const [momentSchemeId, setMomentSchemeId] = useState<string | null>(null);
  const [authed, setAuthed] = useState(false);

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/auth/login");
      return;
    }
    setAuthed(true);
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
      setMemoryRecall(data.memory_recall_enabled);
      setMemoryWrite(data.memory_write_enabled);
      setMemoryRecallVisibleInChat(data.memory_recall_visible_in_chat ?? true);
      setMemoryWriteVisibleInChat(data.memory_write_visible_in_chat ?? true);
      setChatSchemeId(data.chat_scheme_id ?? null);
      setDiarySchemeId(data.diary_scheme_id ?? null);
      setMomentSchemeId(data.moment_scheme_id ?? null);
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
      if (memoryRecall !== character.memory_recall_enabled) body.memory_recall_enabled = memoryRecall;
      if (memoryWrite !== character.memory_write_enabled) body.memory_write_enabled = memoryWrite;
      if (memoryRecallVisibleInChat !== (character.memory_recall_visible_in_chat ?? true)) {
        body.memory_recall_visible_in_chat = memoryRecallVisibleInChat;
      }
      if (memoryWriteVisibleInChat !== (character.memory_write_visible_in_chat ?? true)) {
        body.memory_write_visible_in_chat = memoryWriteVisibleInChat;
      }
      if (chatSchemeId !== (character.chat_scheme_id ?? null)) body.chat_scheme_id = chatSchemeId;
      if (diarySchemeId !== (character.diary_scheme_id ?? null)) body.diary_scheme_id = diarySchemeId;
      if (momentSchemeId !== (character.moment_scheme_id ?? null)) body.moment_scheme_id = momentSchemeId;

      if (Object.keys(body).length === 0) {
        setSaveMsg({ type: "success", text: t("saveSuccess") });
        return;
      }

      // Handle memory toggles separately (different endpoint)
      const memoryChanged =
        body.memory_recall_enabled !== undefined ||
        body.memory_write_enabled !== undefined ||
        body.memory_recall_visible_in_chat !== undefined ||
        body.memory_write_visible_in_chat !== undefined;
      const otherFields = { ...body };
      delete otherFields.memory_recall_enabled;
      delete otherFields.memory_write_enabled;
      delete otherFields.memory_recall_visible_in_chat;
      delete otherFields.memory_write_visible_in_chat;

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
            memory_recall_visible_in_chat: memoryRecallVisibleInChat,
            memory_write_visible_in_chat: memoryWriteVisibleInChat,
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

  if (!authed) return null;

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
            <div className="flex items-center gap-1.5">
              <span className="text-sm text-muted-foreground">{ts("title")} /</span>
              <h1 className="text-xl font-bold">{t("editPage")}</h1>
            </div>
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
                      <Separator />
                      <div className="flex items-center justify-between">
                        <div className="space-y-0.5">
                          <Label>{t("memoryRecallVisibleInChat")}</Label>
                          <p className="text-xs text-muted-foreground">
                            {t("memoryRecallVisibleInChatDesc")}
                          </p>
                        </div>
                        <Switch
                          checked={memoryRecallVisibleInChat}
                          onCheckedChange={setMemoryRecallVisibleInChat}
                        />
                      </div>
                      <Separator />
                      <div className="flex items-center justify-between">
                        <div className="space-y-0.5">
                          <Label>{t("memoryWriteVisibleInChat")}</Label>
                          <p className="text-xs text-muted-foreground">
                            {t("memoryWriteVisibleInChatDesc")}
                          </p>
                        </div>
                        <Switch
                          checked={memoryWriteVisibleInChat}
                          onCheckedChange={setMemoryWriteVisibleInChat}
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
                          value={chatSchemeId}
                          onChange={setChatSchemeId}
                          label={t("chatScheme")}
                        />
                        {chatSchemeId && (
                          <>
                            <SchemeImpactWarning
                              schemeId={chatSchemeId}
                              currentCharacterId={characterId}
                            />
                            <EditSchemeLink schemeId={chatSchemeId} />
                          </>
                        )}
                      </div>

                      <Separator />

                      {/* Diary scheme */}
                      <div className="space-y-2">
                        <PromptSchemeSelector
                          scope="diary"
                          value={diarySchemeId}
                          onChange={setDiarySchemeId}
                          label={t("diaryScheme")}
                        />
                        {diarySchemeId && (
                          <>
                            <SchemeImpactWarning
                              schemeId={diarySchemeId}
                              currentCharacterId={characterId}
                            />
                            <EditSchemeLink schemeId={diarySchemeId} />
                          </>
                        )}
                      </div>

                      <Separator />

                      {/* Moment scheme */}
                      <div className="space-y-2">
                        <PromptSchemeSelector
                          scope="moment"
                          value={momentSchemeId}
                          onChange={setMomentSchemeId}
                          label={t("momentScheme")}
                        />
                        {momentSchemeId && (
                          <>
                            <SchemeImpactWarning
                              schemeId={momentSchemeId}
                              currentCharacterId={characterId}
                            />
                            <EditSchemeLink schemeId={momentSchemeId} />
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

function EditSchemeLink({ schemeId }: { schemeId: string }) {
  const t = useTranslations("character");
  return (
    <Link href={`/settings/prompts?schemeId=${schemeId}`}>
      <Button
        type="button"
        variant="ghost"
        size="sm"
        className="text-xs text-muted-foreground"
      >
        <ExternalLink className="size-3 mr-1" />
        {t("editScheme")}
      </Button>
    </Link>
  );
}
