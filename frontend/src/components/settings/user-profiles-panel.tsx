"use client";

import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { CalendarDays, MessageSquareQuote, Pencil, Plus, Star, Trash2, UserRound } from "lucide-react";
import { useChatStore, type Conversation } from "@/stores/chat-store";
import { SettingsPanelIntro } from "@/components/settings/settings-panel-layout";
import { EMPTY_USER_PROFILE_FORM, UserProfileEditorDialog, type UserProfileFormState } from "@/components/settings/user-profile-editor-dialog";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useUserProfiles, type UserProfile } from "@/hooks/use-user-profiles";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";

type UserProfilePanelMessage = Readonly<{
  type: "success" | "error";
  title?: string;
  text: string;
}>;

function resolveUserProfilesPanelErrorMessage(error: unknown, fallback: string) {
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

function ProfileInlineAlert({
  title,
  detail,
  className,
}: {
  title: string;
  detail: string;
  className?: string;
}) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className={cn(
        "rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive",
        className,
      )}
    >
      <p id={titleId} className="font-medium">{title}</p>
      <p id={detailId}>{detail}</p>
    </div>
  );
}

export function UserProfilesPanel() {
  const t = useTranslations("userProfile");
  const tc = useTranslations("common");
  const ts = useTranslations("settings");
  const { profiles, loading, error, refresh, create, update, remove, setDefault } = useUserProfiles();
  const fetchConversations = useChatStore((state) => state.fetchConversations);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<UserProfileFormState>(EMPTY_USER_PROFILE_FORM);
  const [saving, setSaving] = useState(false);
  const [deleteTargetId, setDeleteTargetId] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [defaultingId, setDefaultingId] = useState<string | null>(null);
  const [deleteError, setDeleteError] = useState("");
  const [message, setMessage] = useState<UserProfilePanelMessage | null>(null);
  const [selectedProfileId, setSelectedProfileId] = useState<string | null>(null);
  const [conversationLoadError, setConversationLoadError] = useState<string | null>(null);
  const [conversationLoadPending, setConversationLoadPending] = useState(false);
  const [conversationBindingsReady, setConversationBindingsReady] = useState(false);
  const [bindingConversations, setBindingConversations] = useState<Conversation[]>([]);
  const saveRequestSeqRef = useRef(0);
  const deleteRequestSeqRef = useRef(0);
  const defaultRequestSeqRef = useRef(0);
  const conversationLoadRequestSeqRef = useRef(0);
  const conversationLoadPendingRef = useRef(false);
  const conversationBindingsReadyRef = useRef(false);
  const savingRef = useRef(false);
  const deletingRef = useRef(false);
  const defaultingRef = useRef<string | null>(null);
  const deleteTriggerRef = useRef<HTMLButtonElement | null>(null);
  const addProfileButtonRef = useRef<HTMLButtonElement | null>(null);
  const profileSelectButtonRefs = useRef(new Map<string, HTMLButtonElement>());

  const conversationLoadFallback = t("conversationLoadFailed");
  const loadConversationBindings = useCallback(async () => {
    if (conversationLoadPendingRef.current) return;

    const requestSeq = conversationLoadRequestSeqRef.current + 1;
    conversationLoadRequestSeqRef.current = requestSeq;
    conversationLoadPendingRef.current = true;
    conversationBindingsReadyRef.current = false;
    setConversationLoadPending(true);
    setConversationBindingsReady(false);
    try {
      const conversations = await fetchConversations("all");
      if (conversationLoadRequestSeqRef.current !== requestSeq) return;
      setBindingConversations(conversations);
      conversationBindingsReadyRef.current = true;
      setConversationBindingsReady(true);
      setConversationLoadError(null);
    } catch (error) {
      if (conversationLoadRequestSeqRef.current !== requestSeq) return;
      conversationBindingsReadyRef.current = false;
      setConversationBindingsReady(false);
      setConversationLoadError(
        resolveUserProfilesPanelErrorMessage(error, conversationLoadFallback),
      );
    } finally {
      if (conversationLoadRequestSeqRef.current === requestSeq) {
        conversationLoadPendingRef.current = false;
        setConversationLoadPending(false);
      }
    }
  }, [conversationLoadFallback, fetchConversations]);

  useEffect(() => {
    void loadConversationBindings();
    return () => {
      conversationLoadRequestSeqRef.current += 1;
      conversationLoadPendingRef.current = false;
      conversationBindingsReadyRef.current = false;
      setConversationBindingsReady(false);
    };
  }, [loadConversationBindings]);

  useEffect(() => {
    return () => {
      saveRequestSeqRef.current += 1;
      deleteRequestSeqRef.current += 1;
      defaultRequestSeqRef.current += 1;
      savingRef.current = false;
      deletingRef.current = false;
      defaultingRef.current = null;
    };
  }, []);

  const bindCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const conversation of bindingConversations) {
      if (!conversation.user_profile_id) continue;
      counts.set(
        conversation.user_profile_id,
        (counts.get(conversation.user_profile_id) ?? 0) + 1,
      );
    }
    return counts;
  }, [bindingConversations]);

  useEffect(() => {
    if (profiles.length === 0) {
      setSelectedProfileId(null);
      return;
    }
    if (selectedProfileId && profiles.some((profile) => profile.id === selectedProfileId)) {
      return;
    }
    setSelectedProfileId(profiles[0].id);
  }, [profiles, selectedProfileId]);

  function getBindCount(profileId: string) {
    return bindCounts.get(profileId) ?? 0;
  }

  function resolveCanonicalProfile(profileId: string) {
    return profiles.find((profile) => profile.id === profileId) ?? null;
  }

  function canDeleteProfile(profileId: string) {
    const profile = resolveCanonicalProfile(profileId);
    return profile !== null
      && conversationBindingsReadyRef.current
      && defaultingRef.current === null
      && !profile.is_default
      && profiles.length > 1
      && getBindCount(profile.id) === 0;
  }

  function getDeleteActionTitle(profileId: string) {
    const profile = resolveCanonicalProfile(profileId);
    if (!profile) {
      return t("cannotDeleteMissing");
    }
    const profileName = profile.username.trim() || t("notProvided");
    if (defaultingId !== null) {
      return t("cannotDeleteWhileSettingDefaultFor", { name: profileName });
    }
    if (!conversationBindingsReady) {
      return t("cannotDeleteBindingsUnknownFor", { name: profileName });
    }
    if (profile.is_default) {
      return t("cannotDeleteDefault");
    }
    if (profiles.length <= 1) {
      return t("cannotDeleteLast");
    }
    if (getBindCount(profile.id) > 0) {
      return t("cannotDeleteBoundFor", {
        name: profileName,
        count: getBindCount(profile.id),
      });
    }
    return t("deleteProfileFor", { name: profileName });
  }

  function invalidateSaveRequest() {
    saveRequestSeqRef.current += 1;
    savingRef.current = false;
    setSaving(false);
  }

  function openCreate() {
    invalidateSaveRequest();
    setEditingId(null);
    setForm(EMPTY_USER_PROFILE_FORM);
    setMessage(null);
    setDialogOpen(true);
  }

  function openEdit(profile: UserProfile) {
    invalidateSaveRequest();
    setEditingId(profile.id);
    setForm({
      username: profile.username,
      avatar_url: profile.avatar_url ?? "",
      persona: profile.persona ?? "",
      signature: profile.signature ?? "",
      birthday: profile.birthday ?? "",
    });
    setMessage(null);
    setDialogOpen(true);
  }

  function handleDialogOpenChange(open: boolean) {
    if (!open) {
      invalidateSaveRequest();
    }
    setDialogOpen(open);
  }

  async function handleSave() {
    if (savingRef.current) return;
    const requestSeq = saveRequestSeqRef.current + 1;
    saveRequestSeqRef.current = requestSeq;
    savingRef.current = true;
    const requestEditingId = editingId;
    const requestForm = form;
    setSaving(true);
    setMessage(null);
    const body: Record<string, unknown> = {
      username: requestForm.username,
      avatar_url: requestForm.avatar_url || null,
      persona: requestForm.persona || null,
      signature: requestForm.signature || null,
      birthday: requestForm.birthday || null,
    };
    try {
      if (requestEditingId) {
        await update(requestEditingId, body as Partial<UserProfile>);
        if (saveRequestSeqRef.current !== requestSeq) return;
        setMessage({ type: "success", text: t("saveSuccess") });
      } else {
        await create(body as Partial<UserProfile>);
        if (saveRequestSeqRef.current !== requestSeq) return;
        setMessage({ type: "success", text: t("createSuccess") });
      }
      setDialogOpen(false);
    } catch (error) {
      if (saveRequestSeqRef.current !== requestSeq) return;
      setMessage({
        type: "error",
        title: t("saveFailed"),
        text: resolveUserProfilesPanelErrorMessage(error, t("saveFailed")),
      });
    } finally {
      if (saveRequestSeqRef.current === requestSeq) {
        savingRef.current = false;
        setSaving(false);
      }
    }
  }

  async function handleDelete() {
    if (!deleteTargetId) return;
    if (!canDeleteProfile(deleteTargetId)) return;
    if (deletingRef.current) return;
    const requestSeq = deleteRequestSeqRef.current + 1;
    deleteRequestSeqRef.current = requestSeq;
    deletingRef.current = true;
    const requestTargetId = deleteTargetId;
    setDeleting(true);
    setDeleteError("");
    try {
      await remove(requestTargetId);
      if (deleteRequestSeqRef.current !== requestSeq) return;
      setMessage({ type: "success", text: t("deleteSuccess") });
      setDeleteTargetId(null);
    } catch (error) {
      if (deleteRequestSeqRef.current !== requestSeq) return;
      setDeleteError(
        resolveUserProfilesPanelErrorMessage(error, t("deleteFailed")),
      );
    } finally {
      if (deleteRequestSeqRef.current === requestSeq) {
        deletingRef.current = false;
        setDeleting(false);
      }
    }
  }

  async function handleSetDefault(profileId: string) {
    if (defaultingRef.current) return;
    const requestSeq = defaultRequestSeqRef.current + 1;
    defaultRequestSeqRef.current = requestSeq;
    defaultingRef.current = profileId;
    setDefaultingId(profileId);
    setMessage(null);
    try {
      await setDefault(profileId);
      if (defaultRequestSeqRef.current !== requestSeq) return;
      setMessage({ type: "success", text: t("saveSuccess") });
    } catch (error) {
      if (defaultRequestSeqRef.current !== requestSeq) return;
      setMessage({
        type: "error",
        title: t("saveFailed"),
        text: resolveUserProfilesPanelErrorMessage(error, t("saveFailed")),
      });
    } finally {
      if (defaultRequestSeqRef.current === requestSeq) {
        defaultingRef.current = null;
        setDefaultingId(null);
      }
    }
  }

  function openDelete(profile: UserProfile, trigger: HTMLButtonElement) {
    if (!canDeleteProfile(profile.id)) return;
    deleteRequestSeqRef.current += 1;
    deletingRef.current = false;
    deleteTriggerRef.current = trigger;
    setDeleting(false);
    setDeleteError("");
    setDeleteTargetId(profile.id);
  }

  const statusMessage = message ?? (error && profiles.length > 0
    ? { type: "error" as const, title: t("loadFailed"), text: error }
    : null);
  const selectedProfile =
    profiles.find((profile) => profile.id === selectedProfileId) ?? profiles[0] ?? null;
  const canonicalDeleteTarget = deleteTargetId
    ? resolveCanonicalProfile(deleteTargetId)
    : null;
  const deleteTargetCanDelete = deleteTargetId ? canDeleteProfile(deleteTargetId) : false;
  const deleteActionTitle = deleting
    ? tc("deleting")
    : deleteTargetId && !deleteTargetCanDelete
      ? getDeleteActionTitle(deleteTargetId)
      : tc("confirm");

  return (
    <div className="space-y-6">
      <SettingsPanelIntro
        title={ts("userProfiles")}
        description={ts("userProfilesDesc")}
        action={
          <Button
            ref={addProfileButtonRef}
            onClick={openCreate}
            className="rounded-lg px-4"
            title={t("addProfile")}
          >
            <Plus aria-hidden="true" className="mr-1 size-4" />
            {t("addProfile")}
          </Button>
        }
      />

      {conversationLoadError ? (
        <div className="flex flex-col items-start gap-3">
          <ProfileInlineAlert
            title={t("conversationLoadFailed")}
            detail={conversationLoadError}
            className="border-0 bg-transparent px-0 py-0"
          />
          <Button
            type="button"
            variant="outline"
            onClick={() => void loadConversationBindings()}
            disabled={conversationLoadPending}
            aria-busy={conversationLoadPending}
            aria-label={t(
              conversationLoadPending ? "retryingConversationLoad" : "retryConversationLoad",
            )}
            title={t(
              conversationLoadPending ? "retryingConversationLoad" : "retryConversationLoad",
            )}
          >
            {t(conversationLoadPending ? "retryingConversationLoad" : "retryConversationLoad")}
          </Button>
        </div>
      ) : conversationLoadPending ? (
        <p role="status" aria-busy="true" className="text-sm text-muted-foreground">
          {t("retryingConversationLoad")}
        </p>
      ) : null}

      {statusMessage?.type === "error" ? (
        <ProfileInlineAlert
          title={statusMessage.title ?? t("saveFailed")}
          detail={statusMessage.text}
          className="border-0 bg-transparent px-0 py-0"
        />
      ) : statusMessage ? (
        <p
          role="status"
          className="text-sm text-green-600"
        >
          {statusMessage.text}
        </p>
      ) : null}

      {loading ? (
        <p role="status" aria-busy="true" className="text-sm text-muted-foreground">{tc("loading")}</p>
      ) : error && profiles.length === 0 ? (
        <Card className="overflow-hidden rounded-xl border border-destructive/30 bg-destructive/10 shadow-none">
          <CardContent className="flex flex-col items-center gap-4 px-6 py-10 text-center">
            <div className="flex size-14 items-center justify-center rounded-xl border border-destructive/30 bg-background/80 text-destructive">
              <UserRound aria-hidden="true" className="size-6" />
            </div>
            <div className="space-y-1">
              <ProfileInlineAlert
                title={t("loadFailed")}
                detail={error}
                className="border-0 bg-transparent px-0 py-0 text-base"
              />
            </div>
            <Button
              onClick={() => void refresh()}
              variant="outline"
              className="rounded-lg"
              title={t("retryLoad")}
              aria-label={t("retryLoad")}
            >
              {t("retryLoad")}
            </Button>
          </CardContent>
        </Card>
      ) : profiles.length === 0 ? (
        <Card className="overflow-hidden rounded-xl border border-dashed border-border/70 bg-background/96 shadow-none">
          <CardContent className="flex flex-col items-center gap-4 px-6 py-10 text-center">
            <div className="flex size-14 items-center justify-center rounded-xl border border-border/70 bg-background/90 text-primary">
              <UserRound aria-hidden="true" className="size-6" />
            </div>
            <div className="space-y-1">
              <p className="text-base font-medium text-foreground">{t("noProfiles")}</p>
              <p className="text-sm text-muted-foreground">{ts("userProfilesDesc")}</p>
            </div>
            <Button onClick={openCreate} variant="outline" className="rounded-lg" title={t("addProfile")}>
              <Plus aria-hidden="true" className="mr-1 size-4" />
              {t("addProfile")}
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1.05fr)_minmax(320px,0.95fr)]">
          <div className="space-y-4">
            {profiles.map((profile) => (
              <ProfileCard
                key={profile.id}
                bindCount={getBindCount(profile.id)}
                bindingsReady={conversationBindingsReady}
                defaultingId={defaultingId}
                isSelected={profile.id === selectedProfile?.id}
                profile={profile}
                profilesCount={profiles.length}
                onDelete={(trigger) => openDelete(profile, trigger)}
                onEdit={() => openEdit(profile)}
                onSelect={() => setSelectedProfileId(profile.id)}
                selectButtonRef={(element) => {
                  if (element) {
                    profileSelectButtonRefs.current.set(profile.id, element);
                  } else {
                    profileSelectButtonRefs.current.delete(profile.id);
                  }
                }}
                onSetDefault={() => handleSetDefault(profile.id)}
              />
            ))}
          </div>

          {selectedProfile ? (
            <SelectedProfileWorkbench
              bindCount={getBindCount(selectedProfile.id)}
              bindingsReady={conversationBindingsReady}
              defaultingId={defaultingId}
              profile={selectedProfile}
              profilesCount={profiles.length}
              onDelete={(trigger) => openDelete(selectedProfile, trigger)}
              onEdit={() => openEdit(selectedProfile)}
              onSetDefault={() => handleSetDefault(selectedProfile.id)}
            />
          ) : null}
        </div>
      )}

      <UserProfileEditorDialog
        open={dialogOpen}
        editing={!!editingId}
        form={form}
        saving={saving}
        statusMessage={dialogOpen ? message : null}
        onOpenChange={handleDialogOpenChange}
        onSave={handleSave}
        setForm={setForm}
      />

      <AlertDialog
        open={deleteTargetId !== null}
        onOpenChange={(open) => {
          if (!open && !deletingRef.current) {
            deleteRequestSeqRef.current += 1;
            deletingRef.current = false;
            setDeleting(false);
            setDeleteTargetId(null);
            setDeleteError("");
          }
        }}
      >
        <AlertDialogContent
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            const originalTrigger = deleteTriggerRef.current;
            const fallback = selectedProfile
              ? profileSelectButtonRefs.current.get(selectedProfile.id)
              : addProfileButtonRef.current;
            const focusTarget = originalTrigger?.isConnected && !originalTrigger.disabled
              ? originalTrigger
              : fallback ?? addProfileButtonRef.current;
            focusTarget?.focus();
            deleteTriggerRef.current = null;
          }}
        >
          <AlertDialogHeader>
            <AlertDialogTitle>{t("deleteProfile")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("deleteConfirm", { name: canonicalDeleteTarget?.username ?? "" })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          {deleteError ? (
            <ProfileInlineAlert title={t("deleteFailed")} detail={deleteError} />
          ) : null}
          <AlertDialogFooter>
            <AlertDialogCancel
              disabled={deleting}
              title={tc("cancel")}
              aria-label={tc("cancel")}
            >
              {tc("cancel")}
            </AlertDialogCancel>
            <AlertDialogAction
              onClick={(event) => {
                event.preventDefault();
                void handleDelete();
              }}
              disabled={deleting || !deleteTargetCanDelete}
              aria-busy={deleting}
              title={deleteActionTitle}
              aria-label={deleteActionTitle}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {deleting ? tc("deleting") : tc("confirm")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}

function ProfileCard({
  profile,
  profilesCount,
  bindCount,
  bindingsReady,
  defaultingId,
  isSelected,
  onEdit,
  onSelect,
  selectButtonRef,
  onSetDefault,
  onDelete,
}: {
  profile: UserProfile;
  profilesCount: number;
  bindCount: number;
  bindingsReady: boolean;
  defaultingId: string | null;
  isSelected: boolean;
  onEdit: () => void;
  onSelect: () => void;
  selectButtonRef: (element: HTMLButtonElement | null) => void;
  onSetDefault: () => void;
  onDelete: (trigger: HTMLButtonElement) => void;
}) {
  const t = useTranslations("userProfile");
  const profileName = profile.username.trim() || t("notProvided");
  const defaultChangePending = defaultingId !== null;
  const canDelete = bindingsReady
    && !defaultChangePending
    && !profile.is_default
    && profilesCount > 1
    && bindCount === 0;
  const editTitle = t("editProfileFor", { name: profileName });
  const selectTitle = t("selectProfileFor", { name: profileName });
  const setDefaultTitle = t("setDefaultFor", { name: profileName });
  const isDefaulting = defaultingId === profile.id;
  const defaultActionTitle = isDefaulting
    ? t("settingDefaultFor", { name: profileName })
    : setDefaultTitle;
  const deleteTitle = defaultChangePending
    ? t("cannotDeleteWhileSettingDefaultFor", { name: profileName })
    : !bindingsReady
      ? t("cannotDeleteBindingsUnknownFor", { name: profileName })
      : canDelete
        ? t("deleteProfileFor", { name: profileName })
        : t("cannotDeleteBoundFor", { name: profileName, count: bindCount });
  const avatarFallback = profile.username.trim().charAt(0).toUpperCase() || "?";

  return (
    <Card
      className={cn(
        "overflow-hidden rounded-xl border-border/60 bg-background shadow-none transition-colors hover:border-primary/20 hover:bg-background/96",
        isSelected && "border-border/70 bg-background/96",
      )}
    >
      <CardContent className="relative p-5">
        <button
          ref={selectButtonRef}
          type="button"
          className="absolute inset-0 z-0 rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
          aria-label={selectTitle}
          title={selectTitle}
          aria-pressed={isSelected}
          onClick={onSelect}
        />
        <div className="pointer-events-none absolute inset-x-0 top-0 h-24 bg-[radial-gradient(circle_at_top_right,rgba(148,163,184,0.08),transparent_58%)]" />
        <div className="pointer-events-none relative z-10 space-y-5">
          <div className="flex items-start justify-between gap-4">
            <div className="flex min-w-0 flex-1 items-start gap-4">
              <Avatar className="size-14 rounded-xl border border-border/70">
                <AvatarImage src={profile.avatar_url ?? undefined} alt={profile.username} />
                <AvatarFallback className="rounded-xl bg-primary/10 text-sm font-semibold text-primary">
                  {avatarFallback}
                </AvatarFallback>
              </Avatar>

              <div className="min-w-0 flex-1 space-y-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="truncate text-base font-semibold tracking-[0.01em]">
                    {profile.username}
                  </span>
                  {profile.is_default ? (
                    <Badge variant="secondary" className="rounded-full border border-border/60 bg-background px-2.5 text-[11px] text-foreground">
                      {t("default")}
                    </Badge>
                  ) : null}
                </div>
                <div className="rounded-lg border border-border/60 bg-background/85 px-3 py-2 text-sm leading-6 text-muted-foreground shadow-[inset_0_1px_0_rgba(255,255,255,0.35)]">
                  {profile.signature?.trim() ? profile.signature : <span className="italic">{t("notProvided")}</span>}
                </div>
                <div className="flex flex-wrap gap-2">
                  <Badge
                    variant="outline"
                    className="rounded-full border-border/70 bg-background/80 px-2.5 py-1 text-[11px] text-muted-foreground"
                    title={t("boundCount", { count: bindCount })}
                    aria-label={t("boundCount", { count: bindCount })}
                  >
                    {t("boundCount", { count: bindCount })}
                  </Badge>
                </div>
              </div>
            </div>

            <div className="pointer-events-auto flex shrink-0 items-center gap-1">
              <Button
                variant="ghost"
                size="icon"
                className="h-8 w-8 rounded-full"
                onClick={() => {
                  onEdit();
                }}
                title={editTitle}
                aria-label={editTitle}
              >
                <Pencil aria-hidden="true" className="size-3.5" />
              </Button>
              {!profile.is_default ? (
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-8 w-8 rounded-full"
                  onClick={() => {
                    onSetDefault();
                  }}
                  disabled={defaultingId !== null}
                  aria-busy={isDefaulting}
                  title={defaultActionTitle}
                  aria-label={defaultActionTitle}
                >
                  <Star aria-hidden="true" className="size-3.5" />
                </Button>
              ) : null}
              {!profile.is_default && profilesCount > 1 ? (
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-8 w-8 rounded-full text-destructive hover:text-destructive"
                  onClick={(event) => {
                    if (canDelete) onDelete(event.currentTarget);
                  }}
                  disabled={!canDelete}
                  title={deleteTitle}
                  aria-label={deleteTitle}
                >
                  <Trash2 aria-hidden="true" className="size-3.5" />
                </Button>
              ) : null}
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

function SelectedProfileWorkbench({
  profile,
  profilesCount,
  bindCount,
  bindingsReady,
  defaultingId,
  onEdit,
  onSetDefault,
  onDelete,
}: {
  profile: UserProfile;
  profilesCount: number;
  bindCount: number;
  bindingsReady: boolean;
  defaultingId: string | null;
  onEdit: () => void;
  onSetDefault: () => void;
  onDelete: (trigger: HTMLButtonElement) => void;
}) {
  const t = useTranslations("userProfile");
  const defaultChangePending = defaultingId !== null;
  const canDelete = bindingsReady
    && !defaultChangePending
    && !profile.is_default
    && profilesCount > 1
    && bindCount === 0;
  const profileName = profile.username.trim() || t("notProvided");
  const isDefaulting = defaultingId === profile.id;
  const editTitle = t("editProfileFor", { name: profileName });
  const defaultActionTitle = isDefaulting
    ? t("settingDefaultFor", { name: profileName })
    : t("setDefaultFor", { name: profileName });
  const deleteTitle = defaultChangePending
    ? t("cannotDeleteWhileSettingDefaultFor", { name: profileName })
    : !bindingsReady
      ? t("cannotDeleteBindingsUnknownFor", { name: profileName })
      : canDelete
        ? t("deleteProfileFor", { name: profileName })
        : t("cannotDeleteBoundFor", { name: profileName, count: bindCount });

  return (
        <Card className="overflow-hidden rounded-xl border-border/60 bg-background/96 shadow-none">
      <CardContent className="space-y-6 p-6">
        <div className="space-y-4">
          <div className="flex items-start gap-4">
            <Avatar className="size-16 rounded-xl border border-border/60">
              <AvatarImage src={profile.avatar_url ?? undefined} alt={profile.username} />
              <AvatarFallback className="rounded-xl bg-primary/10 text-base font-semibold text-primary">
                {profile.username.trim().charAt(0).toUpperCase() || "?"}
              </AvatarFallback>
            </Avatar>
            <div className="min-w-0 flex-1 space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-lg font-semibold tracking-tight text-foreground">{profile.username}</h3>
                {profile.is_default ? (
                  <Badge variant="secondary" className="rounded-full border border-border/60 bg-background px-2.5 text-[11px] text-foreground">
                    {t("default")}
                  </Badge>
                ) : null}
              </div>
            </div>
          </div>
          <div className="rounded-lg border border-border/60 bg-background/92 px-4 py-4 text-sm leading-6 text-muted-foreground">
            {profile.signature?.trim() ? profile.signature : <span className="italic">{t("notProvided")}</span>}
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <ProfileSection
            icon={<CalendarDays aria-hidden="true" className="size-3.5" />}
            label={t("birthday")}
            content={profile.birthday}
            emptyText={t("notProvided")}
          />
          <ProfileSection
            icon={<MessageSquareQuote aria-hidden="true" className="size-3.5" />}
            label={t("signature")}
            content={profile.signature}
            emptyText={t("notProvided")}
          />
        </div>

        <ProfileSection
          icon={<UserRound aria-hidden="true" className="size-3.5" />}
          label={t("persona")}
          content={profile.persona}
          emptyText={t("notProvided")}
          multiline
        />

        <div className="flex flex-wrap gap-2">
          <Button onClick={onEdit} className="rounded-lg px-4" title={editTitle}>
            <Pencil aria-hidden="true" className="size-4" />
            {t("editProfile")}
          </Button>
          {!profile.is_default ? (
            <Button
              variant="outline"
              onClick={onSetDefault}
              disabled={defaultingId !== null}
              aria-busy={isDefaulting}
              title={defaultActionTitle}
              className="rounded-lg px-4"
            >
              <Star aria-hidden="true" className="size-4" />
              {isDefaulting ? t("settingDefault") : t("setDefault")}
            </Button>
          ) : null}
          {!profile.is_default && profilesCount > 1 ? (
            <Button
              variant="outline"
              onClick={(event) => onDelete(event.currentTarget)}
              disabled={!canDelete}
              title={deleteTitle}
              aria-label={deleteTitle}
              className="rounded-lg px-4 text-destructive hover:text-destructive"
            >
              <Trash2 aria-hidden="true" className="size-4" />
              {t("deleteProfile")}
            </Button>
          ) : null}
        </div>
      </CardContent>
    </Card>
  );
}

function ProfileSection({
  icon,
  label,
  content,
  emptyText,
  multiline = false,
}: {
  icon: React.ReactNode;
  label: string;
  content: string | null;
  emptyText: string;
  multiline?: boolean;
}) {
  const hasContent = !!content?.trim();

  return (
    <div className="rounded-lg border border-border/60 bg-background/80 px-4 py-3 shadow-[inset_0_1px_0_rgba(255,255,255,0.35)] backdrop-blur-sm">
      <div className="mb-2 flex items-center gap-2 text-[11px] font-medium tracking-[0.12em] text-muted-foreground">
        {icon}
        <span>{label}</span>
      </div>
      <div
        className={
          multiline
            ? "whitespace-pre-wrap break-words text-sm leading-6 text-foreground"
            : "break-words text-sm leading-6 text-foreground"
        }
      >
        {hasContent ? content : <span className="italic text-muted-foreground">{emptyText}</span>}
      </div>
    </div>
  );
}
