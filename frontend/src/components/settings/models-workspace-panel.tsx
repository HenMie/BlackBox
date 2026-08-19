"use client";

import { useTranslations } from "next-intl";
import { ModelTaskAssignmentSectionV2 } from "@/components/settings/model-task-assignment-section-v2";
import { SettingsPanelIntro } from "@/components/settings/settings-panel-layout";

export function ModelsWorkspacePanel() {
  const t = useTranslations("settings");
  return (
    <div className="space-y-6">
      <SettingsPanelIntro
        title={t("modelsWorkspaceTitle")}
        description={t("modelsWorkspaceDesc")}
      />
      <ModelTaskAssignmentSectionV2 />
    </div>
  );
}
