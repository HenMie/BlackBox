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
      <div className="flex items-center gap-3 overflow-x-auto scrollbar-none px-4 py-2">
        {showAllOption ? (
          <StoriesItem
            label={t("allCharacters")}
            avatarFallback="✦"
            isSelected={selectedCharacterId === null}
            onClick={() => onSelect(null)}
          />
        ) : null}
        {/* Character items */}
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
      {/* Right fade mask */}
      <div className="pointer-events-none absolute right-0 top-0 bottom-0 w-8 bg-gradient-to-l from-surface-header to-transparent" />
    </div>
  );
}

interface StoriesItemProps {
  label: string;
  avatarSrc?: string;
  avatarFallback: string;
  isSelected: boolean;
  onClick: () => void;
}

function StoriesItem({ label, avatarSrc, avatarFallback, isSelected, onClick }: StoriesItemProps) {
  return (
    <motion.button
      onClick={onClick}
      className="flex flex-col items-center gap-1 shrink-0"
      whileTap={{ scale: 0.9 }}
    >
      <Avatar
        className={cn(
          "size-10 transition-all",
          isSelected
            ? "ring-2 ring-primary ring-offset-2 ring-offset-background"
            : "opacity-60 hover:opacity-100"
        )}
      >
        {avatarSrc && <AvatarImage src={avatarSrc} />}
        <AvatarFallback className="bg-primary/10 text-primary text-xs font-medium">
          {avatarFallback}
        </AvatarFallback>
      </Avatar>
      <span
        className={cn(
          "text-[10px] text-center truncate w-12",
          isSelected ? "text-foreground font-medium" : "text-muted-foreground"
        )}
      >
        {label}
      </span>
    </motion.button>
  );
}
