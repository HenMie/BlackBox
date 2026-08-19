"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { AnimatePresence, motion } from "framer-motion";
import { MoreHorizontal, Pencil, Plus, Search, Trash2, UsersRound } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, api } from "@/lib/api";
import { MOTION_DURATION, MOTION_EASE } from "@/components/motion";
import { useCharacters, type Character } from "@/hooks/use-characters";
import { CharacterDialog } from "./character-dialog";
import { ConfirmDeleteDialog } from "./confirm-delete-dialog";

interface CharacterSidebarProps {
  selectedId: string | null;
  onSelect: (character: Character) => void;
  onCharactersChange?: (characters: readonly Character[]) => void;
  refreshToken?: number;
}

function resolveSidebarErrorMessage(error: unknown, fallback: string) {
  if (error instanceof ApiError && error.message.trim()) return error.message;
  if (error instanceof Error && error.message.trim()) return error.message;
  if (typeof error === "string" && error.trim()) return error.trim();
  return fallback;
}

interface CharacterSidebarErrorState {
  readonly title: string;
  readonly message: string;
}

export function CharacterSidebar({
  selectedId,
  onSelect,
  onCharactersChange,
  refreshToken = 0,
}: CharacterSidebarProps) {
  const { characters, loading, error, refresh } = useCharacters();
  const [query, setQuery] = useState("");
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingCharacter, setEditingCharacter] = useState<Character | null>(null);
  const [deletingCharacter, setDeletingCharacter] = useState<Character | null>(null);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [actionError, setActionError] = useState<CharacterSidebarErrorState | null>(null);
  const lastRefreshTokenRef = useRef(refreshToken);
  const actionErrorTitleId = useId();
  const actionErrorDetailId = useId();
  const loadErrorTitleId = useId();
  const loadErrorDetailId = useId();
  const t = useTranslations("character");
  const tf = useTranslations("friends");
  const tc = useTranslations("common");

  const normalizedQuery = query.trim().toLocaleLowerCase();
  const filteredCharacters = useMemo(
    () => characters.filter((character) => (
      !normalizedQuery || character.name.toLocaleLowerCase().includes(normalizedQuery)
    )),
    [characters, normalizedQuery],
  );

  useEffect(() => {
    onCharactersChange?.(characters);
  }, [characters, onCharactersChange]);

  useEffect(() => {
    if (lastRefreshTokenRef.current === refreshToken) return;
    lastRefreshTokenRef.current = refreshToken;
    void refresh();
  }, [refresh, refreshToken]);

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
    } catch (deleteError) {
      const fallback = t("deleteFailed");
      setActionError({
        title: fallback,
        message: resolveSidebarErrorMessage(deleteError, fallback),
      });
    } finally {
      setDeleteLoading(false);
      setDeletingCharacter(null);
    }
  }

  return (
    <div className="app-middle-panel friends-list-panel flex h-full min-h-0 flex-col shadow-none">
      <header className="app-middle-panel-header flex items-center justify-between gap-3 px-6">
        <h1 className="app-middle-panel-title text-xl font-semibold text-foreground">{tf("title")}</h1>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          onClick={handleNew}
          className="h-10 w-10 rounded-full text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground"
          aria-label={t("newCharacter")}
          title={t("newCharacter")}
        >
          <Plus aria-hidden="true" className="size-5" />
        </Button>
      </header>
      <div className="app-middle-panel-search px-4 py-4">
        <div className="relative">
          <Search
            aria-hidden="true"
            className="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            aria-label={tf("searchLabel")}
            placeholder={tf("searchPlaceholder")}
            className="friends-control-surface h-11 rounded-full border-0 pl-11 pr-4 text-sm shadow-none placeholder:text-muted-foreground focus-visible:ring-2 focus-visible:ring-[color:var(--chat-accent)]/20"
          />
        </div>
      </div>

      {actionError ? (
        <div
          role="alert"
          aria-live="assertive"
          aria-labelledby={actionErrorTitleId}
          aria-describedby={actionErrorDetailId}
          className="mx-5 mb-2 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
        >
          <p id={actionErrorTitleId} className="sr-only">{actionError.title}</p>
          <p id={actionErrorDetailId}>{actionError.message}</p>
        </div>
      ) : null}

      <ScrollArea className="min-h-0 flex-1 px-3 pb-5 sm:px-4">
        {loading ? (
          <div role="status" aria-live="polite" aria-busy="true" className="space-y-2 px-1 pt-1">
            <span className="sr-only">{tc("loading")}</span>
            {Array.from({ length: 5 }).map((_, index) => (
              <div key={index} className="flex h-[76px] items-center gap-3 rounded-lg px-3">
                <Skeleton className="size-14 shrink-0 rounded-full" />
                <Skeleton className="h-4 w-32" />
              </div>
            ))}
          </div>
        ) : error && characters.length === 0 ? (
          <div
            role="alert"
            aria-live="assertive"
            aria-labelledby={loadErrorTitleId}
            aria-describedby={loadErrorDetailId}
            className="mx-1 mt-2 space-y-3 rounded-md border border-destructive/30 bg-destructive/10 p-4 text-sm text-destructive"
          >
            <p id={loadErrorTitleId} className="font-medium">{t("loadCharactersFailed")}</p>
            <p id={loadErrorDetailId} className="text-xs">{error}</p>
            <Button
              type="button"
              variant="outline"
              size="sm"
              title={t("retryLoad")}
              onClick={() => void refresh()}
            >
              {t("retryLoad")}
            </Button>
          </div>
        ) : characters.length === 0 ? (
          <div role="status" aria-live="polite" className="mx-auto flex max-w-64 flex-col items-center px-4 pt-16 text-center">
            <span className="flex size-12 items-center justify-center rounded-full bg-[color:var(--friends-selected)] text-[color:var(--friends-selected-foreground)]">
              <UsersRound aria-hidden="true" className="size-5" />
            </span>
            <p className="mt-4 text-sm font-medium text-foreground">{tf("emptyTitle")}</p>
            <p className="mt-1 text-xs leading-5 text-muted-foreground">{tf("emptyDescription")}</p>
            <Button
              type="button"
              size="sm"
              className="mt-5"
              onClick={handleNew}
              aria-label={t("newCharacter")}
              title={t("newCharacter")}
            >
              <Plus aria-hidden="true" className="size-4" />
              {t("newCharacter")}
            </Button>
          </div>
        ) : filteredCharacters.length === 0 ? (
          <div role="status" aria-live="polite" className="px-5 pt-14 text-center text-sm text-muted-foreground">
            {tf("noSearchResults")}
          </div>
        ) : (
          <div className="space-y-1 px-1 pt-1">
            {error ? (
              <div
                role="alert"
                aria-live="assertive"
                aria-labelledby={loadErrorTitleId}
                aria-describedby={loadErrorDetailId}
                className="mb-2 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
              >
                <p id={loadErrorTitleId} className="sr-only">{t("loadCharactersFailed")}</p>
                <p id={loadErrorDetailId}>{error}</p>
              </div>
            ) : null}
            <AnimatePresence initial={false}>
              {filteredCharacters.map((character) => {
                const isSelected = selectedId === character.id;
                return (
                  <motion.div
                    key={character.id}
                    layout="position"
                    data-selected={isSelected ? "true" : "false"}
                    className="friends-list-row group flex min-h-[76px] items-center gap-3 rounded-lg px-3 transition-colors"
                    transition={{ duration: MOTION_DURATION.normal, ease: MOTION_EASE.out }}
                  >
                    <button
                      type="button"
                      title={character.name}
                      aria-current={isSelected ? "true" : undefined}
                      className="flex min-w-0 flex-1 cursor-pointer items-center gap-3 rounded-md text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                      onClick={() => onSelect(character)}
                    >
                      <Avatar className="size-14 border border-[color:var(--chat-divider)]" aria-hidden="true">
                        <AvatarImage src={character.avatar_url ?? undefined} />
                        <AvatarFallback className="bg-[color:var(--friends-section-surface)] text-base font-semibold text-foreground">
                          {character.name[0]?.toUpperCase() || "?"}
                        </AvatarFallback>
                      </Avatar>
                      <span className="min-w-0 flex-1 truncate text-[15px] font-medium">{character.name}</span>
                    </button>
                    <DropdownMenu>
                      <DropdownMenuTrigger asChild>
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon"
                          className="friends-row-action h-10 w-10 shrink-0 rounded-full text-muted-foreground hover:bg-background/60 hover:text-foreground"
                          aria-label={tf("friendActions", { name: character.name })}
                          title={tf("friendActions", { name: character.name })}
                        >
                          <MoreHorizontal aria-hidden="true" className="size-5" />
                        </Button>
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end" className="w-44">
                        <DropdownMenuItem onSelect={() => handleEdit(character)}>
                          <Pencil aria-hidden="true" />
                          {t("editCharacter")}
                        </DropdownMenuItem>
                        <DropdownMenuSeparator />
                        <DropdownMenuItem variant="destructive" onSelect={() => setDeletingCharacter(character)}>
                          <Trash2 aria-hidden="true" />
                          {t("deleteCharacter")}
                        </DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </motion.div>
                );
              })}
            </AnimatePresence>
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
    </div>
  );
}
