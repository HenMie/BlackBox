"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { Settings } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from "@/components/ui/dialog";
import { api, ApiError } from "@/lib/api";
import type { Character } from "@/hooks/use-characters";

interface CharacterDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  character?: Character | null;
  onSaved: () => void;
}

export function CharacterDialog({
  open,
  onOpenChange,
  character,
  onSaved,
}: CharacterDialogProps) {
  const isEdit = !!character;
  const router = useRouter();
  const [name, setName] = useState(character?.name ?? "");
  const [avatarUrl, setAvatarUrl] = useState(character?.avatar_url ?? "");
  const [persona, setPersona] = useState(character?.persona ?? "");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [createdId, setCreatedId] = useState<string | null>(null);
  const t = useTranslations("character");
  const tc = useTranslations("common");

  // Reset form when dialog opens with different character
  const resetForm = () => {
    setName(character?.name ?? "");
    setAvatarUrl(character?.avatar_url ?? "");
    setPersona(character?.persona ?? "");
    setError("");
    setCreatedId(null);
  };

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      if (isEdit) {
        await api(`/v1/characters/${character.id}`, {
          method: "PATCH",
          body: JSON.stringify({
            name,
            avatar_url: avatarUrl || null,
            persona: persona || null,
          }),
        });
      } else {
        const created = await api<Character>("/v1/characters", {
          method: "POST",
          body: JSON.stringify({
            name,
            avatar_url: avatarUrl || null,
            persona: persona || null,
          }),
        });
        setCreatedId(created.id);
      }
      onSaved();
      if (isEdit) {
        onOpenChange(false);
      }
    } catch (err) {
      if (err instanceof ApiError) setError(err.message);
      else setError(tc("error"));
    } finally {
      setLoading(false);
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(v) => {
        if (v) resetForm();
        onOpenChange(v);
      }}
    >
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{isEdit ? t("editCharacter") : t("newCharacter")}</DialogTitle>
        </DialogHeader>
        {createdId ? (
          <div className="space-y-4 py-2">
            <p className="text-sm text-green-600 dark:text-green-400">
              {t("createSuccess")}
            </p>
            <DialogFooter className="gap-2 sm:gap-0">
              <Button
                variant="outline"
                onClick={() => onOpenChange(false)}
              >
                {tc("close")}
              </Button>
              <Button
                onClick={() => {
                  onOpenChange(false);
                  router.push(`/settings/characters/${createdId}`);
                }}
              >
                <Settings className="size-4 mr-1.5" />
                {t("goToSettings")}
              </Button>
            </DialogFooter>
          </div>
        ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          {error && (
            <div className="rounded-md bg-destructive/10 p-3 text-sm text-destructive">
              {error}
            </div>
          )}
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
          <div className="space-y-2">
            <Label htmlFor="char-avatar">{t("avatarUrl")}</Label>
            <Input
              id="char-avatar"
              type="url"
              placeholder={t("avatarUrlPlaceholder")}
              value={avatarUrl}
              onChange={(e) => setAvatarUrl(e.target.value)}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="char-persona">{t("persona")}</Label>
            <Textarea
              id="char-persona"
              placeholder={t("personaPlaceholder")}
              rows={4}
              value={persona}
              onChange={(e) => setPersona(e.target.value)}
            />
          </div>
          <DialogFooter>
            <Button type="submit" disabled={loading}>
              {loading ? tc("saving") : isEdit ? t("saveChanges") : tc("create")}
            </Button>
          </DialogFooter>
        </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
