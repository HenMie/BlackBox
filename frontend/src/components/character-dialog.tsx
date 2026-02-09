"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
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
  const [name, setName] = useState(character?.name ?? "");
  const [avatarUrl, setAvatarUrl] = useState(character?.avatar_url ?? "");
  const [persona, setPersona] = useState(character?.persona ?? "");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const t = useTranslations("character");
  const tc = useTranslations("common");

  // Reset form when dialog opens with different character
  const resetForm = () => {
    setName(character?.name ?? "");
    setAvatarUrl(character?.avatar_url ?? "");
    setPersona(character?.persona ?? "");
    setError("");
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
        await api("/v1/characters", {
          method: "POST",
          body: JSON.stringify({
            name,
            avatar_url: avatarUrl || null,
            persona: persona || null,
          }),
        });
      }
      onSaved();
      onOpenChange(false);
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
      </DialogContent>
    </Dialog>
  );
}
