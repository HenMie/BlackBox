"use client";

import { useTranslations } from "next-intl";
import { StickerGrid } from "@/components/sticker-grid";
import { SettingsPanelIntro } from "@/components/settings/settings-panel-layout";

export function StickerManagementPanel() {
  const t = useTranslations("stickers");

  return (
    <div className="space-y-6">
      <SettingsPanelIntro
        title={t("managementTitle")}
        description={t("managementDesc")}
      />
      <section className="rounded-[28px] border border-border/60 bg-card/70 p-4 shadow-sm">
        <div className="h-[34rem] min-h-[28rem]">
          <StickerGrid />
        </div>
      </section>
    </div>
  );
}
