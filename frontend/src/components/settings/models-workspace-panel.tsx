"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { ModelPresetSection } from "@/components/settings/model-preset-section";
import { ModelTaskAssignmentSectionV2 } from "@/components/settings/model-task-assignment-section-v2";
import { SettingsPanelIntro } from "@/components/settings/settings-panel-layout";

export function ModelsWorkspacePanel() {
  const t = useTranslations("settings");
  const [presetsVersion, setPresetsVersion] = useState(0);

  return (
    <div className="space-y-6">
      <SettingsPanelIntro
        title={t("modelAssignment")}
        description={t("modelAssignmentDesc")}
      />
      <ModelPresetSection onPresetsChanged={() => setPresetsVersion((value) => value + 1)} />
      <ModelTaskAssignmentSectionV2 presetsVersion={presetsVersion} />
    </div>
  );
}
