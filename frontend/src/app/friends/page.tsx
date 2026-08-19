"use client";

import { useCallback, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { AnimatePresence, motion } from "framer-motion";
import { UsersRound } from "lucide-react";

import { AppLayout } from "@/components/app-layout";
import { CharacterSettingsPanel } from "@/components/character-settings-panel";
import { CharacterSidebar } from "@/components/character-sidebar";
import { EmptyState } from "@/components/empty-state";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { MEDIUM_VIEWPORT_QUERY, useMediaQuery } from "@/hooks/use-media-query";
import type { Character } from "@/hooks/use-characters";

export default function FriendsPage() {
  const authed = useAuthGuard();
  const t = useTranslations("friends");
  const [selectedCharacter, setSelectedCharacter] = useState<Character | null>(null);
  const [sidebarVersion, setSidebarVersion] = useState(0);
  const initialSelectionResolvedRef = useRef(false);
  const isCompactViewport = useMediaQuery(MEDIUM_VIEWPORT_QUERY);

  const handleCharactersChange = useCallback((characters: readonly Character[]) => {
    setSelectedCharacter((current) => {
      if (current) {
        const matchingCharacter = characters.find((character) => character.id === current.id);
        if (matchingCharacter) return matchingCharacter === current ? current : matchingCharacter;
        return isCompactViewport ? null : (characters[0] ?? null);
      }

      if (!isCompactViewport && !initialSelectionResolvedRef.current && characters.length > 0) {
        initialSelectionResolvedRef.current = true;
        return characters[0];
      }
      return null;
    });
  }, [isCompactViewport]);

  const handleCloseDetail = useCallback(() => {
    initialSelectionResolvedRef.current = true;
    setSelectedCharacter(null);
  }, []);

  if (!authed) return null;

  return (
    <AppLayout
      leftPanel={
        <div className="flex h-full flex-col">
          <CharacterSidebar
            selectedId={selectedCharacter?.id ?? null}
            onSelect={setSelectedCharacter}
            onCharactersChange={handleCharactersChange}
            refreshToken={sidebarVersion}
          />
        </div>
      }
      leftPanelVariant="friends"
      mobileShowChat={selectedCharacter !== null}
      mobileShowBack={selectedCharacter !== null}
      mobileTitle={selectedCharacter?.name ?? t("title")}
      mobileAvatar={selectedCharacter ? {
        src: selectedCharacter.avatar_url ?? undefined,
        fallback: selectedCharacter.name[0]?.toUpperCase() || "?",
      } : undefined}
      hideBottomNav={selectedCharacter !== null}
      mobileHideTitleBar
      onMobileBack={handleCloseDetail}
    >
      <div
        className="friends-detail-panel flex h-full min-h-0 flex-col shadow-none"
        style={{ boxShadow: "none" }}
        data-module="friends"
        role={selectedCharacter ? "region" : undefined}
        aria-label={selectedCharacter ? t("characterSettings") : undefined}
      >
        <AnimatePresence mode="wait" initial={false}>
          {selectedCharacter ? (
            <motion.div
              key={selectedCharacter.id}
              className="min-h-0 flex-1"
              initial={{ opacity: 0, x: 10 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -8 }}
              transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
            >
              <CharacterSettingsPanel
                characterId={selectedCharacter.id}
                onClose={handleCloseDetail}
                onSaved={() => setSidebarVersion((value) => value + 1)}
              />
            </motion.div>
          ) : (
            <motion.div
              key="friends-empty"
              className="flex min-h-0 flex-1"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.15 }}
            >
              <EmptyState
                icon={UsersRound}
                title={t("selectFriend")}
                className="m-auto border-0 bg-transparent shadow-none"
              />
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </AppLayout>
  );
}
