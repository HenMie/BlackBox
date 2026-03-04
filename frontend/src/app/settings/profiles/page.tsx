"use client";

import { useState, useEffect } from "react";
import { useTranslations } from "next-intl";
import { ArrowLeft, Info, Pencil, Plus, Star, Trash2 } from "lucide-react";
import Link from "next/link";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { AppLayout } from "@/components/app-layout";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { useUserProfiles, type UserProfile } from "@/hooks/use-user-profiles";
import { useChatStore } from "@/stores/chat-store";
import { AvatarUploader } from "@/components/avatar-uploader";

interface FormState {
  name: string;
  username: string;
  avatar_url: string;
  persona: string;
  signature: string;
  birthday: string;
}

const emptyForm: FormState = {
  name: "",
  username: "",
  avatar_url: "",
  persona: "",
  signature: "",
  birthday: "",
};

export default function UserProfilesPage() {
  const t = useTranslations("userProfile");
  const tc = useTranslations("common");
  const ts = useTranslations("settings");
  const authed = useAuthGuard();

  const { profiles, loading, create, update, remove, setDefault } =
    useUserProfiles();
  const conversations = useChatStore((s) => s.conversations);
  const loadConversations = useChatStore((s) => s.loadConversations);

  // Load conversations to check profile bindings
  useEffect(() => { void loadConversations("all"); }, [loadConversations]);

  const getBindCount = (profileId: string) =>
    conversations.filter((c) => c.user_profile_id === profileId).length;

  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<UserProfile | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [msg, setMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const openCreate = () => {
    setEditingId(null);
    setForm(emptyForm);
    setMsg(null);
    setDialogOpen(true);
  };

  const openEdit = (profile: UserProfile) => {
    setEditingId(profile.id);
    setForm({
      name: profile.name,
      username: profile.username,
      avatar_url: profile.avatar_url ?? "",
      persona: profile.persona ?? "",
      signature: profile.signature ?? "",
      birthday: profile.birthday ?? "",
    });
    setMsg(null);
    setDialogOpen(true);
  };

  const handleSave = async () => {
    setSaving(true);
    setMsg(null);
    try {
      const body: Record<string, unknown> = {
        name: form.name,
        username: form.username,
        avatar_url: form.avatar_url || null,
        persona: form.persona || null,
        signature: form.signature || null,
        birthday: form.birthday || null,
      };

      if (editingId) {
        await update(editingId, body as Partial<UserProfile>);
        setMsg({ type: "success", text: t("saveSuccess") });
      } else {
        await create(body as Partial<UserProfile>);
        setMsg({ type: "success", text: t("createSuccess") });
      }
      setDialogOpen(false);
    } catch {
      setMsg({ type: "error", text: t("saveFailed") });
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await remove(deleteTarget.id);
      setMsg({ type: "success", text: t("deleteSuccess") });
    } catch {
      setMsg({ type: "error", text: t("deleteFailed") });
    } finally {
      setDeleting(false);
      setDeleteTarget(null);
    }
  };

  const handleSetDefault = async (id: string) => {
    try {
      await setDefault(id);
    } catch {
      // silent
    }
  };

  if (!authed) return null;

  return (
    <AppLayout>
        <div className="flex h-full flex-col">
          {/* Header */}
          <div className="flex items-center gap-3 border-b px-4 pt-4 pb-3 shrink-0">
            <Link href="/settings">
              <Button variant="ghost" size="icon" className="h-8 w-8">
                <ArrowLeft className="h-4 w-4" />
              </Button>
            </Link>
            <div className="flex flex-1 items-center gap-1.5">
              <span className="text-sm text-muted-foreground">
                {ts("title")} /
              </span>
              <h1 className="text-xl font-bold">{t("title")}</h1>
            </div>
            <Button size="sm" onClick={openCreate}>
              <Plus className="size-4 mr-1" />
              {t("addProfile")}
            </Button>
          </div>

          {/* Content */}
          <div className="flex-1 overflow-y-auto">
            <div className="mx-auto max-w-2xl space-y-4 p-4 md:p-6">
              {/* Variable hint */}
              <div className="flex items-start gap-2 rounded-xl border border-blue-200 bg-blue-50 p-3 text-sm text-blue-800 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-300">
                <Info className="size-4 mt-0.5 shrink-0" />
                <span>{t("variableHint")}{"："}<code className="text-xs">{"{{user.username}}"}</code>{"、"}<code className="text-xs">{"{{user.persona}}"}</code>{"、"}<code className="text-xs">{"{{user.signature}}"}</code>{"、"}<code className="text-xs">{"{{user.birthday}}"}</code></span>
              </div>

              {/* Status message */}
              {msg && (
                <p
                  className={`text-sm ${
                    msg.type === "success"
                      ? "text-green-600"
                      : "text-destructive"
                  }`}
                >
                  {msg.text}
                </p>
              )}

              {/* Loading */}
              {loading ? (
                <p className="text-sm text-muted-foreground">{tc("loading")}</p>
              ) : profiles.length === 0 ? (
                <p className="py-8 text-center text-sm text-muted-foreground">
                  {t("noProfiles")}
                </p>
              ) : (
                /* Profile cards */
                <div className="space-y-3">
                  {profiles.map((profile) => (
                    <Card key={profile.id} className="rounded-xl">
                      <CardContent className="p-4">
                        <div className="flex items-start justify-between gap-3">
                          <div className="min-w-0 flex-1 space-y-1">
                            <div className="flex items-center gap-2">
                              <span className="font-medium truncate">
                                {profile.name}
                              </span>
                              {profile.is_default && (
                                <Badge variant="secondary" className="text-xs">
                                  {t("default")}
                                </Badge>
                              )}
                            </div>
                            <p className="text-sm text-muted-foreground">
                              {profile.username}
                            </p>
                            {profile.signature && (
                              <p className="text-xs text-muted-foreground truncate">
                                {profile.signature}
                              </p>
                            )}
                            {profile.birthday && (
                              <p className="text-xs text-muted-foreground">
                                {profile.birthday}
                              </p>
                            )}
                          </div>

                          <div className="flex shrink-0 items-center gap-1">
                            <Button
                              variant="ghost"
                              size="icon"
                              className="h-8 w-8"
                              onClick={() => openEdit(profile)}
                            >
                              <Pencil className="size-3.5" />
                            </Button>
                            {!profile.is_default && (
                              <Button
                                variant="ghost"
                                size="icon"
                                className="h-8 w-8"
                                onClick={() => handleSetDefault(profile.id)}
                                title={t("setDefault")}
                              >
                                <Star className="size-3.5" />
                              </Button>
                            )}
                            {!profile.is_default && profiles.length > 1 && (
                              (() => {
                                const bindCount = getBindCount(profile.id);
                                const canDelete = bindCount === 0;
                                return (
                                  <Button
                                    variant="ghost"
                                    size="icon"
                                    className="h-8 w-8 text-destructive hover:text-destructive"
                                    onClick={() => canDelete && setDeleteTarget(profile)}
                                    disabled={!canDelete}
                                    title={canDelete ? t("deleteProfile") : t("cannotDeleteBound", { count: bindCount })}
                                  >
                                    <Trash2 className="size-3.5" />
                                  </Button>
                                );
                              })()
                            )}
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Create / Edit Dialog */}
        <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
          <DialogContent className="sm:max-w-lg max-h-[90vh] overflow-hidden !flex !flex-col">
            <DialogHeader>
              <DialogTitle>
                {editingId ? t("editProfile") : t("addProfile")}
              </DialogTitle>
              <DialogDescription />
            </DialogHeader>

            <div className="space-y-4 flex-1 overflow-y-auto pr-1">
              <div className="flex justify-center">
                <AvatarUploader
                  currentAvatarUrl={form.avatar_url || null}
                  name={form.name}
                  onAvatarChange={(url) =>
                    setForm((f) => ({ ...f, avatar_url: url }))
                  }
                />
              </div>

              <div className="space-y-1">
                <Label>{t("name")}</Label>
                <Input
                  value={form.name}
                  onChange={(e) =>
                    setForm((f) => ({ ...f, name: e.target.value }))
                  }
                  placeholder={t("namePlaceholder")}
                  maxLength={50}
                />
              </div>

              <div className="space-y-1">
                <Label>{t("username")}</Label>
                <Input
                  value={form.username}
                  onChange={(e) =>
                    setForm((f) => ({ ...f, username: e.target.value }))
                  }
                  placeholder={t("usernamePlaceholder")}
                  maxLength={50}
                />
              </div>

              <div className="space-y-1">
                <Label>{t("persona")}</Label>
                <Textarea
                  value={form.persona}
                  onChange={(e) =>
                    setForm((f) => ({ ...f, persona: e.target.value }))
                  }
                  placeholder={t("personaPlaceholder")}
                  rows={4}
                  className="min-h-24 max-h-40 overflow-y-auto resize-y [field-sizing:fixed]"
                />
              </div>

              <div className="space-y-1">
                <Label>{t("signature")}</Label>
                <Input
                  value={form.signature}
                  onChange={(e) =>
                    setForm((f) => ({ ...f, signature: e.target.value }))
                  }
                  placeholder={t("signaturePlaceholder")}
                  maxLength={200}
                />
              </div>

              <div className="space-y-1">
                <Label>{t("birthday")}</Label>
                <Input
                  type="date"
                  value={form.birthday}
                  onChange={(e) =>
                    setForm((f) => ({ ...f, birthday: e.target.value }))
                  }
                />
              </div>
            </div>

            <Separator />

            <DialogFooter className="shrink-0">
              <Button
                variant="outline"
                onClick={() => setDialogOpen(false)}
                disabled={saving}
              >
                {tc("cancel")}
              </Button>
              <Button
                onClick={handleSave}
                disabled={saving || !form.name.trim() || !form.username.trim()}
              >
                {saving
                  ? tc("saving")
                  : editingId
                    ? tc("save")
                    : tc("create")}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        {/* Delete Confirmation */}
        <AlertDialog
          open={!!deleteTarget}
          onOpenChange={(open) => !open && setDeleteTarget(null)}
        >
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
    </AppLayout>
  );
}
