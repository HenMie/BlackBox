"use client";

import type { Dispatch, ReactNode, SetStateAction } from "react";
import { useTranslations } from "next-intl";
import { AvatarUploader } from "@/components/avatar-uploader";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";

export interface UserProfileFormState {
  name: string;
  username: string;
  avatar_url: string;
  persona: string;
  signature: string;
  birthday: string;
}

export const EMPTY_USER_PROFILE_FORM: UserProfileFormState = {
  name: "",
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
  onOpenChange: (open: boolean) => void;
  onSave: () => void;
  setForm: Dispatch<SetStateAction<UserProfileFormState>>;
}

export function UserProfileEditorDialog({
  open,
  editing,
  form,
  saving,
  onOpenChange,
  onSave,
  setForm,
}: UserProfileEditorDialogProps) {
  const t = useTranslations("userProfile");
  const tc = useTranslations("common");

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="!flex max-h-[90vh] overflow-hidden sm:max-w-lg !flex-col">
        <DialogHeader>
          <DialogTitle>{editing ? t("editProfile") : t("addProfile")}</DialogTitle>
        </DialogHeader>
        <div className="flex-1 space-y-4 overflow-y-auto pr-1">
          <div className="flex justify-center">
            <AvatarUploader
              currentAvatarUrl={form.avatar_url || null}
              name={form.name}
              onAvatarChange={(url) => setForm((value) => ({ ...value, avatar_url: url }))}
            />
          </div>
          <FormField label={t("name")}>
            <Input
              value={form.name}
              onChange={(event) => setForm((value) => ({ ...value, name: event.target.value }))}
              placeholder={t("namePlaceholder")}
              maxLength={50}
            />
          </FormField>
          <FormField label={t("username")}>
            <Input
              value={form.username}
              onChange={(event) =>
                setForm((value) => ({ ...value, username: event.target.value }))
              }
              placeholder={t("usernamePlaceholder")}
              maxLength={50}
            />
          </FormField>
          <FormField label={t("persona")}>
            <Textarea
              value={form.persona}
              onChange={(event) => setForm((value) => ({ ...value, persona: event.target.value }))}
              placeholder={t("personaPlaceholder")}
              rows={4}
              className="min-h-24 max-h-40 resize-y overflow-y-auto [field-sizing:fixed]"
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
            />
          </FormField>
          <FormField label={t("birthday")}>
            <Input
              type="date"
              value={form.birthday}
              onChange={(event) => setForm((value) => ({ ...value, birthday: event.target.value }))}
            />
          </FormField>
        </div>
        <Separator />
        <DialogFooter className="shrink-0">
          <Button variant="outline" onClick={() => onOpenChange(false)} disabled={saving}>
            {tc("cancel")}
          </Button>
          <Button
            onClick={onSave}
            disabled={saving || !form.name.trim() || !form.username.trim()}
          >
            {saving ? tc("saving") : editing ? tc("save") : tc("create")}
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
