"use client";

import { useState, useCallback, useMemo } from "react";
import { useTranslations } from "next-intl";
import { motion } from "framer-motion";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { AppLayout } from "@/components/app-layout";
import { TabTransition } from "@/components/motion";
import { MomentsFeed } from "@/components/moments-feed";
import { DiaryCalendar, DiaryEntryView } from "@/components/diary";
import { AnniversaryCalendar } from "@/components/anniversary-calendar";
import { useCharacters } from "@/hooks/use-characters";
import { useDiaryEntry, useDiaryDates } from "@/hooks/use-diary";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { cn } from "@/lib/utils";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { api } from "@/lib/api";

type SocialTab = "moments" | "diary" | "calendar";

export default function SocialPage() {
  const authed = useAuthGuard();
  const t = useTranslations("social");
  const tc = useTranslations("common");
  const { characters, refresh: refreshCharacters } = useCharacters();
  const [activeTab, setActiveTab] = useState<SocialTab>("moments");
  const [selectedCharacterId, setSelectedCharacterId] = useState<string | null>(null);
  const [selectedDate, setSelectedDate] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);

  const activeCharacterId = useMemo(() => {
    if (!selectedCharacterId) {
      return characters[0]?.id ?? null;
    }
    return characters.some((char) => char.id === selectedCharacterId)
      ? selectedCharacterId
      : (characters[0]?.id ?? null);
  }, [characters, selectedCharacterId]);

  const activeCharacter = useMemo(() => {
    if (!activeCharacterId) return null;
    return characters.find((c) => c.id === activeCharacterId) ?? null;
  }, [characters, activeCharacterId]);

  const activeCharacterName = activeCharacter?.name;

  const festivalsEnabled = activeCharacter?.festivals_enabled ?? true;

  const handleFestivalsEnabledChange = useCallback(
    async (enabled: boolean) => {
      if (!activeCharacterId) return;
      try {
        await api(`/v1/characters/${activeCharacterId}`, {
          method: "PATCH",
          body: JSON.stringify({ festivals_enabled: enabled }),
        });
        setSaveError(null);
        await refreshCharacters();
      } catch (error) {
        setSaveError(error instanceof Error ? error.message : tc("saveFailed"));
      }
    },
    [activeCharacterId, refreshCharacters, tc],
  );

  const { entry, loading: entryLoading, fetchEntry } = useDiaryEntry(activeCharacterId);
  const { dates, fetchDates } = useDiaryDates(activeCharacterId);

  const handleSelectDate = useCallback(
    (date: string) => {
      if (!activeCharacterId) return;
      setSelectedDate(date);
      fetchEntry(date);
    },
    [activeCharacterId, fetchEntry]
  );

  const handleMonthChange = useCallback(
    (year: number, month: number) => {
      fetchDates(year, month);
    },
    [fetchDates]
  );

  const renderTabContent = () => {
    if (activeTab === "moments") {
      return (
        <MomentsFeed
          characterId={activeCharacterId}
          characterName={activeCharacterName}
        />
      );
    }

    if (activeTab === "diary") {
      return (
        <div className="h-full overflow-y-auto">
          <div className="mx-auto max-w-2xl px-4 py-6">
            <div className="flex flex-col lg:flex-row gap-6">
              <div className="w-full lg:w-72 shrink-0">
                <DiaryCalendar
                  diaryDates={dates}
                  selectedDate={selectedDate}
                  onSelectDate={handleSelectDate}
                  onMonthChange={handleMonthChange}
                />
              </div>
              <DiaryEntryView
                entry={entry}
                loading={entryLoading}
                selectedDate={selectedDate}
              />
            </div>
          </div>
        </div>
      );
    }

    return (
      <div className="h-full overflow-y-auto">
        <div className="mx-auto max-w-3xl px-4 py-6">
          {saveError ? (
            <p role="alert" className="mb-4 text-sm text-destructive">
              {saveError}
            </p>
          ) : null}
          <AnniversaryCalendar
            characterId={activeCharacterId}
            festivalsEnabled={festivalsEnabled}
            onFestivalsEnabledChange={(enabled) => void handleFestivalsEnabledChange(enabled)}
          />
        </div>
      </div>
    );
  };

  if (!authed) return null;

  return (
    <AppLayout>
        <Tabs
          value={activeTab}
          onValueChange={(v) => setActiveTab(v as SocialTab)}
          className="flex h-full flex-col"
        >
          {/* Header with Title + Tabs — Glass */}
          <div className="shrink-0 border-b border-border bg-surface-overlay glass-sm">
            <div className="px-4 pt-4 pb-0">
              <h1 className="text-xl font-bold mb-3">{t("title")}</h1>

              {/* Character Avatars Row (Instagram Stories style) */}
              {characters.length > 0 && (
                <div className="relative">
                  <div className="flex gap-3 overflow-x-auto pb-3 scrollbar-none">
                    {characters.map((char) => (
                      <motion.button
                        key={char.id}
                        whileTap={{ scale: 0.95 }}
                        transition={{ type: "spring", stiffness: 400, damping: 25 }}
                        onClick={() => {
                          setSelectedCharacterId(char.id);
                          setSelectedDate(null);
                        }}
                        aria-label={char.name}
                        className="flex flex-col items-center gap-1 shrink-0 cursor-pointer"
                      >
                        <div
                          className={cn(
                            "rounded-full p-0.5 transition-all",
                            activeCharacterId === char.id
                              ? "bg-gradient-to-br from-primary to-primary/60 ring-2 ring-primary/20 animate-gradient"
                              : "bg-border hover:bg-border/80"
                          )}
                          style={activeCharacterId === char.id ? { backgroundSize: "200% 200%" } : undefined}
                        >
                          <Avatar className="h-14 w-14 border-2 border-background">
                            <AvatarImage src={char.avatar_url ?? undefined} />
                            <AvatarFallback className="bg-primary/10 text-primary text-sm font-semibold">
                              {char.name[0]?.toUpperCase()}
                            </AvatarFallback>
                          </Avatar>
                        </div>
                        <span className={cn(
                          "[font-size:var(--font-size-micro)] max-w-[60px] truncate",
                          activeCharacterId === char.id
                            ? "text-primary font-medium"
                            : "text-muted-foreground"
                        )}>
                          {char.name}
                        </span>
                      </motion.button>
                    ))}
                  </div>
                  <div className="pointer-events-none absolute right-0 top-0 bottom-3 w-12 bg-gradient-to-l from-background/60 to-transparent" />
                </div>
              )}

              {/* Sub-tabs */}
              <TabsList variant="line" className="w-full px-0">
                <TabsTrigger value="moments" className="flex-1 text-sm">
                  {t("moments")}
                </TabsTrigger>
                <TabsTrigger value="diary" className="flex-1 text-sm">
                  {t("diary")}
                </TabsTrigger>
                <TabsTrigger value="calendar" className="flex-1 text-sm">
                  {t("calendar")}
                </TabsTrigger>
              </TabsList>
            </div>
          </div>

          {/* Content */}
          <TabsContent value={activeTab} forceMount className="mt-0 flex-1 overflow-hidden">
            <TabTransition id={activeTab}>
              {renderTabContent()}
            </TabTransition>
          </TabsContent>
        </Tabs>
    </AppLayout>
  );
}
