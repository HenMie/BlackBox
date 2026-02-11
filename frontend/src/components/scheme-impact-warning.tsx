"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { AlertTriangle } from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { fetchSchemeBoundCharacters } from "@/hooks/use-prompt-schemes";

interface SchemeImpactWarningProps {
  schemeId: string;
  currentCharacterId: string;
}

export function SchemeImpactWarning({
  schemeId,
  currentCharacterId,
}: SchemeImpactWarningProps) {
  const t = useTranslations("character");
  const [otherCharacters, setOtherCharacters] = useState<
    Array<{ id: string; name: string; avatar_url: string | null }>
  >([]);

  useEffect(() => {
    let cancelled = false;
    fetchSchemeBoundCharacters(schemeId).then((chars) => {
      if (cancelled) return;
      setOtherCharacters(
        chars.filter((c) => c.id !== currentCharacterId)
      );
    }).catch(() => {
      if (!cancelled) setOtherCharacters([]);
    });
    return () => {
      cancelled = true;
    };
  }, [schemeId, currentCharacterId]);

  if (otherCharacters.length === 0) return null;

  return (
    <div className="flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-sm text-amber-600 dark:text-amber-400">
      <AlertTriangle className="size-4 shrink-0 mt-0.5" />
      <div className="space-y-1.5">
        <p>{t("impactWarning")}</p>
        <div className="flex flex-wrap gap-2">
          {otherCharacters.map((c) => (
            <div
              key={c.id}
              className="flex items-center gap-1.5 rounded-full bg-amber-500/10 px-2 py-0.5"
            >
              <Avatar className="h-4 w-4">
                <AvatarImage src={c.avatar_url ?? undefined} />
                <AvatarFallback className="text-[8px]">
                  {c.name[0]?.toUpperCase()}
                </AvatarFallback>
              </Avatar>
              <span className="text-xs font-medium">{c.name}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
