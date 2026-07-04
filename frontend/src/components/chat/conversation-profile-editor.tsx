"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import {
  EMPTY_USER_PROFILE_FORM,
  UserProfileEditorDialog,
  type UserProfileFormState,
} from "@/components/settings/user-profile-editor-dialog";
import { useUserProfiles, type UserProfile } from "@/hooks/use-user-profiles";

interface ConversationProfileEditorProps {
  profileId: string | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSaved?: () => void | Promise<void>;
}

function mapProfileToForm(profile: UserProfile): UserProfileFormState {
  return {
    username: profile.username,
    avatar_url: profile.avatar_url ?? "",
    persona: profile.persona ?? "",
    signature: profile.signature ?? "",
    birthday: profile.birthday ?? "",
  };
}

export function ConversationProfileEditor({
  profileId,
  open,
  onOpenChange,
  onSaved,
}: ConversationProfileEditorProps) {
  const t = useTranslations("userProfile");
  const { profiles, update } = useUserProfiles();
  const [form, setForm] = useState<UserProfileFormState>(EMPTY_USER_PROFILE_FORM);
  const [saving, setSaving] = useState(false);
  const [initializedProfileId, setInitializedProfileId] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const profileIdRef = useRef(profileId);
  const saveRequestSeqRef = useRef(0);

  const currentProfile = useMemo(
    () => (profileId ? profiles.find((profile) => profile.id === profileId) ?? null : null),
    [profileId, profiles],
  );

  useEffect(() => {
    profileIdRef.current = profileId;
    saveRequestSeqRef.current += 1;
    setSaving(false);
    setStatusMessage(null);
  }, [open, profileId]);

  useEffect(() => {
    if (!open) {
      setForm(EMPTY_USER_PROFILE_FORM);
      setInitializedProfileId(null);
      setStatusMessage(null);
      return;
    }

    if (currentProfile && initializedProfileId !== currentProfile.id) {
      setForm(mapProfileToForm(currentProfile));
      setInitializedProfileId(currentProfile.id);
      setStatusMessage(null);
    }
  }, [currentProfile, initializedProfileId, open]);

  const handleSave = useCallback(async () => {
    if (!profileId) return;
    const requestProfileId = profileId;
    const requestSeq = saveRequestSeqRef.current + 1;
    saveRequestSeqRef.current = requestSeq;

    const body: Partial<UserProfile> = {
      username: form.username,
      avatar_url: form.avatar_url || null,
      persona: form.persona || null,
      signature: form.signature || null,
      birthday: form.birthday || null,
    };

    setSaving(true);
    setStatusMessage(null);
    try {
      await update(requestProfileId, body);
      if (
        saveRequestSeqRef.current !== requestSeq ||
        profileIdRef.current !== requestProfileId
      ) return;
      await onSaved?.();
      if (
        saveRequestSeqRef.current !== requestSeq ||
        profileIdRef.current !== requestProfileId
      ) return;
      onOpenChange(false);
    } catch (error) {
      if (
        saveRequestSeqRef.current !== requestSeq ||
        profileIdRef.current !== requestProfileId
      ) return;
      const text =
        error instanceof Error && error.message.trim()
          ? error.message
          : t("saveFailed");
      setStatusMessage({ type: "error", text });
    } finally {
      if (
        saveRequestSeqRef.current === requestSeq &&
        profileIdRef.current === requestProfileId
      ) {
        setSaving(false);
      }
    }
  }, [form, onOpenChange, onSaved, profileId, t, update]);

  if (!open || !profileId || !currentProfile) {
    return null;
  }

  return (
    <UserProfileEditorDialog
      open={open}
      editing
      form={form}
      saving={saving}
      statusMessage={statusMessage}
      onOpenChange={onOpenChange}
      onSave={handleSave}
      setForm={setForm}
    />
  );
}
