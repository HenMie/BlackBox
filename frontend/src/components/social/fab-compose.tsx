"use client";

import { Plus } from "lucide-react";
import { motion } from "framer-motion";
import { useTranslations } from "next-intl";
import { toast } from "sonner";

export function FabCompose() {
  const t = useTranslations("social");
  const tc = useTranslations("common");

  return (
    <motion.button
      className="fixed right-4 z-30 flex items-center justify-center size-14 rounded-full bg-primary/40 text-primary-foreground shadow-elevation-lg opacity-50 cursor-not-allowed md:bottom-6"
      style={{
        bottom: "calc(var(--bottom-nav-height) + env(safe-area-inset-bottom, 0px) + 16px)",
      }}
      whileHover={{ scale: 1.05 }}
      whileTap={{ scale: 0.92 }}
      onClick={() => toast(tc("comingSoon"))}
      aria-label={t("composeFab")}
      aria-disabled="true"
    >
      <Plus className="size-6" />
    </motion.button>
  );
}
