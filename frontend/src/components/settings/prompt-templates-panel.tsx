"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { PromptManagementDialog } from "@/components/prompt-management-dialog";
import { SettingsPanelCard, SettingsPanelIntro } from "@/components/settings/settings-panel-layout";
import { Button } from "@/components/ui/button";

export function PromptTemplatesPanel() {
  const t = useTranslations("settings");
  const [promptDialogOpen, setPromptDialogOpen] = useState(false);

  return (
    <div className="space-y-6">
      <SettingsPanelIntro
        title={t("promptTemplates")}
        description={t("promptTemplatesDesc")}
        action={
          <Button variant="outline" onClick={() => setPromptDialogOpen(true)}>
            {t("manageTemplates")}
          </Button>
        }
      />
      <SettingsPanelCard description={t("promptTemplatesDesc")}>
        <p className="text-sm leading-6 text-muted-foreground">
          {t("promptTemplatesDesc")}
        </p>
      </SettingsPanelCard>
      <PromptManagementDialog
        open={promptDialogOpen}
        onOpenChange={setPromptDialogOpen}
      />
    </div>
  );
}
