"use client";

import { useEffect, useState, useCallback, useMemo } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { isAuthenticated } from "@/lib/auth";
import { AppLayout } from "@/components/app-layout";
import { PageTransition } from "@/components/motion";
import { MomentsFeed } from "@/components/moments-feed";
import { DiaryCalendar, DiaryEntryView } from "@/components/diary";
import { AnniversaryCalendar } from "@/components/anniversary-calendar";
import { useCharacters } from "@/hooks/use-characters";
import { useDiaryEntry, useDiaryDates } from "@/hooks/use-diary";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { cn } from "@/lib/utils";

type SocialTab = "moments" | "diary" | "calendar";

export default function SocialPage() {
  const router = useRouter();
  const t = useTranslations("social");
  const { characters } = useCharacters();
  const [activeTab, setActiveTab] = useState<SocialTab>("moments");
  const [selectedCharacterId, setSelectedCharacterId] = useState<string | null>(null);
  const [selectedDate, setSelectedDate] = useState<string | null>(null);

  const activeCharacterId = useMemo(() => {
    if (!selectedCharacterId) {
      return characters[0]?.id ?? null;
    }
    return characters.some((char) => char.id === selectedCharacterId)
      ? selectedCharacterId
      : (characters[0]?.id ?? null);
  }, [characters, selectedCharacterId]);

  const { entry, loading: entryLoading, fetchEntry } = useDiaryEntry(activeCharacterId);
  const { dates, fetchDates } = useDiaryDates(activeCharacterId);

  const [authed, setAuthed] = useState(false);

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/auth/login");
    } else {
      setAuthed(true);
    }
  }, [router]);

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

  if (!authed) return null;

  return (
    <AppLayout>
      <PageTransition>
        <div className="flex h-full flex-col">
          {/* Header with Title + Tabs — Glass */}
          <div className="shrink-0 border-b border-border bg-background/60 glass-sm">
            <div className="px-4 pt-4 pb-0">
              <h1 className="text-xl font-bold mb-3">{t("title")}</h1>

              {/* Character Avatars Row (Instagram Stories style) */}
              {characters.length > 0 && (
                <div className="flex gap-3 overflow-x-auto pb-3 scrollbar-none">
                  {characters.map((char) => (
                    <button
                      key={char.id}
                      onClick={() => {
                        setSelectedCharacterId(char.id);
                        setSelectedDate(null);
                      }}
                      className="flex flex-col items-center gap-1 shrink-0 cursor-pointer"
                    >
                      <div
                        className={cn(
                          "rounded-full p-0.5 transition-all",
                          activeCharacterId === char.id
                            ? "bg-gradient-to-br from-primary to-primary/60 ring-2 ring-primary/20"
                            : "bg-border"
                        )}
                      >
                        <Avatar className="h-14 w-14 border-2 border-background">
                          <AvatarImage src={char.avatar_url ?? undefined} />
                          <AvatarFallback className="bg-primary/10 text-primary text-sm font-semibold">
                            {char.name[0]?.toUpperCase()}
                          </AvatarFallback>
                        </Avatar>
                      </div>
                      <span className={cn(
                        "text-[11px] max-w-[60px] truncate",
                        activeCharacterId === char.id
                          ? "text-primary font-medium"
                          : "text-muted-foreground"
                      )}>
                        {char.name}
                      </span>
                    </button>
                  ))}
                </div>
              )}

              {/* Sub-tabs */}
              <div className="flex gap-0">
                <button
                  onClick={() => setActiveTab("moments")}
                  className={cn(
                    "flex-1 pb-2.5 text-sm font-medium text-center transition-colors relative cursor-pointer",
                    activeTab === "moments"
                      ? "text-foreground"
                      : "text-muted-foreground hover:text-foreground"
                  )}
                >
                  {t("moments")}
                  {activeTab === "moments" && (
                    <span className="absolute bottom-0 left-1/2 [transform:translateX(-50%)] w-8 h-0.5 rounded-full bg-primary" />
                  )}
                </button>
                <button
                  onClick={() => setActiveTab("diary")}
                  className={cn(
                    "flex-1 pb-2.5 text-sm font-medium text-center transition-colors relative cursor-pointer",
                    activeTab === "diary"
                      ? "text-foreground"
                      : "text-muted-foreground hover:text-foreground"
                  )}
                >
                  {t("diary")}
                  {activeTab === "diary" && (
                    <span className="absolute bottom-0 left-1/2 [transform:translateX(-50%)] w-8 h-0.5 rounded-full bg-primary" />
                  )}
                </button>
                <button
                  onClick={() => setActiveTab("calendar")}
                  className={cn(
                    "flex-1 pb-2.5 text-sm font-medium text-center transition-colors relative cursor-pointer",
                    activeTab === "calendar"
                      ? "text-foreground"
                      : "text-muted-foreground hover:text-foreground"
                  )}
                >
                  {t("calendar")}
                  {activeTab === "calendar" && (
                    <span className="absolute bottom-0 left-1/2 [transform:translateX(-50%)] w-8 h-0.5 rounded-full bg-primary" />
                  )}
                </button>
              </div>
            </div>
          </div>

          {/* Content */}
          <div className="flex-1 overflow-hidden">
            {activeTab === "moments" ? (
              <MomentsFeed characterId={activeCharacterId} />
            ) : activeTab === "diary" ? (
              <div className="h-full overflow-y-auto">
                <div className="mx-auto max-w-2xl px-4 py-6">
                  <div className="flex flex-col md:flex-row gap-6">
                    <div className="w-full md:w-72 shrink-0">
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
            ) : (
              <div className="h-full overflow-y-auto">
                <div className="mx-auto max-w-3xl px-4 py-6">
                  <AnniversaryCalendar characterId={activeCharacterId} />
                </div>
              </div>
            )}
          </div>
        </div>
      </PageTransition>
    </AppLayout>
  );
}
