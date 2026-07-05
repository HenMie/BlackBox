"use client";

import { useId, useState } from "react";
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

interface CharacterSidebarErrorState {
  readonly title: string;
  readonly message: string;
}

export function CharacterSidebar({ selectedId, onSelect }: CharacterSidebarProps) {
  const { characters, loading, error, refresh } = useCharacters();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingCharacter, setEditingCharacter] = useState<Character | null>(null);
  const [deletingCharacter, setDeletingCharacter] = useState<Character | null>(null);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [actionError, setActionError] = useState<CharacterSidebarErrorState | null>(null);
  const actionErrorTitleId = useId();
  const actionErrorDetailId = useId();
  const loadErrorTitleId = useId();
  const loadErrorDetailId = useId();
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
      const fallback = t("deleteFailed");
      setActionError({
        title: fallback,
        message: resolveSidebarErrorMessage(error, fallback),
      });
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
        <div
          role="alert"
          aria-live="assertive"
          aria-labelledby={actionErrorTitleId}
          aria-describedby={actionErrorDetailId}
          className="mx-2 mt-2 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
        >
          <p id={actionErrorTitleId} className="sr-only">
            {actionError.title}
          </p>
          <p id={actionErrorDetailId}>{actionError.message}</p>
        </div>
      ) : null}
      <ScrollArea className="flex-1">
        {loading ? (
          <div role="status" aria-live="polite" aria-busy="true" className="p-3 text-sm text-muted-foreground">{tc("loading")}</div>
        ) : error && characters.length === 0 ? (
          <div
            role="alert"
            aria-live="assertive"
            aria-labelledby={loadErrorTitleId}
            aria-describedby={loadErrorDetailId}
            className="m-2 space-y-2 rounded-md border border-destructive/30 bg-destructive/10 p-3 text-xs text-destructive"
          >
            <p id={loadErrorDetailId} className="font-medium">{error}</p>
            <p id={loadErrorTitleId} className="text-muted-foreground">{t("loadCharactersFailed")}</p>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="h-8 rounded-lg bg-background/80 text-xs"
              title={t("retryLoad")}
              onClick={() => void refresh()}
            >
              {t("retryLoad")}
            </Button>
          </div>
        ) : characters.length === 0 ? (
          <div
            role="status"
            aria-live="polite"
            className="m-2 space-y-3 rounded-md border border-dashed border-border/70 bg-muted/20 p-3 text-sm text-muted-foreground"
          >
            <p>{t("noCharacters")}</p>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="h-8 w-full rounded-lg bg-background/80 text-xs"
              onClick={handleNew}
              aria-label={t("newCharacter")}
              title={t("newCharacter")}
            >
              {t("newCharacter")}
            </Button>
          </div>
        ) : (
          <div className="space-y-1 p-2">
            {error ? (
              <div
                role="alert"
                aria-live="assertive"
                aria-labelledby={loadErrorTitleId}
                aria-describedby={loadErrorDetailId}
                className="mb-2 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
              >
                <p id={loadErrorTitleId} className="sr-only">
                  {t("loadCharactersFailed")}
                </p>
                <p id={loadErrorDetailId}>{error}</p>
              </div>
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
                  <div className="flex gap-0.5 opacity-100 md:opacity-0 md:transition-opacity md:group-hover:opacity-100 md:focus-within:opacity-100">
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-6 w-6"
                      aria-label={t("editCharacterFor", { name: char.name })}
                      title={t("editCharacterFor", { name: char.name })}
                      onClick={() => {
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
                      onClick={() => {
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
