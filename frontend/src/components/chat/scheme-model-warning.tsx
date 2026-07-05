"use client";

import { useId, useMemo } from "react";
import { useTranslations } from "next-intl";
import { AlertTriangle, Settings } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Character } from "@/hooks/use-characters";
import { usePromptSchemes, type PromptScheme } from "@/hooks/use-prompt-schemes";
import { useTemplates } from "@/hooks/use-prompts";
import { useModelProfiles } from "@/hooks/use-providers";

interface SchemeModelWarningProps {
  character: Character;
  onOpenSettings?: (characterId: string) => void;
}

interface MissingScopeState {
  label: string;
  needsAdminAction: boolean;
}

export function SchemeModelWarning({
  character,
  onOpenSettings,
}: SchemeModelWarningProps) {
  const t = useTranslations("chat");
  const { schemes, loading: schemesLoading } = usePromptSchemes();
  const { templates, loading: templatesLoading } = useTemplates();
  const { profiles, loading: profilesLoading } = useModelProfiles();
  const titleId = useId();
  const descriptionId = useId();

  const loaded = !schemesLoading && !templatesLoading && !profilesLoading;
  const mainChatProfile = profiles.find((profile) => profile.task_type === "main_chat");
  const hasMainChatFallback = Boolean(mainChatProfile?.provider) && Boolean(mainChatProfile?.model);

  const warningState = useMemo(() => {
    if (!loaded || schemes.length === 0) return [];

    const schemeMap = new Map(schemes.map((s) => [s.id, s]));
    const templateMap = new Map(templates.map((t) => [t.id, t]));
    const missing: MissingScopeState[] = [];

    function resolveScopeState(scheme: PromptScheme | undefined, label: string): MissingScopeState | null {
      if (!scheme) return null;
      if (scheme.model_preset_id) return null;
      if (scheme.template_id) {
        const tmpl = templateMap.get(scheme.template_id);
        if (tmpl?.model_preset_id) return null;
      }
      return {
        label,
        needsAdminAction: !hasMainChatFallback,
      };
    }

    if (character.chat_scheme_id) {
      const state = resolveScopeState(schemeMap.get(character.chat_scheme_id), t("schemeWarningChat"));
      if (state) missing.push(state);
    }
    if (character.diary_enabled && character.diary_scheme_id) {
      const state = resolveScopeState(schemeMap.get(character.diary_scheme_id), t("schemeWarningDiary"));
      if (state) missing.push(state);
    }
    if (character.moment_enabled && character.moment_scheme_id) {
      const state = resolveScopeState(schemeMap.get(character.moment_scheme_id), t("schemeWarningMoment"));
      if (state) missing.push(state);
    }
    return missing;
  }, [loaded, schemes, templates, hasMainChatFallback, character, t]);

  if (hasMainChatFallback || warningState.length === 0) return null;

  const missingScopes = warningState.map((item) => item.label);
  const needsAdminAction = warningState.some((item) => item.needsAdminAction);

  return (
    <div
      role="alert"
      aria-labelledby={titleId}
      aria-describedby={descriptionId}
      className="mx-3 my-2 rounded-[1rem] border border-paper-border/24 bg-paper/86 px-4 py-3 text-sm text-foreground shadow-none"
    >
      <div className="flex flex-col gap-3">
        <div className="flex items-start gap-2.5">
          <AlertTriangle aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-primary/80" />
          <div className="space-y-1.5">
            <p id={titleId} className="font-medium text-foreground">{t("schemeWarningTitle")}</p>
            <p id={descriptionId} className="text-xs leading-5 text-muted-foreground">{t("schemeWarningDesc", { scopes: missingScopes.join("、") })}</p>
            <p className="text-xs leading-5 text-muted-foreground">
              {needsAdminAction ? t("schemeWarningAdminAction") : t("schemeWarningSelfFix")}
            </p>
          </div>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          title={t("schemeWarningAction")}
          aria-label={t("schemeWarningAction")}
          onClick={() => onOpenSettings?.(character.id)}
          className="w-fit rounded-md border-paper-border/24 bg-transparent shadow-none hover:bg-paper-muted/52"
        >
          <Settings aria-hidden="true" className="size-3.5" />
          {t("schemeWarningAction")}
        </Button>
      </div>
    </div>
  );
}
