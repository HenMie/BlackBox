"use client";

import { useState, useCallback, useEffect, useMemo, useRef } from "react";
import { useTranslations } from "next-intl";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { AppLayout } from "@/components/app-layout";
import { MomentsFeed } from "@/components/moments-feed";
import { DiscoveryActions } from "@/components/social/discovery-actions";
import { DiscoveryHeader } from "@/components/social/discovery-header";
import { DiscoverySubnav } from "@/components/social/discovery-subnav";
import { useCharacters } from "@/hooks/use-characters";

export default function SocialPage() {
  const authed = useAuthGuard();
  const t = useTranslations("social");
  const { characters } = useCharacters();

  const [selectedCharacterId, setSelectedCharacterId] = useState<string | null>(null);
  const [feedKey, setFeedKey] = useState(0);
  const selectedCharacterIdRef = useRef<string | null>(null);

  const characterMap = useMemo(() => {
    const map = new Map<string, { name: string; avatar_url: string | null }>();
    characters.forEach((c) =>
      map.set(c.id, { name: c.name, avatar_url: c.avatar_url }),
    );
    return map;
  }, [characters]);

  const activeCharacterId = selectedCharacterId && characterMap.has(selectedCharacterId)
    ? selectedCharacterId
    : null;
  const selectedCharacter = activeCharacterId ? characterMap.get(activeCharacterId) : null;

  useEffect(() => {
    selectedCharacterIdRef.current = activeCharacterId;
  }, [activeCharacterId]);

  const handleCharacterSelect = useCallback(
    (id: string | null) => {
      setSelectedCharacterId(id);
    },
    [],
  );

  const handleGenerated = useCallback((generatedCharacterId: string) => {
    const currentCharacterId = selectedCharacterIdRef.current;
    if (currentCharacterId !== null && currentCharacterId !== generatedCharacterId) return;
    setFeedKey((k) => k + 1);
  }, []);

  if (!authed) return null;

  return (
    <AppLayout
      leftPanel={<DiscoverySubnav activeMode="moments" />}
      leftPanelVariant="discovery"
      mobileShowChat
      mobileHideTitleBar
    >
      <div className="social-discovery-page flex h-full min-w-0 flex-col" data-module="social-discovery">
        <DiscoveryHeader
          mode="moments"
          title={t("moments")}
          description={selectedCharacter
            ? t("headerDescSelected", { name: selectedCharacter.name })
            : t("headerDescAll")}
          actions={(
            <DiscoveryActions
              characters={characters}
              selectedCharacterId={activeCharacterId}
              onCharacterSelect={handleCharacterSelect}
              onGenerated={handleGenerated}
              allowGeneration
            />
          )}
        />

        <MomentsFeed
          key={feedKey}
          characterId={activeCharacterId}
          characterMap={characterMap}
          showContextHeader={false}
        />
      </div>
    </AppLayout>
  );
}
