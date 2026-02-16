"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { Plus, Trash2, Pencil } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { api } from "@/lib/api";
import { useCharacters, type Character } from "@/hooks/use-characters";
import { CharacterDialog } from "./character-dialog";
import { ConfirmDeleteDialog } from "./confirm-delete-dialog";

interface CharacterSidebarProps {
  selectedId: string | null;
  onSelect: (character: Character) => void;
}

export function CharacterSidebar({ selectedId, onSelect }: CharacterSidebarProps) {
  const { characters, loading, refresh } = useCharacters();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingCharacter, setEditingCharacter] = useState<Character | null>(null);
  const [deletingCharacter, setDeletingCharacter] = useState<Character | null>(null);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const t = useTranslations("character");
  const tc = useTranslations("common");

  function handleNew() {
    setEditingCharacter(null);
    setDialogOpen(true);
  }

  function handleEdit(character: Character) {
    setEditingCharacter(character);
    setDialogOpen(true);
  }

  async function handleDelete() {
    if (!deletingCharacter) return;
    setDeleteLoading(true);
    try {
      await api(`/v1/characters/${deletingCharacter.id}`, { method: "DELETE" });
      refresh();
    } catch {
      // silent: sidebar has no toast infrastructure; error is non-critical
    } finally {
      setDeleteLoading(false);
      setDeletingCharacter(null);
    }
  }

  return (
    <>
      <div className="flex items-center justify-between px-3 py-2">
        <span className="text-sm font-medium">{t("characters")}</span>
        <Button variant="ghost" size="icon" onClick={handleNew} className="h-7 w-7">
          <Plus className="h-4 w-4" />
        </Button>
      </div>
      <Separator />
      <ScrollArea className="flex-1">
        {loading ? (
          <div className="p-3 text-sm text-muted-foreground">{tc("loading")}</div>
        ) : characters.length === 0 ? (
          <div className="p-3 text-sm text-muted-foreground">
            {t("noCharacters")}
          </div>
        ) : (
          <div className="space-y-1 p-2">
            {characters.map((char) => (
              <div
                key={char.id}
                className={`group flex items-center gap-2 rounded-md px-2 py-1.5 cursor-pointer hover:bg-accent ${
                  selectedId === char.id ? "bg-accent" : ""
                }`}
                onClick={() => onSelect(char)}
              >
                <Avatar className="h-7 w-7">
                  <AvatarImage src={char.avatar_url ?? undefined} />
                  <AvatarFallback className="text-xs">
                    {char.name[0]?.toUpperCase()}
                  </AvatarFallback>
                </Avatar>
                <span className="flex-1 truncate text-sm">{char.name}</span>
                <div className="flex gap-0.5 md:hidden md:group-hover:flex">
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-6 w-6"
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
                    onClick={(e) => {
                      e.stopPropagation();
                      setDeletingCharacter(char);
                    }}
                  >
                    <Trash2 className="h-3 w-3" />
                  </Button>
                </div>
              </div>
            ))}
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
