"use client";

import type { Dispatch, ReactNode, SetStateAction } from "react";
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
    text: string;
  } | null;
  onOpenChange: (open: boolean) => void;
  onSave: () => void;
  setForm: Dispatch<SetStateAction<UserProfileFormState>>;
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

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="!flex max-h-[90vh] overflow-hidden sm:max-w-lg !flex-col">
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
            />
          </FormField>
          <FormField label={t("birthday")}>
            <Input
              type="date"
              value={form.birthday}
              onChange={(event) => setForm((value) => ({ ...value, birthday: event.target.value }))}
              aria-label={t("birthday")}
            />
          </FormField>
        </div>
        <Separator />
        {statusMessage ? (
          <p
            role={statusMessage.type === "error" ? "alert" : "status"}
            aria-live={statusMessage.type === "error" ? "assertive" : "polite"}
            className={
              statusMessage.type === "success"
                ? "px-1 text-sm text-green-600"
                : "px-1 text-sm text-destructive"
            }
          >
            {statusMessage.text}
          </p>
        ) : null}
        <DialogFooter className="shrink-0">
          <Button
            type="button"
            variant="outline"
            onClick={() => onOpenChange(false)}
            disabled={saving}
            title={tc("cancel")}
          >
            {tc("cancel")}
          </Button>
          <Button
            type="button"
            onClick={onSave}
            disabled={saving || !form.username.trim()}
            aria-busy={saving}
            title={saveButtonLabel}
          >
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
