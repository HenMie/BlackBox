"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { X, Settings2, MessageSquare, Upload, Brain, Eye, Sparkles, ChevronRight } from "lucide-react";
import { ApiError, api } from "@/lib/api";
import { AvatarUploader } from "@/components/avatar-uploader";
import { PromptManagementDialog } from "@/components/prompt-management-dialog";
import { ConversationManagementCard } from "@/components/conversation-management-card";
import { ChatImportSection } from "@/components/chat-import-section";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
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

function resolveCharacterSettingsErrorMessage(error: unknown, fallback: string) {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message;
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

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
  const loadFailedText = tc("loadFailed");
  const retryLoadText = tc("retryLoad");
  const notFoundText = tc("notFound");
  const saveFailedText = tc("saveFailed");
  const saveSuccessText = tc("saveSuccess");
  const fieldIdPrefix = useId();
  const diaryFixedTimeId = `${fieldIdPrefix}-diary-fixed-time`;
  const diaryFixedTimeDescriptionId = `${diaryFixedTimeId}-description`;
  const momentAutoRuleModeId = `${fieldIdPrefix}-moment-auto-rule-mode`;
  const momentDailyMaxPostsId = `${fieldIdPrefix}-moment-daily-max-posts`;
  const momentFixedTimeId = `${fieldIdPrefix}-moment-fixed-time`;
  const momentProbabilityIntervalId = `${fieldIdPrefix}-moment-probability-interval`;
  const momentProbabilityValueId = `${fieldIdPrefix}-moment-probability-value`;
  const momentRandomStartId = `${fieldIdPrefix}-moment-random-start`;
  const momentRandomEndId = `${fieldIdPrefix}-moment-random-end`;
  const momentRandomPostsPerDayId = `${fieldIdPrefix}-moment-random-posts-per-day`;

  const [character, setCharacter] = useState<Character | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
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
  const characterIdRef = useRef(characterId);
  const loadRequestSeqRef = useRef(0);
  const saveRequestSeqRef = useRef(0);
  const closeBtnRef = useRef<HTMLButtonElement>(null);
  characterIdRef.current = characterId;

  // Dialog state for complex settings
  const [schemesDialogOpen, setSchemesDialogOpen] = useState(false);
  const [convMgmtDialogOpen, setConvMgmtDialogOpen] = useState(false);
  const [conversationManagementBusy, setConversationManagementBusy] = useState(false);
  const [importDialogOpen, setImportDialogOpen] = useState(false);
  const [chatImporting, setChatImporting] = useState(false);

  const { schemes: diarySchemes } = usePromptSchemes("diary");
  const { schemes: momentSchemes } = usePromptSchemes("moment");

  // ── Fetch character data ──────────────────────────────────
  const fetchCharacter = useCallback(async () => {
    const requestCharacterId = characterId;
    const requestSeq = loadRequestSeqRef.current + 1;
    loadRequestSeqRef.current = requestSeq;
    saveRequestSeqRef.current += 1;
    const isCurrentLoadRequest = () => (
      loadRequestSeqRef.current === requestSeq &&
      characterIdRef.current === requestCharacterId
    );

    try {
      setLoading(true);
      setLoadError("");
      setSaving(false);
      setSaveMsg(null);
      const data = await api<Character>(`/v1/characters/${requestCharacterId}`);
      if (!isCurrentLoadRequest()) return;
      setCharacter(data);
      setLoadError("");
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
    } catch (error) {
      if (!isCurrentLoadRequest()) return;
      setCharacter(null);
      setLoadError(
        resolveCharacterSettingsErrorMessage(error, loadFailedText),
      );
    } finally {
      if (isCurrentLoadRequest()) {
        setLoading(false);
      }
    }
  }, [characterId, loadFailedText]);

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

  const handleConversationManagementOpenChange = useCallback((open: boolean) => {
    if (!open && conversationManagementBusy) return;
    setConvMgmtDialogOpen(open);
    if (!open) {
      setConversationManagementBusy(false);
    }
  }, [conversationManagementBusy]);

  const openConversationManagementDialog = useCallback(() => {
    setConversationManagementBusy(false);
    setConvMgmtDialogOpen(true);
  }, []);

  const handleImportDialogOpenChange = useCallback((open: boolean) => {
    if (!open && chatImporting) return;
    setImportDialogOpen(open);
    if (!open) {
      setChatImporting(false);
    }
  }, [chatImporting]);

  const openImportDialog = useCallback(() => {
    setChatImporting(false);
    setImportDialogOpen(true);
  }, []);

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
    const requestCharacterId = characterId;
    const requestSeq = saveRequestSeqRef.current + 1;
    saveRequestSeqRef.current = requestSeq;
    const isCurrentSaveRequest = () => (
      saveRequestSeqRef.current === requestSeq &&
      characterIdRef.current === requestCharacterId
    );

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
        await api(`/v1/characters/${requestCharacterId}`, {
          method: "PATCH",
          body: JSON.stringify(otherFields),
        });
      }

      if (memoryChanged) {
        await api(`/v1/characters/${requestCharacterId}/memory-toggles`, {
          method: "PATCH",
          body: JSON.stringify(memoryBody),
        });
      }

      if (!isCurrentSaveRequest()) return;
      setCharacter((prev) => (prev ? ({ ...prev, ...body } as Character) : prev));
      setSaveMsg({ type: "success", text: saveSuccessText });
      onSaved?.();
    } catch (error) {
      if (!isCurrentSaveRequest()) return;
      setSaveMsg({
        type: "error",
        text: resolveCharacterSettingsErrorMessage(error, saveFailedText),
      });
    } finally {
      if (isCurrentSaveRequest()) {
        setSaving(false);
      }
    }
  }, [character, name, buildSaveBody, characterId, saveFailedText, saveSuccessText, onSaved]);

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
        <div className="h-px bg-paper-border/30" />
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
      <div className="flex flex-col items-center justify-center gap-3 p-8 text-center">
        <p
          role={loadError ? "alert" : undefined}
          className={loadError ? "text-sm text-destructive" : "text-sm text-muted-foreground"}
        >
          {loadError || notFoundText}
        </p>
        {loadError && (
          <Button type="button" variant="outline" size="sm" onClick={() => void fetchCharacter()}>
            {retryLoadText}
          </Button>
        )}
      </div>
    );
  }

  return (
    <>
      <ScrollArea className="h-full">
        <div className="flex flex-col gap-4 p-4">
          {/* Header */}
          <div className="paper-divider flex items-center justify-between pb-3">
            <div className="min-w-0">
              <h3 className="truncate text-sm font-semibold">{t("characterSettings")}</h3>
            </div>
            <Button
              ref={closeBtnRef}
              variant="ghost"
              size="icon"
              onClick={onClose}
              aria-label={t("closeSettings")}
              title={t("closeSettings")}
              className="h-7 w-7 shrink-0 rounded-md border border-transparent bg-transparent shadow-none hover:bg-paper-muted/18"
            >
              <X className="size-4" />
            </Button>
          </div>

          {/* Profile Section */}
          <div className="flex flex-col items-center gap-3 border-b border-paper-border/12 px-2 pb-4 pt-1">
            <div className="rounded-full">
              <AvatarUploader
                currentAvatarUrl={avatarUrl}
                name={name}
                onAvatarChange={setAvatarUrl}
              />
            </div>
            <Input
              aria-label={tCommon("name")}
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={100}
              className="h-8 max-w-[200px] border-paper-border/18 bg-transparent text-center text-sm shadow-none"
              placeholder={tCommon("name")}
            />
            {/* Save status indicator */}
            {(saving || saveMsg) && (
              <div
                role={saveMsg?.type === "error" ? "alert" : "status"}
                aria-live="polite"
                aria-busy={saving}
                className="flex items-center justify-center min-h-5"
              >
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

          {/* Prompt scheme */} 
          <div className="space-y-2">
            <AdvancedSettingRow
              icon={Settings2}
              label={tc("promptScheme")}
              onClick={() => setSchemesDialogOpen(true)}
            />
          </div>

          {/* Memory Settings */}
          <div className="space-y-3 border-b border-paper-border/12 px-1 pb-4">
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

          {/* Display Settings */}
          <div className="space-y-3 border-b border-paper-border/12 px-1 pb-4">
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

          {/* Feature Settings */}
          <div className="space-y-3 border-b border-paper-border/12 px-1 pb-4">
            <SectionHeader icon={Sparkles} label={tc("featureSettings")} />
            <SettingSwitch
              label={tc("diaryEnabled")}
              description={tc("diaryEnabledDesc")}
              checked={diaryEnabled}
              onCheckedChange={handleDiaryEnabledChange}
            />
            {diaryEnabled && (
              <div className="ml-1 space-y-2 rounded-md border border-paper-border/10 bg-paper-muted/16 p-3">
                <div className="space-y-1">
                  <Label htmlFor={diaryFixedTimeId} className="text-xs">
                    {tc("diaryFixedTime")}
                  </Label>
                  <Input
                    id={diaryFixedTimeId}
                    type="time"
                    value={diaryAutoRule.time}
                    aria-describedby={diaryFixedTimeDescriptionId}
                    onChange={(e) => setDiaryAutoRule({ time: e.target.value })}
                    className="h-8 border-paper-border/18 bg-transparent text-xs shadow-none"
                  />
                  <p id={diaryFixedTimeDescriptionId} className="text-xs text-muted-foreground">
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
              <div className="ml-1 space-y-3 rounded-md border border-paper-border/10 bg-paper-muted/16 p-3">
                <div className="space-y-1">
                  <Label htmlFor={momentAutoRuleModeId} className="text-xs">
                    {tc("momentAutoRuleMode")}
                  </Label>
                  <select
                    id={momentAutoRuleModeId}
                    value={momentAutoRule.mode}
                    onChange={(e) => updateMomentRuleMode(e.target.value as MomentAutoRule["mode"])}
                    className="h-8 w-full rounded-md border border-paper-border/18 bg-transparent px-2 text-xs"
                  >
                    <option value="fixed_time">{tc("momentAutoRuleFixedTime")}</option>
                    <option value="probability">{tc("momentAutoRuleProbability")}</option>
                    <option value="random_window">{tc("momentAutoRuleRandomWindow")}</option>
                  </select>
                </div>

                <div className="space-y-1">
                  <Label htmlFor={momentDailyMaxPostsId} className="text-xs">
                    {tc("momentDailyMaxPosts")}
                  </Label>
                  <Input
                    id={momentDailyMaxPostsId}
                    type="number"
                    min={1}
                    max={5}
                    value={momentAutoRule.daily_max_posts}
                    onChange={(e) => updateMomentDailyMax(e.target.value)}
                    className="h-8 border-paper-border/18 bg-transparent text-xs shadow-none"
                  />
                </div>

                {momentAutoRule.mode === "fixed_time" && (
                  <div className="space-y-1">
                    <Label htmlFor={momentFixedTimeId} className="text-xs">
                      {tc("momentFixedTime")}
                    </Label>
                    <Input
                      id={momentFixedTimeId}
                      type="time"
                      value={momentAutoRule.fixed_time.time}
                      onChange={(e) =>
                        setMomentAutoRule((prev) => ({
                          ...prev,
                          fixed_time: { ...prev.fixed_time, time: e.target.value },
                        }))
                      }
                      className="h-8 border-paper-border/18 bg-transparent text-xs shadow-none"
                    />
                  </div>
                )}

                {momentAutoRule.mode === "probability" && (
                  <div className="grid grid-cols-2 gap-2">
                    <div className="space-y-1">
                      <Label htmlFor={momentProbabilityIntervalId} className="text-xs">
                        {tc("momentProbabilityInterval")}
                      </Label>
                      <Input
                        id={momentProbabilityIntervalId}
                        type="number"
                        min={1}
                        max={1440}
                        value={momentAutoRule.probability.interval_minutes}
                        onChange={(e) => updateProbabilityInterval(e.target.value)}
                        className="h-8 border-paper-border/18 bg-transparent text-xs shadow-none"
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor={momentProbabilityValueId} className="text-xs">
                        {tc("momentProbabilityValue")}
                      </Label>
                      <Input
                        id={momentProbabilityValueId}
                        type="number"
                        min={0}
                        max={1}
                        step="0.01"
                        value={momentAutoRule.probability.probability}
                        onChange={(e) => updateProbabilityValue(e.target.value)}
                        className="h-8 border-paper-border/18 bg-transparent text-xs shadow-none"
                      />
                    </div>
                  </div>
                )}

                {momentAutoRule.mode === "random_window" && (
                  <div className="space-y-2">
                    <div className="grid grid-cols-2 gap-2">
                      <div className="space-y-1">
                        <Label htmlFor={momentRandomStartId} className="text-xs">
                          {tc("momentRandomStart")}
                        </Label>
                        <Input
                          id={momentRandomStartId}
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
                          className="h-8 border-paper-border/18 bg-transparent text-xs shadow-none"
                        />
                      </div>
                      <div className="space-y-1">
                        <Label htmlFor={momentRandomEndId} className="text-xs">
                          {tc("momentRandomEnd")}
                        </Label>
                        <Input
                          id={momentRandomEndId}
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
                          className="h-8 border-paper-border/18 bg-transparent text-xs shadow-none"
                        />
                      </div>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor={momentRandomPostsPerDayId} className="text-xs">
                        {tc("momentRandomPostsPerDay")}
                      </Label>
                      <Input
                        id={momentRandomPostsPerDayId}
                        type="number"
                        min={1}
                        max={5}
                        value={momentAutoRule.random_window.posts_per_day}
                        onChange={(e) => updateRandomPostsPerDay(e.target.value)}
                        className="h-8 border-paper-border/18 bg-transparent text-xs shadow-none"
                      />
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Bottom actions */} 
          <div className="space-y-2">
            <AdvancedSettingRow
              icon={MessageSquare}
              label={t("conversationManagement")}
              onClick={openConversationManagementDialog}
            />
            <AdvancedSettingRow
              icon={Upload}
              label={t("chatImport")}
              onClick={openImportDialog}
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
      <Dialog
        open={convMgmtDialogOpen}
        onOpenChange={handleConversationManagementOpenChange}
      >
        <DialogContent
          className="sm:max-w-lg p-0 overflow-hidden [&>*]:min-w-0"
          showCloseButton={!conversationManagementBusy}
        >
          <DialogHeader className="sr-only">
            <DialogTitle>{t("conversationManagement")}</DialogTitle>
            <DialogDescription>{t("conversationManagementDesc")}</DialogDescription>
          </DialogHeader>
          <ConversationManagementCard
            characterId={characterId}
            characterName={name || character.name}
            onBusyChange={setConversationManagementBusy}
          />
        </DialogContent>
      </Dialog>

      {/* ── Chat Import Dialog ────────────────────────────── */}
      <Dialog open={importDialogOpen} onOpenChange={handleImportDialogOpenChange}>
        <DialogContent
          className="sm:max-w-sm p-0 overflow-hidden [&>*]:min-w-0"
          showCloseButton={!chatImporting}
        >
          <DialogHeader className="sr-only">
            <DialogTitle>{t("chatImport")}</DialogTitle>
            <DialogDescription>{tc("chatImportDesc")}</DialogDescription>
          </DialogHeader>
          <ChatImportSection
            characterId={characterId}
            onImportingChange={setChatImporting}
          />
        </DialogContent>
      </Dialog>
    </>
  );
}

// ── Section header with icon ─────────────────────────────────

function SectionHeader({ icon: Icon, label }: { icon: React.ComponentType<{ className?: string }>; label: string }) {
  return (
    <div className="flex items-center gap-2">
      <Icon className="size-3.5 text-muted-foreground/72" />
      <h4 className="paper-eyebrow text-[10px] font-medium text-muted-foreground">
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
      type="button"
      onClick={onClick}
      className="flex w-full items-center gap-2.5 rounded-md border border-transparent px-2.5 py-2 text-sm transition-colors hover:bg-paper-muted/18"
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
        <Label className="text-xs text-foreground/88">{label}</Label>
        {description && (
          <p className="text-[11px] text-muted-foreground/78 leading-tight">{description}</p>
        )}
      </div>
      <Switch
        aria-label={label}
        size="sm"
        className="shrink-0 data-[state=checked]:bg-primary/78 data-[state=unchecked]:bg-paper-muted border-paper-border/18 shadow-none"
        checked={checked}
        onCheckedChange={onCheckedChange}
      />
    </div>
  );
}
