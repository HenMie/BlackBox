"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { ModelPresetSection } from "@/components/settings/model-preset-section";
import { ModelTaskAssignmentSectionV2 } from "@/components/settings/model-task-assignment-section-v2";
import { SettingsPanelCard, SettingsPanelIntro } from "@/components/settings/settings-panel-layout";

export function ModelsWorkspacePanel() {
  const t = useTranslations("settings");
  const [presetsVersion, setPresetsVersion] = useState(0);

  return (
    <div className="space-y-6">
      <SettingsPanelIntro
        title={t("modelsWorkspaceTitle")}
        description={t("modelsWorkspaceDesc")}
      />
      <SettingsPanelCard
        title={t("modelsWorkspacePresetLibraryTitle")}
        description={t("modelsWorkspacePresetLibraryDesc")}
      >
        <ModelPresetSection onPresetsChanged={() => setPresetsVersion((value) => value + 1)} />
      </SettingsPanelCard>
      <ModelTaskAssignmentSectionV2 presetsVersion={presetsVersion} />
    </div>
  );
}
