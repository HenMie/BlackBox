"use client";

import { useState, useCallback, useEffect, useRef } from "react";
import { Sparkles, Loader2 } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

export interface GenerateMomentCharacter {
  readonly id: string;
  readonly name: string;
  readonly avatar_url: string | null;
}

interface GenerateMomentButtonProps {
  readonly characterId: string | null;
  readonly characters: readonly GenerateMomentCharacter[];
  readonly onGenerated: (characterId: string) => void;
}

function resolveGenerationErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message;
  }

  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }

  return fallback;
}

export function useMomentGeneration({
  characterId,
  onGenerated,
}: Pick<GenerateMomentButtonProps, "characterId" | "onGenerated">) {
  const t = useTranslations("social");
  const [generating, setGenerating] = useState(false);
  const characterIdRef = useRef(characterId);
  const generationRequestSeqRef = useRef(0);
  const generationInFlightRef = useRef(false);

  useEffect(() => {
    characterIdRef.current = characterId;
    generationRequestSeqRef.current += 1;
    generationInFlightRef.current = false;
    setGenerating(false);
  }, [characterId]);

  const isCurrentGenerationRequest = useCallback((requestSeq: number, requestContextId: string | null) => (
    generationRequestSeqRef.current === requestSeq &&
    characterIdRef.current === requestContextId
  ), []);

  const handleGenerate = useCallback(async (generationCharacterId: string) => {
    if (generationInFlightRef.current) return;
    const requestContextId = characterId;
    const requestSeq = generationRequestSeqRef.current + 1;
    generationRequestSeqRef.current = requestSeq;
    generationInFlightRef.current = true;
    setGenerating(true);
    try {
      await api("/v1/moments/generate", {
        method: "POST",
        body: JSON.stringify({ character_id: generationCharacterId }),
      });
      if (!isCurrentGenerationRequest(requestSeq, requestContextId)) return;
      toast.success(t("generateSuccess"));
      onGenerated(generationCharacterId);
    } catch (error) {
      if (!isCurrentGenerationRequest(requestSeq, requestContextId)) return;
      toast.error(resolveGenerationErrorMessage(error, t("generateFailed")));
    } finally {
      if (isCurrentGenerationRequest(requestSeq, requestContextId)) {
        generationInFlightRef.current = false;
        setGenerating(false);
      }
    }
  }, [characterId, isCurrentGenerationRequest, onGenerated, t]);

  return { generating, generate: handleGenerate } as const;
}

export function GenerateMomentButton({
  characterId,
  characters,
  onGenerated,
}: GenerateMomentButtonProps) {
  const t = useTranslations("social");
  const { generating, generate } = useMomentGeneration({ characterId, onGenerated });
  const idleLabel = characterId ? t("generateMoment") : t("chooseCharacterToGenerate");
  const buttonLabel = generating ? t("generating") : idleLabel;
  const floatingButton = (
    <motion.button
      type="button"
      initial={{ scale: 0, opacity: 0 }}
      animate={{ scale: 1, opacity: 1 }}
      exit={{ scale: 0, opacity: 0 }}
      transition={{ type: "spring", stiffness: 400, damping: 25 }}
      className="fixed right-4 z-30 flex size-11 items-center justify-center rounded-full border border-[color:var(--theme-shell-accent-border)] bg-[color:var(--theme-shell-accent-soft)]/92 text-[color:var(--theme-shell-accent)] backdrop-blur-sm md:bottom-[calc(24px+56px+10px)]"
      style={{
        bottom: "calc(var(--bottom-nav-height) + env(safe-area-inset-bottom, 0px) + 16px + 56px + 8px)",
      }}
      whileHover={{ scale: 1.05 }}
      whileTap={{ scale: 0.9 }}
      onClick={characterId ? () => void generate(characterId) : undefined}
      disabled={generating}
      aria-busy={generating}
      aria-label={buttonLabel}
      title={buttonLabel}
    >
      {generating ? (
        <Loader2 aria-hidden="true" className="size-[18px] animate-spin text-current" />
      ) : (
        <Sparkles aria-hidden="true" className="size-[18px] text-current" />
      )}
    </motion.button>
  );

  return (
    <AnimatePresence>
      {characterId ? floatingButton : characters.length > 0 ? (
        <DropdownMenu>
          <DropdownMenuTrigger asChild>{floatingButton}</DropdownMenuTrigger>
          <DropdownMenuContent
            align="end"
            side="top"
            sideOffset={10}
            className="min-w-52 rounded-lg p-1.5"
          >
            <DropdownMenuLabel className="px-2 py-2 text-xs text-muted-foreground">
              {t("chooseCharacterToGenerate")}
            </DropdownMenuLabel>
            {characters.map((character) => (
              <DropdownMenuItem
                key={character.id}
                className="gap-2.5 rounded-md px-2 py-2"
                onSelect={() => void generate(character.id)}
              >
                <Avatar size="sm" aria-hidden="true">
                  {character.avatar_url ? (
                    <AvatarImage src={character.avatar_url} alt="" />
                  ) : null}
                  <AvatarFallback className="bg-primary/10 text-primary">
                    {character.name[0]?.toUpperCase() ?? "?"}
                  </AvatarFallback>
                </Avatar>
                <span className="truncate">{character.name}</span>
              </DropdownMenuItem>
            ))}
          </DropdownMenuContent>
        </DropdownMenu>
      ) : null}
    </AnimatePresence>
  );
}
