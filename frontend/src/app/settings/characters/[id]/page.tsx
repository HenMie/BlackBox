"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { ArrowLeft, ExternalLink, Trash2 } from "lucide-react";
import Link from "next/link";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { api } from "@/lib/api";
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
import { ChatImportSection } from "@/components/chat-import-section";
import { ConversationManagementCard } from "@/components/conversation-management-card";
import { ConfirmDeleteDialog } from "@/components/confirm-delete-dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { type Character } from "@/hooks/use-characters";
import { usePromptSchemes } from "@/hooks/use-prompt-schemes";
import { useUserProfiles } from "@/hooks/use-user-profiles";

const SUCCESS_MESSAGE_TIMEOUT_MS = 1500;
const AUTO_SAVE_DEBOUNCE_MS = 600;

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
  const [deleting, setDeleting] = useState(false);
  const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false);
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
  const [diaryEnabled, setDiaryEnabled] = useState(true);
  const [momentEnabled, setMomentEnabled] = useState(true);
  const [userProfileId, setUserProfileId] = useState<string | null>(null);
  const autoSaveTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const successMsgTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const authed = useAuthGuard();

  const { schemes: diarySchemes } = usePromptSchemes("diary");
  const { schemes: momentSchemes } = usePromptSchemes("moment");
  const { profiles: userProfiles } = useUserProfiles();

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
      setDiaryEnabled(data.diary_enabled ?? true);
      setMomentEnabled(data.moment_enabled ?? true);
      setUserProfileId(data.user_profile_id ?? null);
    } catch {
      setCharacter(null);
    } finally {
      setLoading(false);
    }
  }, [characterId]);

  useEffect(() => {
    if (!authed) return;
    fetchCharacter();
  }, [authed, fetchCharacter]);

  const handleDiaryEnabledChange = (enabled: boolean) => {
    setDiaryEnabled(enabled);
    if (enabled && !diarySchemeId) {
      const defaultScheme = diarySchemes.find((s) => s.is_default);
      if (defaultScheme) {
        setDiarySchemeId(defaultScheme.id);
      } else if (diarySchemes.length > 0) {
        setDiarySchemeId(diarySchemes[0].id);
      }
    }
  };

  const handleMomentEnabledChange = (enabled: boolean) => {
    setMomentEnabled(enabled);
    if (enabled && !momentSchemeId) {
      const defaultScheme = momentSchemes.find((s) => s.is_default);
      if (defaultScheme) {
        setMomentSchemeId(defaultScheme.id);
      } else if (momentSchemes.length > 0) {
        setMomentSchemeId(momentSchemes[0].id);
      }
    }
  };

  const buildSaveBody = useCallback(() => {
    if (!character) return {} as Record<string, unknown>;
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
    if (diaryEnabled !== (character.diary_enabled ?? true)) body.diary_enabled = diaryEnabled;
    if (momentEnabled !== (character.moment_enabled ?? true)) body.moment_enabled = momentEnabled;
    if (userProfileId !== (character.user_profile_id ?? null)) body.user_profile_id = userProfileId;

    return body;
  }, [
    character,
    name,
    avatarUrl,
    memoryRecall,
    memoryWrite,
    memoryRecallVisibleInChat,
    memoryWriteVisibleInChat,
    chatSchemeId,
    diarySchemeId,
    momentSchemeId,
    diaryEnabled,
    momentEnabled,
    userProfileId,
  ]);

  const handleSave = useCallback(async () => {
    if (!character || !name.trim()) return;
    const body = buildSaveBody();
    if (Object.keys(body).length === 0) return;

    setSaving(true);
    setSaveMsg(null);

    try {
      // Handle memory toggles separately (different endpoint).
      const memoryBody: Record<string, unknown> = {};
      if (body.memory_recall_enabled !== undefined) {
        memoryBody.memory_recall_enabled = body.memory_recall_enabled;
      }
      if (body.memory_write_enabled !== undefined) {
        memoryBody.memory_write_enabled = body.memory_write_enabled;
      }
      if (body.memory_recall_visible_in_chat !== undefined) {
        memoryBody.memory_recall_visible_in_chat = body.memory_recall_visible_in_chat;
      }
      if (body.memory_write_visible_in_chat !== undefined) {
        memoryBody.memory_write_visible_in_chat = body.memory_write_visible_in_chat;
      }

      const memoryChanged = Object.keys(memoryBody).length > 0;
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
          body: JSON.stringify(memoryBody),
        });
      }

      setCharacter((prev) => (prev ? ({ ...prev, ...body } as Character) : prev));
      setSaveMsg({ type: "success", text: t("saveSuccess") });
    } catch {
      setSaveMsg({
        type: "error",
        text: t("saveFailed"),
      });
    } finally {
      setSaving(false);
    }
  }, [character, name, buildSaveBody, characterId, t]);

  useEffect(() => {
    if (!authed || loading || !character || saving || !name.trim()) return;
    const body = buildSaveBody();
    if (Object.keys(body).length === 0) return;

    if (autoSaveTimerRef.current) {
      clearTimeout(autoSaveTimerRef.current);
    }
    autoSaveTimerRef.current = setTimeout(() => {
      void handleSave();
    }, AUTO_SAVE_DEBOUNCE_MS);

    return () => {
      if (autoSaveTimerRef.current) {
        clearTimeout(autoSaveTimerRef.current);
        autoSaveTimerRef.current = null;
      }
    };
  }, [authed, loading, character, saving, name, buildSaveBody, handleSave]);

  useEffect(() => {
    if (saveMsg?.type !== "success") return;
    if (successMsgTimerRef.current) {
      clearTimeout(successMsgTimerRef.current);
    }
    successMsgTimerRef.current = setTimeout(() => {
      setSaveMsg((current) => (current?.type === "success" ? null : current));
      successMsgTimerRef.current = null;
    }, SUCCESS_MESSAGE_TIMEOUT_MS);

    return () => {
      if (successMsgTimerRef.current) {
        clearTimeout(successMsgTimerRef.current);
        successMsgTimerRef.current = null;
      }
    };
  }, [saveMsg]);

  const handleDelete = async () => {
    setDeleting(true);
    setSaveMsg(null);
    try {
      await api(`/v1/characters/${characterId}`, { method: "DELETE" });
      router.replace("/");
    } catch {
      setSaveMsg({ type: "error", text: t("deleteFailed") });
    } finally {
      setDeleting(false);
      setDeleteConfirmOpen(false);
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
          <div className="flex-1 min-h-0 overflow-y-auto pb-[calc(var(--bottom-nav-height)+env(safe-area-inset-bottom)+1rem)] md:pb-0">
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
                      name={name}
                      onAvatarChange={setAvatarUrl}
                    />
                  </div>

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
                          required
                        />
                        {chatSchemeId && (
                          <>
                            <SchemeImpactWarning
                              schemeId={chatSchemeId}
                              currentCharacterId={characterId}
                            />
                            <EditSchemeLink schemeId={chatSchemeId} characterId={characterId} />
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
                          required={diaryEnabled}
                        />
                        {diarySchemeId && (
                          <>
                            <SchemeImpactWarning
                              schemeId={diarySchemeId}
                              currentCharacterId={characterId}
                            />
                            <EditSchemeLink schemeId={diarySchemeId} characterId={characterId} />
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
                          required={momentEnabled}
                        />
                        {momentSchemeId && (
                          <>
                            <SchemeImpactWarning
                              schemeId={momentSchemeId}
                              currentCharacterId={characterId}
                            />
                            <EditSchemeLink schemeId={momentSchemeId} characterId={characterId} />
                          </>
                        )}
                      </div>
                    </CardContent>
                  </Card>

                  {/* Memory Settings */}
                  <Card>
                    <CardHeader className="pb-3">
                      <CardTitle className="text-sm">{t("memorySettings")}</CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-4">
                      <div className="flex items-center justify-between gap-4">
                        <div className="min-w-0 space-y-0.5">
                          <Label>{t("memoryRecall")}</Label>
                          <p className="text-xs text-muted-foreground">
                            {t("memoryRecallDesc")}
                          </p>
                        </div>
                        <Switch
                          className="shrink-0"
                          checked={memoryRecall}
                          onCheckedChange={setMemoryRecall}
                        />
                      </div>
                      <Separator />
                      <div className="flex items-center justify-between gap-4">
                        <div className="min-w-0 space-y-0.5">
                          <Label>{t("memoryWrite")}</Label>
                          <p className="text-xs text-muted-foreground">
                            {t("memoryWriteDesc")}
                          </p>
                        </div>
                        <Switch
                          className="shrink-0"
                          checked={memoryWrite}
                          onCheckedChange={setMemoryWrite}
                        />
                      </div>
                      <Separator />
                      <div className="flex items-center justify-between gap-4">
                        <div className="min-w-0 space-y-0.5">
                          <Label>{t("memoryRecallVisibleInChat")}</Label>
                          <p className="text-xs text-muted-foreground">
                            {t("memoryRecallVisibleInChatDesc")}
                          </p>
                        </div>
                        <Switch
                          className="shrink-0"
                          checked={memoryRecallVisibleInChat}
                          onCheckedChange={setMemoryRecallVisibleInChat}
                        />
                      </div>
                      <Separator />
                      <div className="flex items-center justify-between gap-4">
                        <div className="min-w-0 space-y-0.5">
                          <Label>{t("memoryWriteVisibleInChat")}</Label>
                          <p className="text-xs text-muted-foreground">
                            {t("memoryWriteVisibleInChatDesc")}
                          </p>
                        </div>
                        <Switch
                          className="shrink-0"
                          checked={memoryWriteVisibleInChat}
                          onCheckedChange={setMemoryWriteVisibleInChat}
                        />
                      </div>
                    </CardContent>
                  </Card>

                  {/* Feature Settings */}
                  <Card>
                    <CardHeader className="pb-3">
                      <CardTitle className="text-sm">{t("featureSettings")}</CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-4">
                      <div className="flex items-center justify-between gap-4">
                        <div className="min-w-0 space-y-0.5">
                          <Label>{t("diaryEnabled")}</Label>
                          <p className="text-xs text-muted-foreground">
                            {t("diaryEnabledDesc")}
                          </p>
                        </div>
                        <Switch
                          className="shrink-0"
                          checked={diaryEnabled}
                          onCheckedChange={handleDiaryEnabledChange}
                        />
                      </div>
                      <Separator />
                      <div className="flex items-center justify-between gap-4">
                        <div className="min-w-0 space-y-0.5">
                          <Label>{t("momentEnabled")}</Label>
                          <p className="text-xs text-muted-foreground">
                            {t("momentEnabledDesc")}
                          </p>
                        </div>
                        <Switch
                          className="shrink-0"
                          checked={momentEnabled}
                          onCheckedChange={handleMomentEnabledChange}
                        />
                      </div>
                    </CardContent>
                  </Card>

                  {/* Basic Info */}
                  <Card>
                    <CardHeader className="pb-3">
                      <CardTitle className="text-sm">{t("basicInfo")}</CardTitle>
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

                  {/* User Profile Binding */}
                  <Card>
                    <CardHeader className="pb-3">
                      <CardTitle className="text-sm">{t("userProfile")}</CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-2">
                      <p className="text-xs text-muted-foreground">{t("userProfileDesc")}</p>
                      <Select
                        value={userProfileId ?? "__none__"}
                        onValueChange={(v) => setUserProfileId(v === "__none__" ? null : v)}
                      >
                        <SelectTrigger>
                          <SelectValue placeholder={t("noProfileBinding")} />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="__none__">{t("noProfileBinding")}</SelectItem>
                          {userProfiles.map((p) => (
                            <SelectItem key={p.id} value={p.id}>
                              {p.name} ({p.username})
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </CardContent>
                  </Card>

                  {/* Conversation Management */}
                  <ConversationManagementCard
                    characterId={characterId}
                    characterName={name || character.name}
                  />

                  <div className="flex flex-col items-center gap-2 pb-4 min-h-6">
                    {saving && <p className="text-sm text-muted-foreground">{tc("loading")}</p>}
                    {!saving && saveMsg && (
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

                  {/* Chat Import */}
                  <ChatImportSection characterId={characterId} />

                  {/* Delete */}
                  <Separator />
                  <div className="flex flex-col items-center gap-2 pb-8">
                    <Button
                      variant="outline"
                      className="w-full max-w-xs text-destructive hover:text-destructive hover:bg-destructive/10 border-destructive/30"
                      onClick={() => setDeleteConfirmOpen(true)}
                      disabled={deleting}
                    >
                      <Trash2 className="size-4 mr-2" />
                      {t("deleteCharacter")}
                    </Button>
                  </div>

                  <ConfirmDeleteDialog
                    open={deleteConfirmOpen}
                    onOpenChange={setDeleteConfirmOpen}
                    name={character?.name ?? ""}
                    onConfirm={handleDelete}
                    loading={deleting}
                  />
                </>
              )}
            </div>
          </div>
        </div>
      </PageTransition>
    </AppLayout>
  );
}

function EditSchemeLink({
  schemeId,
  characterId,
}: {
  schemeId: string;
  characterId: string;
}) {
  const t = useTranslations("character");
  const from = encodeURIComponent(`/settings/characters/${characterId}`);
  return (
    <Link href={`/settings/prompts?schemeId=${schemeId}&from=${from}`}>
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
