"use client";

import { Plus } from "lucide-react";
import { motion } from "framer-motion";
import { useTranslations } from "next-intl";
import { toast } from "sonner";

export function FabCompose() {
  const t = useTranslations("social");
  const tc = useTranslations("common");

  return (
    <div
      className="fixed right-4 z-30 flex flex-col items-center gap-1.5"
      style={{
        bottom: "calc(var(--bottom-nav-height) + env(safe-area-inset-bottom, 0px) + 16px)",
      }}
    >
      <motion.button
        type="button"
        className="flex size-12 items-center justify-center rounded-full border border-dashed border-paper-border/75 bg-paper/82 text-muted-foreground/78 shadow-[0_12px_24px_-20px_rgba(32,26,20,0.34)] backdrop-blur-sm cursor-not-allowed"
        whileTap={{ scale: 0.98 }}
        onClick={() => toast(tc("comingSoon"))}
        aria-label={`${t("composeFab")} · ${t("composeSoon")}`}
        aria-disabled="true"
      >
        <Plus className="size-5" />
      </motion.button>
      <span className="rounded-full bg-paper/72 px-2.5 py-0.5 text-[10px] tracking-[0.18em] text-muted-foreground/70">
        {t("composeSoon")}
      </span>
    </div>
  );
}
