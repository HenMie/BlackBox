"use client";

import { useId, type Dispatch, type ReactNode, type SetStateAction } from "react";
import { Loader2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { AvatarUploader } from "@/components/avatar-uploader";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";

export interface UserProfileFormState {
  username: string;
  avatar_url: string;
  persona: string;
  signature: string;
  birthday: string;
}

export const EMPTY_USER_PROFILE_FORM: UserProfileFormState = {
  username: "",
  avatar_url: "",
  persona: "",
  signature: "",
  birthday: "",
};

interface UserProfileEditorDialogProps {
  open: boolean;
  editing: boolean;
  form: UserProfileFormState;
  saving: boolean;
  statusMessage?: {
    type: "success" | "error";
    title?: string;
    text: string;
  } | null;
  onOpenChange: (open: boolean) => void;
  onSave: () => void;
  setForm: Dispatch<SetStateAction<UserProfileFormState>>;
}

function ProfileEditorInlineAlert({ title, detail }: { title: string; detail: string }) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-live="assertive"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
    >
      <p id={titleId} className="font-medium">{title}</p>
      <p id={detailId}>{detail}</p>
    </div>
  );
}

export function UserProfileEditorDialog({
  open,
  editing,
  form,
  saving,
  statusMessage,
  onOpenChange,
  onSave,
  setForm,
}: UserProfileEditorDialogProps) {
  const t = useTranslations("userProfile");
  const tc = useTranslations("common");
  const saveButtonLabel = saving ? tc("saving") : editing ? tc("save") : tc("create");

  function handleOpenChange(nextOpen: boolean) {
    if (!nextOpen && saving) return;
    onOpenChange(nextOpen);
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent
        className="!flex max-h-[90vh] overflow-hidden sm:max-w-lg !flex-col"
        showCloseButton={!saving}
      >
        <DialogHeader>
          <DialogTitle>{editing ? t("editProfile") : t("addProfile")}</DialogTitle>
          <DialogDescription className="sr-only">
            {editing ? t("editProfile") : t("addProfile")}
          </DialogDescription>
        </DialogHeader>
        <div className="flex-1 space-y-4 overflow-y-auto pr-1">
          <div className="flex justify-center">
            <AvatarUploader
              currentAvatarUrl={form.avatar_url || null}
              name={form.username}
              onAvatarChange={(url) => setForm((value) => ({ ...value, avatar_url: url }))}
            />
          </div>
          <FormField label={t("username")}>
            <Input
              value={form.username}
              onChange={(event) =>
                setForm((value) => ({ ...value, username: event.target.value }))
              }
              placeholder={t("usernamePlaceholder")}
              maxLength={100}
              aria-label={t("username")}
              title={t("username")}
            />
          </FormField>
          <FormField label={t("persona")}>
            <Textarea
              value={form.persona}
              onChange={(event) => setForm((value) => ({ ...value, persona: event.target.value }))}
              placeholder={t("personaPlaceholder")}
              rows={4}
              className="min-h-24 max-h-40 resize-y overflow-y-auto [field-sizing:fixed]"
              aria-label={t("persona")}
              title={t("persona")}
            />
          </FormField>
          <FormField label={t("signature")}>
            <Input
              value={form.signature}
              onChange={(event) =>
                setForm((value) => ({ ...value, signature: event.target.value }))
              }
              placeholder={t("signaturePlaceholder")}
              maxLength={200}
              aria-label={t("signature")}
              title={t("signature")}
            />
          </FormField>
          <FormField label={t("birthday")}>
            <Input
              type="date"
              value={form.birthday}
              onChange={(event) => setForm((value) => ({ ...value, birthday: event.target.value }))}
              aria-label={t("birthday")}
              title={t("birthday")}
            />
          </FormField>
        </div>
        <Separator />
        {statusMessage?.type === "error" ? (
          <ProfileEditorInlineAlert
            title={statusMessage.title ?? t("saveFailed")}
            detail={statusMessage.text}
          />
        ) : statusMessage ? (
          <p
            role="status"
            aria-live="polite"
            className="px-1 text-sm text-green-600"
          >
            {statusMessage.text}
          </p>
        ) : null}
        <DialogFooter className="shrink-0">
          <Button
            type="button"
            variant="outline"
            onClick={() => handleOpenChange(false)}
            disabled={saving}
            aria-label={tc("cancel")}
            title={tc("cancel")}
          >
            {tc("cancel")}
          </Button>
          <Button
            type="button"
            onClick={onSave}
            disabled={saving || !form.username.trim()}
            aria-busy={saving ? "true" : undefined}
            aria-live={saving ? "polite" : undefined}
            aria-atomic={saving ? "true" : undefined}
            aria-label={saveButtonLabel}
            title={saveButtonLabel}
            className="gap-1.5"
          >
            {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
            {saveButtonLabel}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function FormField({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <div className="space-y-1">
      <Label>{label}</Label>
      {children}
    </div>
  );
}
