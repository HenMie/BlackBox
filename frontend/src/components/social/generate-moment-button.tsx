"use client";

import { useState, useCallback, useEffect, useRef } from "react";
import { Sparkles, Loader2 } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api";

interface GenerateMomentButtonProps {
  characterId: string | null;
  onGenerated: (characterId: string) => void;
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

export function GenerateMomentButton({ characterId, onGenerated }: GenerateMomentButtonProps) {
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

  const isCurrentGenerationRequest = useCallback((requestSeq: number, requestCharacterId: string) => (
    generationRequestSeqRef.current === requestSeq &&
    characterIdRef.current === requestCharacterId
  ), []);

  const handleGenerate = useCallback(async () => {
    if (!characterId || generationInFlightRef.current) return;
    const generationCharacterId = characterId;
    const requestSeq = generationRequestSeqRef.current + 1;
    generationRequestSeqRef.current = requestSeq;
    generationInFlightRef.current = true;
    setGenerating(true);
    try {
      await api("/v1/moments/generate", {
        method: "POST",
        body: JSON.stringify({ character_id: generationCharacterId }),
      });
      if (!isCurrentGenerationRequest(requestSeq, generationCharacterId)) return;
      toast.success(t("generateSuccess"));
      onGenerated(generationCharacterId);
    } catch (error) {
      if (!isCurrentGenerationRequest(requestSeq, generationCharacterId)) return;
      toast.error(resolveGenerationErrorMessage(error, t("generateFailed")));
    } finally {
      if (isCurrentGenerationRequest(requestSeq, generationCharacterId)) {
        generationInFlightRef.current = false;
        setGenerating(false);
      }
    }
  }, [characterId, isCurrentGenerationRequest, onGenerated, t]);

  return (
    <AnimatePresence>
      {characterId && (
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
          onClick={handleGenerate}
          disabled={generating}
          aria-busy={generating}
          aria-label={generating ? t("generating") : t("generateMoment")}
          title={generating ? t("generating") : t("generateMoment")}
        >
          {generating ? (
            <Loader2 aria-hidden="true" className="size-[18px] animate-spin text-current" />
          ) : (
            <Sparkles aria-hidden="true" className="size-[18px] text-current" />
          )}
        </motion.button>
      )}
    </AnimatePresence>
  );
}
