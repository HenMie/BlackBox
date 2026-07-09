"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { AlertCircle, CheckCircle2, Loader2, Upload } from "lucide-react";
import { ApiError, api } from "@/lib/api";
import { useUserProfiles } from "@/hooks/use-user-profiles";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

interface ConversationItem {
  id: string;
  title: string;
}

interface ImportResult {
  imported_count: number;
  skipped_count: number;
}

const NEW_CONVERSATION = "__new__";

function getConversationDisplayTitle(conversation: ConversationItem) {
  return conversation.title || conversation.id.slice(0, 8);
}

function resolveChatImportErrorMessage(error: unknown, fallback: string) {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message;
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  return fallback;
}

interface ChatImportErrorState {
  readonly title: string;
  readonly message: string;
}

interface ChatImportSectionProps {
  readonly characterId: string;
  readonly onImportingChange?: (importing: boolean) => void;
}

type ChatImportResultState =
  | { readonly type: "success"; readonly text: string; readonly targetDescription?: string }
  | { readonly type: "error"; readonly title: string; readonly message: string; readonly targetDescription?: string };

interface FetchConversationsOptions {
  readonly preserveError?: boolean;
}

export function ChatImportSection({
  characterId,
  onImportingChange,
}: ChatImportSectionProps) {
  const t = useTranslations("character");
  const tProfile = useTranslations("userProfile");
  const loadConversationsFailedText = t("importLoadConversationsFailed");
  const {
    profiles,
    loading: profilesLoading,
    error: profilesError,
    refresh: refreshProfiles,
  } = useUserProfiles();
  const [format, setFormat] = useState<"sillytavern" | "lobehub">("sillytavern");
  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [loadingConversations, setLoadingConversations] = useState(false);
  const [conversationLoadError, setConversationLoadError] = useState<ChatImportErrorState | null>(null);
  const [targetState, setTargetState] = useState({
    characterId,
    targetId: NEW_CONVERSATION,
  });
  const [importing, setImporting] = useState(false);
  const [refreshingProfiles, setRefreshingProfiles] = useState(false);
  const [result, setResult] = useState<ChatImportResultState | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const characterIdRef = useRef(characterId);
  const targetStateRef = useRef(targetState);
  const conversationsRequestSeqRef = useRef(0);
  const importRequestSeqRef = useRef(0);
  const conversationLoadErrorTitleId = useId();
  const conversationLoadErrorDetailId = useId();
  const profileLoadErrorTitleId = useId();
  const profileLoadErrorDetailId = useId();
  const importErrorTitleId = useId();
  const importErrorDetailId = useId();
  const importResultTargetId = useId();
  const uploadRequirementId = useId();
  const uploadBlockedReasonId = useId();
  const newConversationTargetId = useId();
  const newConversationProfileId = useId();
  const selectedConversationTargetId = useId();
  characterIdRef.current = characterId;
  targetStateRef.current = targetState;
  const targetId = targetState.characterId === characterId ? targetState.targetId : NEW_CONVERSATION;
  const uploadLabel = importing ? t("importUploading") : t("importSelectFile");
  const selectedFormatLabel = format === "sillytavern" ? "SillyTavern (.jsonl)" : "LobeHub (.json)";
  const selectedConversation = targetId !== NEW_CONVERSATION
    ? conversations.find((conversation) => conversation.id === targetId) ?? null
    : null;
  const defaultProfile = profiles.find((profile) => profile.is_default) ?? profiles[0] ?? null;
  const profileLoadErrorMessage = (
    targetId === NEW_CONVERSATION &&
    profiles.length === 0 &&
    conversationLoadError === null
  ) ? profilesError : null;
  const retryingProfiles = profileLoadErrorMessage !== null && (profilesLoading || refreshingProfiles);
  const retryProfileLoadLabel = retryingProfiles ? tProfile("retryingLoad") : tProfile("retryLoad");
  const profileBlockedReason = targetId === NEW_CONVERSATION
    ? profilesLoading
      ? t("importLoadingProfiles")
      : profiles.length === 0
        ? profileLoadErrorMessage ?? tProfile("noProfiles")
        : null
    : null;
  const uploadBlockedReason = !importing
    ? loadingConversations
      ? t("importLoadingConversations")
      : conversationLoadError?.message ?? profileBlockedReason
    : null;
  const newConversationProfileMessage = (
    targetId === NEW_CONVERSATION &&
    !loadingConversations &&
    conversationLoadError === null &&
    profileBlockedReason === null &&
    defaultProfile
  ) ? `${t("importNewConversationProfile")}: ${defaultProfile.username}` : null;
  const selectedConversationTargetMessage = (
    selectedConversation &&
    !loadingConversations &&
    conversationLoadError === null
  ) ? `${t("importTarget")}: ${getConversationDisplayTitle(selectedConversation)}` : null;
  const newConversationTargetMessage = (
    targetId === NEW_CONVERSATION &&
    !loadingConversations &&
    conversationLoadError === null &&
    profileBlockedReason === null
  ) ? `${t("importTarget")}: ${t("importNewConversation")}` : null;
  const importResultTargetMessage = result
    ? selectedConversationTargetMessage ?? result.targetDescription ?? null
    : null;
  const uploadActionContext = [
    selectedFormatLabel,
    newConversationTargetMessage,
    newConversationProfileMessage,
    selectedConversationTargetMessage,
  ].filter(Boolean).join(" - ");
  const uploadActionTitle = `${uploadLabel} - ${uploadActionContext}`;
  const profileRequirementMessage = (
    profileBlockedReason &&
    !profileLoadErrorMessage &&
    conversationLoadError === null
  ) ? profileBlockedReason : null;
  const uploadDisabled = (
    importing ||
    loadingConversations ||
    conversationLoadError !== null ||
    profileBlockedReason !== null
  );
  const uploadDescriptionIds = [
    uploadRequirementId,
    ...(newConversationTargetMessage ? [newConversationTargetId] : []),
    ...(newConversationProfileMessage ? [newConversationProfileId] : []),
    ...(selectedConversationTargetMessage ? [selectedConversationTargetId] : []),
    ...(uploadBlockedReason ? [uploadBlockedReasonId] : []),
  ].join(" ");
  const importSuccessDescriptionIds = importResultTargetMessage
    ? importResultTargetId
    : undefined;
  const importErrorDescriptionIds = [
    importErrorDetailId,
    ...(importResultTargetMessage ? [importResultTargetId] : []),
  ].join(" ");
  const fileInputLabel = uploadBlockedReason
    ? `${uploadActionTitle} - ${uploadBlockedReason}`
    : uploadActionTitle;
  const uploadButtonTitle = fileInputLabel;
  const uploadButtonLabel = importing ? uploadActionTitle : undefined;
  const retryingConversations = loadingConversations && conversationLoadError !== null;
  const retryLoadLabel = retryingConversations ? t("importRetryingConversations") : t("retryLoad");

  useEffect(() => {
    onImportingChange?.(importing);
  }, [importing, onImportingChange]);

  const fetchConversations = useCallback(async (options: FetchConversationsOptions = {}) => {
    const requestCharacterId = characterId;
    if (characterIdRef.current !== requestCharacterId) return;
    const requestSeq = conversationsRequestSeqRef.current + 1;
    conversationsRequestSeqRef.current = requestSeq;
    const isCurrentConversationsRequest = () => (
      conversationsRequestSeqRef.current === requestSeq &&
      characterIdRef.current === requestCharacterId
    );

    setLoadingConversations(true);
    if (!options.preserveError) {
      setConversationLoadError(null);
    }
    try {
      const data = await api<ConversationItem[]>(
        `/v1/conversations?character_id=${requestCharacterId}`
      );
      if (!isCurrentConversationsRequest()) return;
      setConversations(data);
      setConversationLoadError(null);
      const currentTargetState = targetStateRef.current;
      if (
        currentTargetState.characterId === requestCharacterId &&
        currentTargetState.targetId !== NEW_CONVERSATION &&
        !data.some((conversation) => conversation.id === currentTargetState.targetId)
      ) {
        setTargetState({ characterId: requestCharacterId, targetId: NEW_CONVERSATION });
        setResult(null);
      }
    } catch (error) {
      if (!isCurrentConversationsRequest()) return;
      setConversations([]);
      setConversationLoadError({
        title: loadConversationsFailedText,
        message: resolveChatImportErrorMessage(error, loadConversationsFailedText),
      });
    } finally {
      if (isCurrentConversationsRequest()) {
        setLoadingConversations(false);
      }
    }
  }, [characterId, loadConversationsFailedText]);

  useEffect(() => {
    fetchConversations();
  }, [fetchConversations]);

  useEffect(() => {
    importRequestSeqRef.current += 1;
    setImporting(false);
    setResult(null);
  }, [characterId]);

  const handleFormatChange = (value: string) => {
    const nextFormat = value as "sillytavern" | "lobehub";
    if (nextFormat === format) return;
    setFormat(nextFormat);
    setResult(null);
  };

  const handleTargetChange = (value: string) => {
    if (value === targetId) return;
    setTargetState({ characterId, targetId: value });
    setResult(null);
  };

  const handleRefreshProfiles = useCallback(async () => {
    setRefreshingProfiles(true);
    try {
      await refreshProfiles({ force: true });
    } finally {
      setRefreshingProfiles(false);
    }
  }, [refreshProfiles]);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const input = e.currentTarget;
    const file = input.files?.[0];
    input.value = "";
    if (!file || uploadDisabled) return;

    const requestCharacterId = characterId;
    const requestSeq = importRequestSeqRef.current + 1;
    importRequestSeqRef.current = requestSeq;
    const isCurrentImportRequest = () => (
      importRequestSeqRef.current === requestSeq &&
      characterIdRef.current === requestCharacterId
    );

    setImporting(true);
    setResult(null);
    let createdConversationId: string | null = null;

    try {
      let convId = targetId;

      // Create a new conversation if needed
      if (convId === NEW_CONVERSATION) {
        if (!defaultProfile) {
          const fallback = t("importFailed");
          setResult({
            type: "error",
            title: fallback,
            message: tProfile("noProfiles"),
          });
          return;
        }
        const created = await api<{ id: string }>("/v1/conversations", {
          method: "POST",
          body: JSON.stringify({
            character_id: requestCharacterId,
            user_profile_id: defaultProfile.id,
          }),
        });
        if (!isCurrentImportRequest()) return;
        convId = created.id;
        createdConversationId = created.id;
      }

      if (!isCurrentImportRequest()) return;
      const formData = new FormData();
      formData.append("file", file);

      const res = await api<ImportResult>(
        `/v1/conversations/${convId}/import?format=${format}`,
        { method: "POST", body: formData }
      );

      if (!isCurrentImportRequest()) return;
      const importTargetDescription = selectedConversationTargetMessage
        ?? (createdConversationId ? `${t("importTarget")}: ${t("importNewConversation")}` : undefined);
      setResult({
        type: "success",
        text: t("importSuccess", { count: res.imported_count, skipped: res.skipped_count }),
        targetDescription: importTargetDescription,
      });
      if (createdConversationId) {
        setTargetState({ characterId: requestCharacterId, targetId: createdConversationId });
      }
      void fetchConversations();
    } catch (err) {
      if (!isCurrentImportRequest()) return;
      if (createdConversationId) {
        setTargetState({ characterId: requestCharacterId, targetId: createdConversationId });
        void fetchConversations();
      }
      const detail = resolveChatImportErrorMessage(err, "");
      const fallback = t("importFailed");
      const importTargetDescription = selectedConversationTargetMessage
        ?? (createdConversationId ? `${t("importTarget")}: ${t("importNewConversation")}` : undefined);
      setResult({
        type: "error",
        title: fallback,
        message: detail ? `${fallback}: ${detail}` : fallback,
        targetDescription: importTargetDescription,
      });
    } finally {
      if (isCurrentImportRequest()) {
        setImporting(false);
      }
    }
  };

  const accept = format === "sillytavern" ? ".jsonl" : ".json";

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="text-sm">{t("chatImport")}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="text-xs text-muted-foreground">{t("chatImportDesc")}</p>

        {/* Format */}
        <div className="space-y-1">
          <Label>{t("importFormat")}</Label>
          <Select
            value={format}
            onValueChange={handleFormatChange}
            disabled={importing}
          >
            <SelectTrigger aria-label={t("importFormat")}>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="sillytavern">SillyTavern (.jsonl)</SelectItem>
              <SelectItem value="lobehub">LobeHub (.json)</SelectItem>
            </SelectContent>
          </Select>
        </div>

        {/* Target conversation */}
        <div className="space-y-1">
          <Label>{t("importTarget")}</Label>
          {conversationLoadError ? (
            <div
              role="alert"
              aria-live="assertive"
              aria-atomic="true"
              aria-labelledby={conversationLoadErrorTitleId}
              aria-describedby={conversationLoadErrorDetailId}
              className="space-y-2 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
            >
              <p id={conversationLoadErrorTitleId} className="sr-only">
                {conversationLoadError.title}
              </p>
              <p id={conversationLoadErrorDetailId}>{conversationLoadError.message}</p>
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="h-7 px-2 text-xs"
                disabled={loadingConversations}
                aria-busy={retryingConversations}
                aria-live={retryingConversations ? "polite" : undefined}
                aria-atomic={retryingConversations ? "true" : undefined}
                aria-label={retryLoadLabel}
                title={retryLoadLabel}
                onClick={() => {
                  void fetchConversations({ preserveError: true });
                }}
              >
                {retryingConversations ? (
                  <Loader2 className="size-3.5 mr-1.5 animate-spin" aria-hidden="true" />
                ) : null}
                {retryLoadLabel}
              </Button>
            </div>
          ) : loadingConversations ? (
            <p
              role="status"
              aria-busy="true"
              aria-live="polite"
              aria-atomic="true"
              className="text-xs text-muted-foreground"
            >
              {t("importLoadingConversations")}
            </p>
          ) : conversations.length === 0 ? (
            <p role="status" className="text-xs text-muted-foreground">{t("importNoConversations")}</p>
          ) : (
            <Select
              value={targetId}
              onValueChange={handleTargetChange}
              disabled={importing}
            >
              <SelectTrigger aria-label={t("importTarget")}>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={NEW_CONVERSATION}>{t("importNewConversation")}</SelectItem>
                {conversations.map((c) => (
                  <SelectItem key={c.id} value={c.id}>
                    {c.title || c.id.slice(0, 8)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}
        </div>

        {/* Upload */}
        <input
          ref={fileRef}
          type="file"
          accept={accept}
          className="hidden"
          disabled={uploadDisabled}
          aria-label={fileInputLabel}
          title={fileInputLabel}
          onChange={handleFileChange}
        />
        <span id={uploadRequirementId} className="sr-only">
          {selectedFormatLabel}
        </span>
        {uploadBlockedReason ? (
          <span id={uploadBlockedReasonId} className="sr-only">
            {uploadBlockedReason}
          </span>
        ) : null}
        {newConversationTargetMessage ? (
          <p
            id={newConversationTargetId}
            className="text-xs text-muted-foreground"
          >
            {newConversationTargetMessage}
          </p>
        ) : null}
        {newConversationProfileMessage ? (
          <p
            id={newConversationProfileId}
            className="text-xs text-muted-foreground"
          >
            {newConversationProfileMessage}
          </p>
        ) : null}
        {selectedConversationTargetMessage ? (
          <p
            id={selectedConversationTargetId}
            className="text-xs text-muted-foreground"
          >
            {selectedConversationTargetMessage}
          </p>
        ) : null}
        {profileRequirementMessage ? (
          <p
            role="status"
            aria-busy={profilesLoading ? "true" : undefined}
            aria-live="polite"
            aria-atomic="true"
            className="text-xs text-muted-foreground"
          >
            {profileRequirementMessage}
          </p>
        ) : null}
        <Button
          type="button"
          variant="outline"
          className="w-full"
          disabled={uploadDisabled}
          aria-busy={importing}
          aria-describedby={uploadDescriptionIds}
          aria-label={uploadButtonLabel}
          aria-live={importing ? "polite" : undefined}
          aria-atomic={importing ? "true" : undefined}
          title={uploadButtonTitle}
          onClick={() => fileRef.current?.click()}
        >
          {importing ? (
            <Loader2 className="size-4 mr-2 animate-spin" aria-hidden="true" />
          ) : (
            <Upload className="size-4 mr-2" aria-hidden="true" />
          )}
          {uploadLabel}
        </Button>

        {profileLoadErrorMessage ? (
          <div
            role="alert"
            aria-live="assertive"
            aria-atomic="true"
            aria-labelledby={profileLoadErrorTitleId}
            aria-describedby={profileLoadErrorDetailId}
            className="space-y-2 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
          >
            <p id={profileLoadErrorTitleId} className="sr-only">
              {tProfile("loadFailed")}
            </p>
            <p id={profileLoadErrorDetailId}>{profileLoadErrorMessage}</p>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="h-7 px-2 text-xs"
              disabled={retryingProfiles}
              aria-busy={retryingProfiles}
              aria-live={retryingProfiles ? "polite" : undefined}
              aria-atomic={retryingProfiles ? "true" : undefined}
              aria-label={retryProfileLoadLabel}
              title={retryProfileLoadLabel}
              onClick={() => {
                void handleRefreshProfiles();
              }}
            >
              {retryingProfiles ? (
                <Loader2 className="size-3.5 mr-1.5 animate-spin" aria-hidden="true" />
              ) : null}
              {retryProfileLoadLabel}
            </Button>
          </div>
        ) : null}

        {result?.type === "success" ? (
          <p
            role="status"
            aria-live="polite"
            aria-atomic="true"
            aria-describedby={importSuccessDescriptionIds}
            className="flex items-start gap-2 rounded-md border border-green-500/30 bg-green-500/10 px-3 py-2 text-sm text-green-600 dark:text-green-400"
          >
            <CheckCircle2 className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <span className="min-w-0">
              <span>{result.text}</span>
              {importResultTargetMessage ? (
                <span
                  id={importResultTargetId}
                  className="mt-0.5 block text-xs text-green-700/80 dark:text-green-300/85"
                >
                  {importResultTargetMessage}
                </span>
              ) : null}
            </span>
          </p>
        ) : result ? (
          <div
            role="alert"
            aria-live="assertive"
            aria-atomic="true"
            aria-labelledby={importErrorTitleId}
            aria-describedby={importErrorDescriptionIds}
            className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
          >
            <p id={importErrorTitleId} className="sr-only">
              {result.title}
            </p>
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              <div className="min-w-0">
                <p id={importErrorDetailId}>{result.message}</p>
                {importResultTargetMessage ? (
                  <p id={importResultTargetId} className="mt-0.5 text-xs text-destructive/80">
                    {importResultTargetMessage}
                  </p>
                ) : null}
              </div>
            </div>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
