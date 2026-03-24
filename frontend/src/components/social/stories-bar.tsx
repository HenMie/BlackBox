"use client";

import { useTranslations } from "next-intl";
import { motion } from "framer-motion";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { cn } from "@/lib/utils";
import type { Character } from "@/hooks/use-characters";

interface StoriesBarProps {
  characters: Character[];
  selectedCharacterId: string | null; // null = show all (mixed feed)
  onSelect: (characterId: string | null) => void;
  showAllOption?: boolean;
}

export function StoriesBar({
  characters,
  selectedCharacterId,
  onSelect,
  showAllOption = true,
}: StoriesBarProps) {
  const t = useTranslations("social");

  return (
    <div className="relative">
      <div className="flex items-start gap-2 overflow-x-auto px-2 py-1.5 scrollbar-none md:gap-3">
        {showAllOption ? (
          <StoriesItem
            label={t("allCharacters")}
            avatarFallback="✦"
            isSelected={selectedCharacterId === null}
            onClick={() => onSelect(null)}
            highlight="all"
          />
        ) : null}
        {characters.map((char) => (
          <StoriesItem
            key={char.id}
            label={char.name}
            avatarSrc={char.avatar_url ?? undefined}
            avatarFallback={char.name[0]?.toUpperCase() ?? "?"}
            isSelected={selectedCharacterId === char.id}
            onClick={() => {
              if (showAllOption && selectedCharacterId === char.id) {
                onSelect(null);
                return;
              }
              onSelect(char.id);
            }}
          />
        ))}
      </div>
      <div className="pointer-events-none absolute inset-y-0 right-0 w-10 bg-gradient-to-l from-background via-background/76 to-transparent" />
    </div>
  );
}

interface StoriesItemProps {
  label: string;
  avatarSrc?: string;
  avatarFallback: string;
  isSelected: boolean;
  onClick: () => void;
  highlight?: "all" | "character";
}

function StoriesItem({
  label,
  avatarSrc,
  avatarFallback,
  isSelected,
  onClick,
  highlight = "character",
}: StoriesItemProps) {
  return (
    <motion.button
      type="button"
      onClick={onClick}
      aria-label={label}
      aria-pressed={isSelected}
      className={cn(
        "group flex shrink-0 flex-col items-center gap-2 rounded-[22px] border px-3 py-2.5 text-center transition-colors duration-200",
        isSelected
          ? "border-primary/24 bg-primary/8 shadow-[0_14px_32px_-24px_rgba(15,23,42,0.14)]"
          : "border-transparent bg-transparent hover:border-border/60 hover:bg-background/70",
      )}
      whileTap={{ scale: 0.96 }}
    >
      <Avatar
        className={cn(
          "size-11 ring-1 ring-transparent transition-all duration-200",
          isSelected
            ? "ring-primary/40 ring-offset-2 ring-offset-card"
            : "opacity-75 group-hover:opacity-100",
        )}
      >
        {avatarSrc && <AvatarImage src={avatarSrc} />}
        <AvatarFallback
          className={cn(
            "text-xs font-semibold",
            highlight === "all"
              ? "bg-primary/15 text-primary"
              : "bg-primary/10 text-primary",
          )}
        >
          {avatarFallback}
        </AvatarFallback>
      </Avatar>
      <span
        className={cn(
          "max-w-[3.8rem] truncate text-[11px] leading-4",
          isSelected ? "font-semibold text-foreground" : "text-muted-foreground",
        )}
      >
        {label}
      </span>
    </motion.button>
  );
}
