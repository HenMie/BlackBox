"use client";

import { useState, useCallback } from "react";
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

  const handleGenerate = useCallback(async () => {
    if (!characterId || generating) return;
    const generationCharacterId = characterId;
    setGenerating(true);
    try {
      await api("/v1/moments/generate", {
        method: "POST",
        body: JSON.stringify({ character_id: generationCharacterId }),
      });
      toast.success(t("generateSuccess"));
      onGenerated(generationCharacterId);
    } catch (error) {
      toast.error(resolveGenerationErrorMessage(error, t("generateFailed")));
    } finally {
      setGenerating(false);
    }
  }, [characterId, generating, onGenerated, t]);

  return (
    <AnimatePresence>
      {characterId && (
        <motion.button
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
          aria-label={generating ? t("generating") : t("generateMoment")}
          title={generating ? t("generating") : t("generateMoment")}
        >
          {generating ? (
            <Loader2 className="size-[18px] animate-spin text-current" />
          ) : (
            <Sparkles className="size-[18px] text-current" />
          )}
        </motion.button>
      )}
    </AnimatePresence>
  );
}
