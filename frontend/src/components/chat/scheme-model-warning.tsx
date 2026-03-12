"use client";

import { useMemo } from "react";
import { useTranslations } from "next-intl";
import { AlertTriangle, Settings } from "lucide-react";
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

/**
 * Proactively warns the user when prompt schemes bound to the current character
 * are missing a model preset (model_preset_id is null).
 *
 * Checks: chat scheme (always), diary scheme (if diary_enabled),
 * moment scheme (if moment_enabled).
 */
export function SchemeModelWarning({
  character,
  onOpenSettings,
}: SchemeModelWarningProps) {
  const t = useTranslations("chat");
  const { schemes, loading: schemesLoading } = usePromptSchemes();
  const { templates, loading: templatesLoading } = useTemplates();
  const { profiles, loading: profilesLoading } = useModelProfiles();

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
    <div className="mx-3 my-2 flex flex-col gap-2 rounded-xl border border-warning/30 bg-warning/10 px-4 py-3 text-sm text-warning-foreground dark:border-yellow-500/30 dark:bg-yellow-500/10 dark:text-yellow-200">
      <div className="flex items-start gap-2.5">
        <AlertTriangle className="mt-0.5 size-4 shrink-0 text-yellow-600 dark:text-yellow-400" />
        <div className="space-y-1">
          <p className="font-medium text-foreground">
            {t("schemeWarningTitle")}
          </p>
          <p className="text-xs text-muted-foreground">
            {t("schemeWarningDesc", { scopes: missingScopes.join("、") })}
          </p>
          <p className="text-xs text-muted-foreground">
            {needsAdminAction
              ? t("schemeWarningAdminAction")
              : t("schemeWarningSelfFix")}
          </p>
        </div>
      </div>
      <button
        type="button"
        onClick={() => onOpenSettings?.(character.id)}
        className="inline-flex w-fit items-center gap-1.5 rounded-lg bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground transition-colors hover:bg-primary/85"
      >
        <Settings className="size-3.5" />
        {t("schemeWarningAction")}
      </button>
    </div>
  );
}
