"use client";

import { useId, useState } from "react";
import { useTranslations } from "next-intl";
import { Settings } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AvatarUploader } from "@/components/avatar-uploader";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from "@/components/ui/dialog";
import { ApiError, api } from "@/lib/api";
import type { Character } from "@/hooks/use-characters";

interface CharacterDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  character?: Character | null;
  onSaved: () => void;
  onOpenCharacterSettings?: (characterId: string) => void;
  onCreateFirstConversation?: (characterId: string) => void;
}

function resolveCharacterDialogErrorMessage(error: unknown, fallback: string) {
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

interface CharacterDialogErrorState {
  readonly title: string;
  readonly message: string;
}

export function CharacterDialog({
  open,
  onOpenChange,
  character,
  onSaved,
  onOpenCharacterSettings,
  onCreateFirstConversation,
}: CharacterDialogProps) {
  const isEdit = !!character;
  const [name, setName] = useState(character?.name ?? "");
  const [avatarUrl, setAvatarUrl] = useState(character?.avatar_url ?? "");
  const [error, setError] = useState<CharacterDialogErrorState | null>(null);
  const [loading, setLoading] = useState(false);
  const [createdId, setCreatedId] = useState<string | null>(null);
  const errorTitleId = useId();
  const errorDetailId = useId();
  const t = useTranslations("character");
  const tc = useTranslations("common");

  // Reset form when dialog opens with different character
  const resetForm = () => {
    setName(character?.name ?? "");
    setAvatarUrl(character?.avatar_url ?? "");
    setError(null);
    setCreatedId(null);
  };

  const handleDialogOpenChange = (nextOpen: boolean) => {
    if (!nextOpen && loading) return;
    if (nextOpen) resetForm();
    onOpenChange(nextOpen);
  };

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (loading) return;

    setError(null);
    setLoading(true);

    try {
      if (isEdit) {
        await api(`/v1/characters/${character.id}`, {
          method: "PATCH",
          body: JSON.stringify({
            name,
            avatar_url: avatarUrl || null,
          }),
        });
      } else {
        const created = await api<Character>("/v1/characters", {
          method: "POST",
          body: JSON.stringify({
            name,
            avatar_url: avatarUrl || null,
          }),
        });
        setCreatedId(created.id);
      }
      onSaved();
      if (isEdit) {
        onOpenChange(false);
      }
    } catch (submitError) {
      const title = isEdit ? t("saveFailed") : tc("createFailed");
      setError({
        title,
        message: resolveCharacterDialogErrorMessage(submitError, title),
      });
    } finally {
      setLoading(false);
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={handleDialogOpenChange}
    >
      <DialogContent className="sm:max-w-md" showCloseButton={!loading}>
        <DialogHeader>
          <DialogTitle>{isEdit ? t("editCharacter") : t("newCharacter")}</DialogTitle>
          <DialogDescription className="sr-only">
            {isEdit ? t("editCharacter") : t("newCharacter")}
          </DialogDescription>
        </DialogHeader>
        {createdId ? (
          <div className="space-y-5 py-2">
            <p
              role="status"
              aria-label={t("createSuccess")}
              className="text-sm text-green-600 dark:text-green-400"
            >
              {t("createSuccess")}
            </p>
            <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
              <Button
                variant="outline"
                className="cursor-pointer"
                onClick={() => onOpenChange(false)}
              >
                {tc("close")}
              </Button>
              {(onCreateFirstConversation || onOpenCharacterSettings) && (
                <Button
                  className="cursor-pointer"
                  onClick={() => {
                    onOpenChange(false);
                    if (onCreateFirstConversation) {
                      onCreateFirstConversation(createdId);
                      return;
                    }
                    onOpenCharacterSettings?.(createdId);
                  }}
                >
                  <Settings className="size-4 mr-1.5" />
                  {onCreateFirstConversation
                    ? t("createFirstConversation")
                    : t("goToSettings")}
                </Button>
              )}
            </div>
          </div>
        ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          {error && (
            <div
              role="alert"
              aria-labelledby={errorTitleId}
              aria-describedby={errorDetailId}
              className="rounded-md bg-destructive/10 p-3 text-sm text-destructive"
            >
              <p id={errorTitleId} className="sr-only">{error.title}</p>
              <p id={errorDetailId}>{error.message}</p>
            </div>
          )}
          <div className="flex justify-center">
            <AvatarUploader
              currentAvatarUrl={avatarUrl}
              name={name}
              onAvatarChange={setAvatarUrl}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="char-name">{t("name")}</Label>
            <Input
              id="char-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              maxLength={100}
            />
          </div>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => handleDialogOpenChange(false)}
              disabled={loading}
              aria-label={tc("cancel")}
              title={tc("cancel")}
            >
              {tc("cancel")}
            </Button>
            <Button type="submit" disabled={loading} aria-busy={loading}>
              {loading ? tc("saving") : isEdit ? t("saveChanges") : tc("create")}
            </Button>
          </DialogFooter>
        </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
