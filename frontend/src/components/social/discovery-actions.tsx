"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { CalendarDays, Check, Loader2, MoreHorizontal, Sparkles } from "lucide-react";

import {
  type GenerateMomentCharacter,
  useMomentGeneration,
} from "@/components/social/generate-moment-button";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";

interface DiscoveryActionsProps {
  readonly characters: readonly GenerateMomentCharacter[];
  readonly selectedCharacterId: string | null;
  readonly onCharacterSelect: (characterId: string | null) => void;
  readonly onGenerated?: (characterId: string) => void;
  readonly allowGeneration?: boolean;
}

const ALL_CHARACTERS_VALUE = "__all__";
const NOOP_GENERATED = () => undefined;

export function DiscoveryActions({
  characters,
  selectedCharacterId,
  onCharacterSelect,
  onGenerated = NOOP_GENERATED,
  allowGeneration = false,
}: DiscoveryActionsProps) {
  const t = useTranslations("social");
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);
  const { generating, generate } = useMomentGeneration({
    characterId: selectedCharacterId,
    onGenerated,
  });
  const selectedValue = selectedCharacterId ?? ALL_CHARACTERS_VALUE;

  const openCalendar = () => router.push("/social/calendar");

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="hidden size-9 rounded-full shadow-none lg:inline-flex"
            aria-label={t("discoveryActions")}
            title={t("discoveryActions")}
          >
            <MoreHorizontal aria-hidden="true" className="size-4" />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-56 rounded-lg p-1.5">
          <DropdownMenuLabel className="text-xs text-muted-foreground">
            {t("discoveryActions")}
          </DropdownMenuLabel>
          <DropdownMenuLabel className="text-xs text-muted-foreground">
            {t("filterByCharacter")}
          </DropdownMenuLabel>
          <DropdownMenuRadioGroup
            value={selectedValue}
            onValueChange={(value) => onCharacterSelect(value === ALL_CHARACTERS_VALUE ? null : value)}
          >
            <DropdownMenuRadioItem value={ALL_CHARACTERS_VALUE}>
              {t("allCharacters")}
            </DropdownMenuRadioItem>
            {characters.map((character) => (
              <DropdownMenuRadioItem key={character.id} value={character.id}>
                {character.name}
              </DropdownMenuRadioItem>
            ))}
          </DropdownMenuRadioGroup>
          {allowGeneration && selectedCharacterId ? (
            <DropdownMenuItem
              className="rounded-md"
              disabled={generating}
              onSelect={() => void generate(selectedCharacterId)}
            >
              {generating ? (
                <Loader2 aria-hidden="true" className="size-4 animate-spin" />
              ) : (
                <Sparkles aria-hidden="true" className="size-4" />
              )}
              {generating ? t("generating") : t("generateMoment")}
            </DropdownMenuItem>
          ) : allowGeneration && characters.length > 0 ? (
            <DropdownMenuSub>
              <DropdownMenuSubTrigger className="rounded-md" disabled={generating}>
                {generating ? (
                  <Loader2 aria-hidden="true" className="size-4 animate-spin" />
                ) : (
                  <Sparkles aria-hidden="true" className="size-4" />
                )}
                {generating ? t("generating") : t("generateMoment")}
              </DropdownMenuSubTrigger>
              <DropdownMenuSubContent className="w-56 rounded-lg">
                {characters.map((character) => (
                  <DropdownMenuItem
                    key={character.id}
                    className="gap-2.5 rounded-md"
                    disabled={generating}
                    onSelect={() => void generate(character.id)}
                  >
                    <CharacterAvatar character={character} />
                    <span className="truncate">{character.name}</span>
                    {character.id === selectedCharacterId ? (
                      <Check aria-hidden="true" className="ml-auto size-4" />
                    ) : null}
                  </DropdownMenuItem>
                ))}
              </DropdownMenuSubContent>
            </DropdownMenuSub>
          ) : null}
          <DropdownMenuSeparator />
          <DropdownMenuItem className="rounded-md" onSelect={openCalendar}>
            <CalendarDays aria-hidden="true" className="size-4" />
            {t("calendarEntry")}
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
        <SheetTrigger asChild>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="size-9 rounded-full shadow-none lg:hidden"
            aria-label={t("discoveryActions")}
            title={t("discoveryActions")}
          >
            <MoreHorizontal aria-hidden="true" className="size-4" />
          </Button>
        </SheetTrigger>
        <SheetContent side="bottom" className="max-h-[78dvh] rounded-t-lg px-5 pb-[calc(1.25rem+env(safe-area-inset-bottom))] pt-1 shadow-lg">
          <SheetHeader className="px-0 pb-2 pt-5 text-left">
            <SheetTitle>{t("discoveryActions")}</SheetTitle>
            <SheetDescription>{t("discoveryActionsDescription")}</SheetDescription>
          </SheetHeader>

          <div className="space-y-5 overflow-y-auto py-2">
            <div className="space-y-2">
              <label htmlFor="discovery-character-filter" className="text-sm font-medium">
                {t("filterByCharacter")}
              </label>
              <Select
                value={selectedValue}
                onValueChange={(value) => onCharacterSelect(value === ALL_CHARACTERS_VALUE ? null : value)}
              >
                <SelectTrigger id="discovery-character-filter" className="w-full shadow-none">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value={ALL_CHARACTERS_VALUE}>{t("allCharacters")}</SelectItem>
                  {characters.map((character) => (
                    <SelectItem key={character.id} value={character.id}>{character.name}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            {allowGeneration && characters.length > 0 ? (
              <div className="space-y-2">
                <p className="text-sm font-medium">{t("generateMoment")}</p>
                <div className="grid gap-2">
                  {characters.map((character) => (
                    <Button
                      key={character.id}
                      type="button"
                      variant="ghost"
                      className="h-12 justify-start gap-3 rounded-lg px-3"
                      disabled={generating}
                      onClick={() => {
                        void generate(character.id);
                        setMobileOpen(false);
                      }}
                    >
                      <CharacterAvatar character={character} />
                      <span className="truncate">{character.name}</span>
                      {generating ? <Loader2 aria-hidden="true" className="ml-auto size-4 animate-spin" /> : null}
                    </Button>
                  ))}
                </div>
              </div>
            ) : null}

            <Button
              type="button"
              variant="outline"
              className="w-full justify-start rounded-lg shadow-none"
              onClick={() => {
                setMobileOpen(false);
                openCalendar();
              }}
            >
              <CalendarDays aria-hidden="true" className="size-4" />
              {t("calendarEntry")}
            </Button>
          </div>
        </SheetContent>
      </Sheet>
    </>
  );
}

function CharacterAvatar({ character }: { readonly character: GenerateMomentCharacter }) {
  return (
    <Avatar className="size-7 shrink-0">
      <AvatarImage src={character.avatar_url ?? undefined} alt="" />
      <AvatarFallback className="text-[10px]">
        {character.name[0]?.toUpperCase() ?? "?"}
      </AvatarFallback>
    </Avatar>
  );
}
