"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { X, Settings2, MessageSquare, Upload, Brain, Eye, Sparkles, ChevronRight } from "lucide-react";
import { api } from "@/lib/api";
import { AvatarUploader } from "@/components/avatar-uploader";
import { PromptManagementDialog } from "@/components/prompt-management-dialog";
import { ConversationManagementCard } from "@/components/conversation-management-card";
import { ChatImportSection } from "@/components/chat-import-section";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Separator } from "@/components/ui/separator";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { type Character, type DiaryAutoRule, type MomentAutoRule } from "@/hooks/use-characters";
import { usePromptSchemes } from "@/hooks/use-prompt-schemes";
import {
  DEFAULT_DIARY_AUTO_RULE,
  normalizeDiaryAutoRule,
} from "@/lib/diary-auto-rule";
import {
  DEFAULT_MOMENT_AUTO_RULE,
  normalizeMomentAutoRule,
} from "@/lib/moment-auto-rule";

const AUTO_SAVE_DEBOUNCE_MS = 600;
const SUCCESS_MESSAGE_TIMEOUT_MS = 1500;

interface CharacterSettingsPanelProps {
  characterId: string;
  onClose: () => void;
  onSaved?: () => void;
}

export function CharacterSettingsPanel({
  characterId,
  onClose,
  onSaved,
}: CharacterSettingsPanelProps) {
  const t = useTranslations("chat");
  const tc = useTranslations("character");
  const tCommon = useTranslations("common");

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
  const [diaryEnabled, setDiaryEnabled] = useState(true);
  const [diaryAutoRule, setDiaryAutoRule] = useState<DiaryAutoRule>(
    DEFAULT_DIARY_AUTO_RULE
  );
  const [momentEnabled, setMomentEnabled] = useState(true);
  const [momentAutoRule, setMomentAutoRule] = useState<MomentAutoRule>(
    DEFAULT_MOMENT_AUTO_RULE
  );

  const autoSaveTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const successMsgTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const closeBtnRef = useRef<HTMLButtonElement>(null);

  // Dialog state for complex settings
  const [schemesDialogOpen, setSchemesDialogOpen] = useState(false);
  const [convMgmtDialogOpen, setConvMgmtDialogOpen] = useState(false);
  const [importDialogOpen, setImportDialogOpen] = useState(false);

  const { schemes: diarySchemes } = usePromptSchemes("diary");
  const { schemes: momentSchemes } = usePromptSchemes("moment");

  // ── Fetch character data ──────────────────────────────────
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
      setDiaryAutoRule(normalizeDiaryAutoRule(data.diary_auto_rule));
      setMomentEnabled(data.moment_enabled ?? true);
      setMomentAutoRule(normalizeMomentAutoRule(data.moment_auto_rule));
    } catch {
      setCharacter(null);
    } finally {
      setLoading(false);
    }
  }, [characterId]);

  useEffect(() => {
    fetchCharacter();
  }, [fetchCharacter]);

  // ── Focus close button on mount ───────────────────────────
  useEffect(() => {
    // Small delay to let the panel render
    const timer = setTimeout(() => {
      closeBtnRef.current?.focus();
    }, 100);
    return () => clearTimeout(timer);
  }, []);

  // ── Escape key handler ────────────────────────────────────
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Don't close if a Dialog is open (Dialog handles its own Escape)
      if (e.key === "Escape" && !schemesDialogOpen && !convMgmtDialogOpen && !importDialogOpen) {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose, schemesDialogOpen, convMgmtDialogOpen, importDialogOpen]);

  // ── Diary/Moment enabled with default scheme auto-select ──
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

  // ── Build diff body ───────────────────────────────────────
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
      JSON.stringify(diaryAutoRule) !==
      JSON.stringify(normalizeDiaryAutoRule(character.diary_auto_rule))
    ) {
      body.diary_auto_rule = diaryAutoRule;
    }
    if (
      JSON.stringify(momentAutoRule) !==
      JSON.stringify(normalizeMomentAutoRule(character.moment_auto_rule))
    ) {
      body.moment_auto_rule = momentAutoRule;
    }

    return body;
  }, [
    character, name, avatarUrl,
    memoryRecall, memoryWrite,
    memoryRecallVisibleInChat, memoryWriteVisibleInChat,
    chatSchemeId, diarySchemeId, momentSchemeId,
    diaryEnabled, diaryAutoRule, momentEnabled, momentAutoRule,
  ]);

  // ── Save handler (split memory toggles vs other fields) ───
  const handleSave = useCallback(async () => {
    if (!character || !name.trim()) return;
    const body = buildSaveBody();
    if (Object.keys(body).length === 0) return;

    setSaving(true);
    setSaveMsg(null);

    try {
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
      setSaveMsg({ type: "success", text: tc("saveSuccess") });
      onSaved?.();
    } catch {
      setSaveMsg({ type: "error", text: tc("saveFailed") });
    } finally {
      setSaving(false);
    }
  }, [character, name, buildSaveBody, characterId, tc, onSaved]);

  // ── Auto-save with 600ms debounce ─────────────────────────
  useEffect(() => {
    if (loading || !character || saving || !name.trim()) return;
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
  }, [loading, character, saving, name, buildSaveBody, handleSave]);

  // ── Success message auto-clear ────────────────────────────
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

  // ── Loading state ─────────────────────────────────────────
  if (loading) {
    return (
      <div className="flex flex-col gap-4 p-4">
        <div className="flex items-center justify-between">
          <Skeleton className="h-5 w-24" />
          <Skeleton className="h-8 w-8 rounded-full" />
        </div>
        <div className="flex justify-center">
          <Skeleton className="h-16 w-16 rounded-full" />
        </div>
        <Skeleton className="h-8 w-full" />
        <Separator />
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="flex items-center justify-between">
            <Skeleton className="h-4 w-32" />
            <Skeleton className="h-5 w-9 rounded-full" />
          </div>
        ))}
      </div>
    );
  }

  if (!character) {
    return (
      <div className="flex items-center justify-center p-8">
        <p className="text-sm text-muted-foreground">{tc("notFound")}</p>
      </div>
    );
  }

  return (
    <>
      <ScrollArea className="h-full">
        <div className="flex flex-col gap-4 p-4">
          {/* Header */}
          <div className="flex items-center justify-between">
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="paper-chip rounded-full px-2.5 py-1 text-[10px] font-medium">Profile atelier</span>
                <span className="paper-eyebrow text-[10px] font-medium">Character settings</span>
              </div>
              <h3 className="mt-1 truncate text-sm font-semibold">{t("characterSettings")}</h3>
            </div>
            <Button
              ref={closeBtnRef}
              variant="ghost"
              size="icon"
              onClick={onClose}
              aria-label={t("closeSettings")}
              className="h-7 w-7 shrink-0"
            >
              <X className="size-4" />
            </Button>
          </div>

          {/* Profile Section — Prominent with glow */}
          <div className="paper-note flex flex-col items-center gap-3 rounded-[1.75rem] px-4 py-4">
            <div className="avatar-glow rounded-full">
              <AvatarUploader
                currentAvatarUrl={avatarUrl}
                name={name}
                onAvatarChange={setAvatarUrl}
              />
            </div>
            <Input
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={100}
              className="text-center text-sm h-8 max-w-[200px]"
              placeholder={tCommon("name")}
            />
            {/* Save status indicator */}
            {(saving || saveMsg) && (
              <div className="flex items-center justify-center min-h-5">
                {saving && (
                  <span className="text-xs text-muted-foreground">{tCommon("saving")}</span>
                )}
                {!saving && saveMsg && (
                  <span
                    className={`text-xs transition-opacity ${
                      saveMsg.type === "success" ? "text-green-600" : "text-destructive"
                    }`}
                  >
                    {saveMsg.text}
                  </span>
                )}
              </div>
            )}
          </div>

          <Separator />

          {/* Prompt scheme */} 
          <div className="space-y-2">
            <div>
              <p className="paper-eyebrow text-[10px] font-medium">Prompt deck</p>
              <p className="mt-1 text-xs leading-5 text-muted-foreground">把聊天、日记与动态提示词放进同一叠卡片里管理。</p>
            </div>
            <AdvancedSettingRow
              icon={Settings2}
              label={tc("promptScheme")}
              onClick={() => setSchemesDialogOpen(true)}
            />
          </div>

          <Separator />

          {/* Memory Settings */}
          <div className="space-y-3 rounded-[1.5rem] border border-paper-border/60 bg-paper/55 px-3 py-3">
            <SectionHeader icon={Brain} label={tc("memorySettings")} />
            <SettingSwitch
              label={tc("memoryRecall")}
              description={tc("memoryRecallDesc")}
              checked={memoryRecall}
              onCheckedChange={setMemoryRecall}
            />
            <SettingSwitch
              label={tc("memoryWrite")}
              description={tc("memoryWriteDesc")}
              checked={memoryWrite}
              onCheckedChange={setMemoryWrite}
            />
          </div>

          <Separator />

          {/* Display Settings */}
          <div className="space-y-3 rounded-[1.5rem] border border-paper-border/60 bg-paper/50 px-3 py-3">
            <SectionHeader icon={Eye} label={t("displaySettings")} />
            <SettingSwitch
              label={tc("memoryRecallVisibleInChat")}
              checked={memoryRecallVisibleInChat}
              onCheckedChange={setMemoryRecallVisibleInChat}
            />
            <SettingSwitch
              label={tc("memoryWriteVisibleInChat")}
              checked={memoryWriteVisibleInChat}
              onCheckedChange={setMemoryWriteVisibleInChat}
            />
          </div>

          <Separator />

          {/* Feature Settings */}
          <div className="space-y-3 rounded-[1.5rem] border border-paper-border/60 bg-paper/50 px-3 py-3">
            <SectionHeader icon={Sparkles} label={tc("featureSettings")} />
            <SettingSwitch
              label={tc("diaryEnabled")}
              description={tc("diaryEnabledDesc")}
              checked={diaryEnabled}
              onCheckedChange={handleDiaryEnabledChange}
            />
            {diaryEnabled && (
              <div className="ml-1 space-y-2 rounded-lg border border-border/70 bg-muted/20 p-3">
                <div className="space-y-1">
                  <Label className="text-xs">{tc("diaryFixedTime")}</Label>
                  <Input
                    type="time"
                    value={diaryAutoRule.time}
                    onChange={(e) => setDiaryAutoRule({ time: e.target.value })}
                    className="h-8 text-xs"
                  />
                  <p className="text-xs text-muted-foreground">
                    {tc("diaryFixedTimeDesc")}
                  </p>
                </div>
              </div>
            )}
            <SettingSwitch
              label={tc("momentEnabled")}
              description={tc("momentEnabledDesc")}
              checked={momentEnabled}
              onCheckedChange={handleMomentEnabledChange}
            />
            {momentEnabled && (
              <div className="ml-1 space-y-3 rounded-lg border border-border/70 bg-muted/20 p-3">
                <div className="space-y-1">
                  <Label className="text-xs">{tc("momentAutoRuleMode")}</Label>
                  <select
                    value={momentAutoRule.mode}
                    onChange={(e) => updateMomentRuleMode(e.target.value as MomentAutoRule["mode"])}
                    className="h-8 w-full rounded-md border border-input bg-background px-2 text-xs"
                  >
                    <option value="fixed_time">{tc("momentAutoRuleFixedTime")}</option>
                    <option value="probability">{tc("momentAutoRuleProbability")}</option>
                    <option value="random_window">{tc("momentAutoRuleRandomWindow")}</option>
                  </select>
                </div>

                <div className="space-y-1">
                  <Label className="text-xs">{tc("momentDailyMaxPosts")}</Label>
                  <Input
                    type="number"
                    min={1}
                    max={5}
                    value={momentAutoRule.daily_max_posts}
                    onChange={(e) => updateMomentDailyMax(e.target.value)}
                    className="h-8 text-xs"
                  />
                </div>

                {momentAutoRule.mode === "fixed_time" && (
                  <div className="space-y-1">
                    <Label className="text-xs">{tc("momentFixedTime")}</Label>
                    <Input
                      type="time"
                      value={momentAutoRule.fixed_time.time}
                      onChange={(e) =>
                        setMomentAutoRule((prev) => ({
                          ...prev,
                          fixed_time: { ...prev.fixed_time, time: e.target.value },
                        }))
                      }
                      className="h-8 text-xs"
                    />
                  </div>
                )}

                {momentAutoRule.mode === "probability" && (
                  <div className="grid grid-cols-2 gap-2">
                    <div className="space-y-1">
                      <Label className="text-xs">{tc("momentProbabilityInterval")}</Label>
                      <Input
                        type="number"
                        min={1}
                        max={1440}
                        value={momentAutoRule.probability.interval_minutes}
                        onChange={(e) => updateProbabilityInterval(e.target.value)}
                        className="h-8 text-xs"
                      />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">{tc("momentProbabilityValue")}</Label>
                      <Input
                        type="number"
                        min={0}
                        max={1}
                        step="0.01"
                        value={momentAutoRule.probability.probability}
                        onChange={(e) => updateProbabilityValue(e.target.value)}
                        className="h-8 text-xs"
                      />
                    </div>
                  </div>
                )}

                {momentAutoRule.mode === "random_window" && (
                  <div className="space-y-2">
                    <div className="grid grid-cols-2 gap-2">
                      <div className="space-y-1">
                        <Label className="text-xs">{tc("momentRandomStart")}</Label>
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
                          className="h-8 text-xs"
                        />
                      </div>
                      <div className="space-y-1">
                        <Label className="text-xs">{tc("momentRandomEnd")}</Label>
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
                          className="h-8 text-xs"
                        />
                      </div>
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">{tc("momentRandomPostsPerDay")}</Label>
                      <Input
                        type="number"
                        min={1}
                        max={5}
                        value={momentAutoRule.random_window.posts_per_day}
                        onChange={(e) => updateRandomPostsPerDay(e.target.value)}
                        className="h-8 text-xs"
                      />
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>

          <Separator />

          {/* Bottom actions */} 
          <div className="space-y-2">
            <div>
              <p className="paper-eyebrow text-[10px] font-medium">Operations</p>
              <p className="mt-1 text-xs leading-5 text-muted-foreground">对话管理、导入记录等高风险操作继续独立陈列，避免混入基础字段。</p>
            </div>
            <AdvancedSettingRow
              icon={MessageSquare}
              label={t("conversationManagement")}
              onClick={() => setConvMgmtDialogOpen(true)}
            />
            <AdvancedSettingRow
              icon={Upload}
              label={t("chatImport")}
              onClick={() => setImportDialogOpen(true)}
            />
          </div>

        </div>
      </ScrollArea>

      {/* ── Prompt Management Dialog ─────────────────────── */}
      <PromptManagementDialog
        open={schemesDialogOpen}
        onOpenChange={setSchemesDialogOpen}
        chatSchemeId={chatSchemeId}
        diarySchemeId={diarySchemeId}
        momentSchemeId={momentSchemeId}
        onChatSchemeChange={setChatSchemeId}
        onDiarySchemeChange={setDiarySchemeId}
        onMomentSchemeChange={setMomentSchemeId}
        characterId={characterId}
      />

      {/* ── Conversation Management Dialog ────────────────── */}
      <Dialog open={convMgmtDialogOpen} onOpenChange={setConvMgmtDialogOpen}>
        <DialogContent className="sm:max-w-lg p-0 overflow-hidden [&>*]:min-w-0">
          <DialogHeader className="sr-only">
            <DialogTitle>{t("conversationManagement")}</DialogTitle>
            <DialogDescription>{t("conversationManagement")}</DialogDescription>
          </DialogHeader>
          <ConversationManagementCard
            characterId={characterId}
            characterName={name || character.name}
          />
        </DialogContent>
      </Dialog>

      {/* ── Chat Import Dialog ────────────────────────────── */}
      <Dialog open={importDialogOpen} onOpenChange={setImportDialogOpen}>
        <DialogContent className="sm:max-w-sm p-0 overflow-hidden [&>*]:min-w-0">
          <DialogHeader className="sr-only">
            <DialogTitle>{t("chatImport")}</DialogTitle>
            <DialogDescription>{t("chatImport")}</DialogDescription>
          </DialogHeader>
          <ChatImportSection characterId={characterId} />
        </DialogContent>
      </Dialog>
    </>
  );
}

// ── Section header with icon ─────────────────────────────────

function SectionHeader({ icon: Icon, label }: { icon: React.ComponentType<{ className?: string }>; label: string }) {
  return (
    <div className="flex items-center gap-2">
      <Icon className="size-3.5 text-primary" />
      <h4 className="text-xs font-medium text-muted-foreground uppercase tracking-wider">
        {label}
      </h4>
    </div>
  );
}

// ── Advanced setting row with chevron ────────────────────────

function AdvancedSettingRow({
  icon: Icon,
  label,
  onClick,
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2.5 text-sm transition-colors hover:bg-accent/50"
    >
      <Icon className="size-4 text-muted-foreground shrink-0" />
      <span className="flex-1 text-left">{label}</span>
      <ChevronRight className="size-4 text-muted-foreground shrink-0" />
    </button>
  );
}

// ── Reusable switch row ─────────────────────────────────────

function SettingSwitch({
  label,
  description,
  checked,
  onCheckedChange,
}: {
  label: string;
  description?: string;
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
}) {
  return (
    <div className="flex items-center justify-between gap-3">
      <div className="min-w-0 space-y-0.5">
        <Label className="text-xs">{label}</Label>
        {description && (
          <p className="text-[11px] text-muted-foreground leading-tight">{description}</p>
        )}
      </div>
      <Switch
        className="shrink-0"
        checked={checked}
        onCheckedChange={onCheckedChange}
      />
    </div>
  );
}
