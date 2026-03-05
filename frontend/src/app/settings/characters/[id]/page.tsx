"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { ArrowLeft, Trash2 } from "lucide-react";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { api } from "@/lib/api";
import { AppLayout } from "@/components/app-layout";
import { AvatarUploader } from "@/components/avatar-uploader";
import { PromptSchemeSelector } from "@/components/prompt-scheme-selector";
import { SchemeImpactWarning } from "@/components/scheme-impact-warning";
import { PromptManagementDialog } from "@/components/prompt-management-dialog";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Separator } from "@/components/ui/separator";
import { ChatImportSection } from "@/components/chat-import-section";
import { ConversationManagementCard } from "@/components/conversation-management-card";
import { ConfirmDeleteDialog } from "@/components/confirm-delete-dialog";
import { type Character } from "@/hooks/use-characters";
import type { MomentAutoRule } from "@/hooks/use-characters";
import { usePromptSchemes } from "@/hooks/use-prompt-schemes";
import {
  DEFAULT_MOMENT_AUTO_RULE,
  normalizeMomentAutoRule,
} from "@/lib/moment-auto-rule";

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
  const [promptDialogOpen, setPromptDialogOpen] = useState(false);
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
  const [momentAutoRule, setMomentAutoRule] = useState<MomentAutoRule>(
    DEFAULT_MOMENT_AUTO_RULE
  );
  const autoSaveTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const successMsgTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const authed = useAuthGuard();

  const { schemes: diarySchemes } = usePromptSchemes("diary");
  const { schemes: momentSchemes } = usePromptSchemes("moment");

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
      setMomentAutoRule(normalizeMomentAutoRule(data.moment_auto_rule));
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

  const updateMomentRuleMode = (mode: MomentAutoRule["mode"]) => {
    setMomentAutoRule((prev) => ({ ...prev, mode }));
  };

  const updateMomentDailyMax = (raw: string) => {
    const value = Number.parseInt(raw, 10);
    const dailyMax = Number.isNaN(value) ? 1 : Math.max(1, Math.min(value, 5));
    setMomentAutoRule((prev) => {
      const postsPerDay = Math.min(prev.random_window.posts_per_day, dailyMax);
      return {
        ...prev,
        daily_max_posts: dailyMax,
        random_window: { ...prev.random_window, posts_per_day: postsPerDay },
      };
    });
  };

  const updateProbabilityInterval = (raw: string) => {
    const value = Number.parseInt(raw, 10);
    const interval = Number.isNaN(value) ? 60 : Math.max(1, Math.min(value, 1440));
    setMomentAutoRule((prev) => ({
      ...prev,
      probability: { ...prev.probability, interval_minutes: interval },
    }));
  };

  const updateProbabilityValue = (raw: string) => {
    const value = Number.parseFloat(raw);
    const probability = Number.isNaN(value) ? 0.3 : Math.max(0, Math.min(value, 1));
    setMomentAutoRule((prev) => ({
      ...prev,
      probability: { ...prev.probability, probability },
    }));
  };

  const updateRandomPostsPerDay = (raw: string) => {
    const value = Number.parseInt(raw, 10);
    const posts = Number.isNaN(value) ? 1 : Math.max(1, Math.min(value, 5));
    setMomentAutoRule((prev) => ({
      ...prev,
      random_window: {
        ...prev.random_window,
        posts_per_day: Math.min(posts, prev.daily_max_posts),
      },
    }));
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
    if (
      JSON.stringify(momentAutoRule) !==
      JSON.stringify(normalizeMomentAutoRule(character.moment_auto_rule))
    ) {
      body.moment_auto_rule = momentAutoRule;
    }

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
    momentAutoRule,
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
                      <div className="flex items-center justify-between">
                        <CardTitle className="text-sm">{t("promptScheme")}</CardTitle>
                        <Button
                          variant="ghost"
                          size="sm"
                          className="text-xs text-muted-foreground"
                          onClick={() => setPromptDialogOpen(true)}
                        >
                          {t("editScheme")}
                        </Button>
                      </div>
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
                          <SchemeImpactWarning
                            schemeId={chatSchemeId}
                            currentCharacterId={characterId}
                          />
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
                          <SchemeImpactWarning
                            schemeId={diarySchemeId}
                            currentCharacterId={characterId}
                          />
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
                          <SchemeImpactWarning
                            schemeId={momentSchemeId}
                            currentCharacterId={characterId}
                          />
                        )}
                      </div>
                    </CardContent>
                  </Card>

                  <PromptManagementDialog
                    open={promptDialogOpen}
                    onOpenChange={setPromptDialogOpen}
                    chatSchemeId={chatSchemeId}
                    diarySchemeId={diarySchemeId}
                    momentSchemeId={momentSchemeId}
                    onChatSchemeChange={setChatSchemeId}
                    onDiarySchemeChange={setDiarySchemeId}
                    onMomentSchemeChange={setMomentSchemeId}
                    characterId={characterId}
                  />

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
                      {momentEnabled && (
                        <>
                          <Separator />
                          <div className="space-y-3 rounded-lg border border-border/70 bg-muted/20 p-3">
                            <div className="space-y-1">
                              <Label className="text-xs">{t("momentAutoRuleMode")}</Label>
                              <select
                                value={momentAutoRule.mode}
                                onChange={(e) =>
                                  updateMomentRuleMode(e.target.value as MomentAutoRule["mode"])
                                }
                                className="h-9 w-full rounded-md border border-input bg-background px-2 text-sm"
                              >
                                <option value="fixed_time">{t("momentAutoRuleFixedTime")}</option>
                                <option value="probability">{t("momentAutoRuleProbability")}</option>
                                <option value="random_window">{t("momentAutoRuleRandomWindow")}</option>
                              </select>
                            </div>

                            <div className="space-y-1">
                              <Label className="text-xs">{t("momentDailyMaxPosts")}</Label>
                              <Input
                                type="number"
                                min={1}
                                max={5}
                                value={momentAutoRule.daily_max_posts}
                                onChange={(e) => updateMomentDailyMax(e.target.value)}
                                className="h-9"
                              />
                            </div>

                            {momentAutoRule.mode === "fixed_time" && (
                              <div className="space-y-1">
                                <Label className="text-xs">{t("momentFixedTime")}</Label>
                                <Input
                                  type="time"
                                  value={momentAutoRule.fixed_time.time}
                                  onChange={(e) =>
                                    setMomentAutoRule((prev) => ({
                                      ...prev,
                                      fixed_time: {
                                        ...prev.fixed_time,
                                        time: e.target.value,
                                      },
                                    }))
                                  }
                                  className="h-9"
                                />
                              </div>
                            )}

                            {momentAutoRule.mode === "probability" && (
                              <div className="grid grid-cols-2 gap-2">
                                <div className="space-y-1">
                                  <Label className="text-xs">{t("momentProbabilityInterval")}</Label>
                                  <Input
                                    type="number"
                                    min={1}
                                    max={1440}
                                    value={momentAutoRule.probability.interval_minutes}
                                    onChange={(e) => updateProbabilityInterval(e.target.value)}
                                    className="h-9"
                                  />
                                </div>
                                <div className="space-y-1">
                                  <Label className="text-xs">{t("momentProbabilityValue")}</Label>
                                  <Input
                                    type="number"
                                    min={0}
                                    max={1}
                                    step="0.01"
                                    value={momentAutoRule.probability.probability}
                                    onChange={(e) => updateProbabilityValue(e.target.value)}
                                    className="h-9"
                                  />
                                </div>
                              </div>
                            )}

                            {momentAutoRule.mode === "random_window" && (
                              <div className="space-y-2">
                                <div className="grid grid-cols-2 gap-2">
                                  <div className="space-y-1">
                                    <Label className="text-xs">{t("momentRandomStart")}</Label>
                                    <Input
                                      type="time"
                                      value={momentAutoRule.random_window.start_time}
                                      onChange={(e) =>
                                        setMomentAutoRule((prev) => ({
                                          ...prev,
                                          random_window: {
                                            ...prev.random_window,
                                            start_time: e.target.value,
                                          },
                                        }))
                                      }
                                      className="h-9"
                                    />
                                  </div>
                                  <div className="space-y-1">
                                    <Label className="text-xs">{t("momentRandomEnd")}</Label>
                                    <Input
                                      type="time"
                                      value={momentAutoRule.random_window.end_time}
                                      onChange={(e) =>
                                        setMomentAutoRule((prev) => ({
                                          ...prev,
                                          random_window: {
                                            ...prev.random_window,
                                            end_time: e.target.value,
                                          },
                                        }))
                                      }
                                      className="h-9"
                                    />
                                  </div>
                                </div>
                                <div className="space-y-1">
                                  <Label className="text-xs">{t("momentRandomPostsPerDay")}</Label>
                                  <Input
                                    type="number"
                                    min={1}
                                    max={5}
                                    value={momentAutoRule.random_window.posts_per_day}
                                    onChange={(e) => updateRandomPostsPerDay(e.target.value)}
                                    className="h-9"
                                  />
                                </div>
                              </div>
                            )}
                          </div>
                        </>
                      )}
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
    </AppLayout>
  );
}
