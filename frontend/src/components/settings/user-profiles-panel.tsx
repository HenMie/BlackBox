"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { Info, Pencil, Plus, Star, Trash2 } from "lucide-react";
import { useChatStore } from "@/stores/chat-store";
import { SettingsPanelIntro } from "@/components/settings/settings-panel-layout";
import { EMPTY_USER_PROFILE_FORM, UserProfileEditorDialog, type UserProfileFormState } from "@/components/settings/user-profile-editor-dialog";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useUserProfiles, type UserProfile } from "@/hooks/use-user-profiles";

export function UserProfilesPanel() {
  const t = useTranslations("userProfile");
  const tc = useTranslations("common");
  const ts = useTranslations("settings");
  const { profiles, loading, create, update, remove, setDefault } = useUserProfiles();
  const conversations = useChatStore((state) => state.conversations);
  const loadConversations = useChatStore((state) => state.loadConversations);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<UserProfileFormState>(EMPTY_USER_PROFILE_FORM);
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<UserProfile | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  useEffect(() => {
    void loadConversations("all");
  }, [loadConversations]);

  function getBindCount(profileId: string) {
    return conversations.filter((conversation) => conversation.user_profile_id === profileId).length;
  }

  function openCreate() {
    setEditingId(null);
    setForm(EMPTY_USER_PROFILE_FORM);
    setMessage(null);
    setDialogOpen(true);
  }

  function openEdit(profile: UserProfile) {
    setEditingId(profile.id);
    setForm({
      name: profile.name,
      username: profile.username,
      avatar_url: profile.avatar_url ?? "",
      persona: profile.persona ?? "",
      signature: profile.signature ?? "",
      birthday: profile.birthday ?? "",
    });
    setMessage(null);
    setDialogOpen(true);
  }

  async function handleSave() {
    setSaving(true);
    setMessage(null);
    const body: Record<string, unknown> = {
      name: form.name,
      username: form.username,
      avatar_url: form.avatar_url || null,
      persona: form.persona || null,
      signature: form.signature || null,
      birthday: form.birthday || null,
    };
    try {
      if (editingId) {
        await update(editingId, body as Partial<UserProfile>);
        setMessage({ type: "success", text: t("saveSuccess") });
      } else {
        await create(body as Partial<UserProfile>);
        setMessage({ type: "success", text: t("createSuccess") });
      }
      setDialogOpen(false);
    } catch {
      setMessage({ type: "error", text: t("saveFailed") });
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await remove(deleteTarget.id);
      setMessage({ type: "success", text: t("deleteSuccess") });
    } catch {
      setMessage({ type: "error", text: t("deleteFailed") });
    } finally {
      setDeleting(false);
      setDeleteTarget(null);
    }
  }

  async function handleSetDefault(profileId: string) {
    try {
      await setDefault(profileId);
    } catch {
      setMessage({ type: "error", text: t("saveFailed") });
    }
  }

  return (
    <div className="space-y-6">
      <SettingsPanelIntro
        title={ts("userProfiles")}
        description={ts("userProfilesDesc")}
        action={
          <Button onClick={openCreate}>
            <Plus className="mr-1 size-4" />
            {t("addProfile")}
          </Button>
        }
      />

      <div className="flex items-start gap-2 rounded-[24px] border border-blue-200 bg-blue-50 p-4 text-sm text-blue-800 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-300">
        <Info className="mt-0.5 size-4 shrink-0" />
        <span>
          {t("variableHint")}：<code className="text-xs">{"{{user.username}}"}</code>
          {"、"}
          <code className="text-xs">{"{{user.persona}}"}</code>
          {"、"}
          <code className="text-xs">{"{{user.signature}}"}</code>
          {"、"}
          <code className="text-xs">{"{{user.birthday}}"}</code>
        </span>
      </div>

      {message ? (
        <p className={message.type === "success" ? "text-sm text-green-600" : "text-sm text-destructive"}>
          {message.text}
        </p>
      ) : null}

      {loading ? (
        <p className="text-sm text-muted-foreground">{tc("loading")}</p>
      ) : profiles.length === 0 ? (
        <div className="rounded-[28px] border border-dashed px-6 py-10 text-center text-sm text-muted-foreground">
          {t("noProfiles")}
        </div>
      ) : (
        <div className="grid gap-3 xl:grid-cols-2">
          {profiles.map((profile) => (
            <ProfileCard
              key={profile.id}
              bindCount={getBindCount(profile.id)}
              profile={profile}
              profilesCount={profiles.length}
              onDelete={() => setDeleteTarget(profile)}
              onEdit={() => openEdit(profile)}
              onSetDefault={() => handleSetDefault(profile.id)}
            />
          ))}
        </div>
      )}

      <UserProfileEditorDialog
        open={dialogOpen}
        editing={!!editingId}
        form={form}
        saving={saving}
        onOpenChange={setDialogOpen}
        onSave={handleSave}
        setForm={setForm}
      />

      <AlertDialog open={!!deleteTarget} onOpenChange={(open) => !open && setDeleteTarget(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("deleteProfile")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("deleteConfirm", { name: deleteTarget?.name ?? "" })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{tc("cancel")}</AlertDialogCancel>
            <AlertDialogAction
              onClick={handleDelete}
              disabled={deleting}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {deleting ? "..." : tc("confirm")}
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
  onEdit,
  onSetDefault,
  onDelete,
}: {
  profile: UserProfile;
  profilesCount: number;
  bindCount: number;
  onEdit: () => void;
  onSetDefault: () => void;
  onDelete: () => void;
}) {
  const t = useTranslations("userProfile");
  const canDelete = !profile.is_default && profilesCount > 1 && bindCount === 0;
  const deleteTitle = canDelete
    ? t("deleteProfile")
    : t("cannotDeleteBound", { count: bindCount });

  return (
    <Card className="rounded-[24px] border-border/60 shadow-sm">
      <CardContent className="p-4">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0 flex-1 space-y-1">
            <div className="flex items-center gap-2">
              <span className="truncate font-medium">{profile.name}</span>
              {profile.is_default ? (
                <Badge variant="secondary" className="text-xs">
                  {t("default")}
                </Badge>
              ) : null}
            </div>
            <p className="text-sm text-muted-foreground">{profile.username}</p>
            {profile.signature ? (
              <p className="truncate text-xs text-muted-foreground">
                {profile.signature}
              </p>
            ) : null}
            {profile.birthday ? (
              <p className="text-xs text-muted-foreground">{profile.birthday}</p>
            ) : null}
          </div>

          <div className="flex shrink-0 items-center gap-1">
            <Button variant="ghost" size="icon" className="h-8 w-8" onClick={onEdit}>
              <Pencil className="size-3.5" />
            </Button>
            {!profile.is_default ? (
              <Button
                variant="ghost"
                size="icon"
                className="h-8 w-8"
                onClick={onSetDefault}
                title={t("setDefault")}
              >
                <Star className="size-3.5" />
              </Button>
            ) : null}
            {!profile.is_default && profilesCount > 1 ? (
              <Button
                variant="ghost"
                size="icon"
                className="h-8 w-8 text-destructive hover:text-destructive"
                onClick={() => canDelete && onDelete()}
                disabled={!canDelete}
                title={deleteTitle}
              >
                <Trash2 className="size-3.5" />
              </Button>
            ) : null}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
