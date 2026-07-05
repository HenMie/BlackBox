"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { AlertTriangle } from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { fetchSchemeBoundCharacters } from "@/hooks/use-prompt-schemes";
import { ApiError } from "@/lib/api";

interface SchemeImpactWarningProps {
  schemeId: string;
  currentCharacterId: string;
}

function resolveImpactError(error: unknown, fallback: string) {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message;
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

export function SchemeImpactWarning({
  schemeId,
  currentCharacterId,
}: SchemeImpactWarningProps) {
  const t = useTranslations("character");
  const impactLoadFailedText = t("impactLoadFailed");
  const errorTitleId = useId();
  const errorDetailId = useId();
  const warningTitleId = useId();
  const affectedListId = useId();
  const [otherCharacters, setOtherCharacters] = useState<
    Array<{ id: string; name: string; avatar_url: string | null }>
  >([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);

  const loadCharacters = useCallback(async () => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    const requestSchemeId = schemeId;
    const requestCharacterId = currentCharacterId;
    try {
      const chars = await fetchSchemeBoundCharacters(requestSchemeId);
      if (requestSeqRef.current !== requestSeq) return;
      setOtherCharacters(chars.filter((c) => c.id !== requestCharacterId));
      setLoadError(null);
    } catch (error) {
      if (requestSeqRef.current !== requestSeq) return;
      setLoadError(resolveImpactError(error, impactLoadFailedText));
    }
  }, [currentCharacterId, impactLoadFailedText, schemeId]);

  useEffect(() => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    const requestSchemeId = schemeId;
    const requestCharacterId = currentCharacterId;
    fetchSchemeBoundCharacters(requestSchemeId).then((chars) => {
      if (requestSeqRef.current !== requestSeq) return;
      setOtherCharacters(chars.filter((c) => c.id !== requestCharacterId));
      setLoadError(null);
    }).catch((error) => {
      if (requestSeqRef.current !== requestSeq) return;
      setLoadError(resolveImpactError(error, impactLoadFailedText));
    });
    return () => {
      requestSeqRef.current += 1;
    };
  }, [schemeId, currentCharacterId, impactLoadFailedText]);

  if (loadError) {
    return (
      <div
        role="alert"
        aria-labelledby={errorTitleId}
        aria-describedby={errorDetailId}
        className="space-y-2 rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive"
      >
        <div className="flex items-start gap-2">
          <AlertTriangle aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
          <div className="space-y-1">
            <p id={errorTitleId} className="font-medium">{impactLoadFailedText}</p>
            <p id={errorDetailId} className="text-xs text-muted-foreground">{loadError}</p>
          </div>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="h-8 rounded-lg bg-background/80 text-xs"
          onClick={() => void loadCharacters()}
          aria-label={t("retryLoad")}
          title={t("retryLoad")}
        >
          {t("retryLoad")}
        </Button>
      </div>
    );
  }

  if (otherCharacters.length === 0) return null;

  return (
    <div
      role="status"
      aria-labelledby={warningTitleId}
      aria-describedby={affectedListId}
      className="flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-sm text-amber-600 dark:text-amber-400"
    >
      <AlertTriangle aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
      <div className="space-y-1.5">
        <p id={warningTitleId}>{t("impactWarning")}</p>
        <ul
          id={affectedListId}
          aria-label={t("impactAffectedCharacters")}
          className="flex flex-wrap gap-2"
        >
          {otherCharacters.map((c) => (
            <li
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
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
