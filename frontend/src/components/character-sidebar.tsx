"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { Plus, Trash2, Pencil } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { ApiError, api } from "@/lib/api";
import { useCharacters, type Character } from "@/hooks/use-characters";
import { CharacterDialog } from "./character-dialog";
import { ConfirmDeleteDialog } from "./confirm-delete-dialog";

interface CharacterSidebarProps {
  selectedId: string | null;
  onSelect: (character: Character) => void;
}

function resolveSidebarErrorMessage(error: unknown, fallback: string) {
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

export function CharacterSidebar({ selectedId, onSelect }: CharacterSidebarProps) {
  const { characters, loading, error, refresh } = useCharacters();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingCharacter, setEditingCharacter] = useState<Character | null>(null);
  const [deletingCharacter, setDeletingCharacter] = useState<Character | null>(null);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const t = useTranslations("character");
  const tc = useTranslations("common");

  function handleNew() {
    setActionError(null);
    setEditingCharacter(null);
    setDialogOpen(true);
  }

  function handleEdit(character: Character) {
    setActionError(null);
    setEditingCharacter(character);
    setDialogOpen(true);
  }

  async function handleDelete() {
    if (!deletingCharacter) return;
    setDeleteLoading(true);
    setActionError(null);
    try {
      await api(`/v1/characters/${deletingCharacter.id}`, { method: "DELETE" });
      await refresh();
    } catch (error) {
      setActionError(resolveSidebarErrorMessage(error, t("deleteFailed")));
    } finally {
      setDeleteLoading(false);
      setDeletingCharacter(null);
    }
  }

  return (
    <>
      <div className="flex items-center justify-between px-3 py-2">
        <span className="text-sm font-medium">{t("characters")}</span>
        <Button
          variant="ghost"
          size="icon"
          onClick={handleNew}
          className="h-7 w-7"
          aria-label={t("newCharacter")}
          title={t("newCharacter")}
        >
          <Plus className="h-4 w-4" />
        </Button>
      </div>
      <Separator />
      {actionError ? (
        <p role="alert" className="mx-2 mt-2 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive">
          {actionError}
        </p>
      ) : null}
      <ScrollArea className="flex-1">
        {loading ? (
          <div role="status" aria-busy="true" className="p-3 text-sm text-muted-foreground">{tc("loading")}</div>
        ) : error && characters.length === 0 ? (
          <div role="alert" className="m-2 space-y-2 rounded-md border border-destructive/30 bg-destructive/10 p-3 text-xs text-destructive">
            <p className="font-medium">{error}</p>
            <p className="text-muted-foreground">{t("loadCharactersFailed")}</p>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="h-8 rounded-lg bg-background/80 text-xs"
              onClick={() => void refresh()}
            >
              {t("retryLoad")}
            </Button>
          </div>
        ) : characters.length === 0 ? (
          <div className="p-3 text-sm text-muted-foreground">
            {t("noCharacters")}
          </div>
        ) : (
          <div className="space-y-1 p-2">
            {error ? (
              <p role="alert" className="mb-2 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive">
                {error}
              </p>
            ) : null}
            {characters.map((char) => {
              const isSelected = selectedId === char.id;
              return (
                <div
                  key={char.id}
                  className={`group flex items-center gap-2 rounded-md px-2 py-1.5 hover:bg-accent ${
                    isSelected ? "bg-accent" : ""
                  }`}
                >
                  <button
                    type="button"
                    title={char.name}
                    aria-current={isSelected ? "true" : undefined}
                    className="flex min-w-0 flex-1 cursor-pointer items-center gap-2 rounded-md text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                    onClick={() => onSelect(char)}
                  >
                    <Avatar className="h-7 w-7" aria-hidden="true">
                      <AvatarImage src={char.avatar_url ?? undefined} />
                      <AvatarFallback className="text-xs">
                        {char.name[0]?.toUpperCase()}
                      </AvatarFallback>
                    </Avatar>
                    <span className="flex-1 truncate text-sm">{char.name}</span>
                  </button>
                  <div className="flex gap-0.5 md:hidden md:group-hover:flex">
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-6 w-6"
                      aria-label={t("editCharacterFor", { name: char.name })}
                      title={t("editCharacterFor", { name: char.name })}
                      onClick={(e) => {
                        e.stopPropagation();
                        handleEdit(char);
                      }}
                    >
                      <Pencil className="h-3 w-3" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-6 w-6 text-destructive"
                      aria-label={t("deleteCharacterFor", { name: char.name })}
                      title={t("deleteCharacterFor", { name: char.name })}
                      onClick={(e) => {
                        e.stopPropagation();
                        setDeletingCharacter(char);
                      }}
                    >
                      <Trash2 className="h-3 w-3" />
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </ScrollArea>
      <CharacterDialog
        open={dialogOpen}
        onOpenChange={setDialogOpen}
        character={editingCharacter}
        onSaved={refresh}
      />
      <ConfirmDeleteDialog
        open={!!deletingCharacter}
        onOpenChange={(open) => { if (!open) setDeletingCharacter(null); }}
        name={deletingCharacter?.name ?? ""}
        onConfirm={handleDelete}
        loading={deleteLoading}
      />
    </>
  );
}
