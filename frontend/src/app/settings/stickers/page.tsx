"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { ArrowLeft, Sparkles, Sticker } from "lucide-react";
import { AppLayout } from "@/components/app-layout";
import { StickerGrid } from "@/components/sticker-grid";
import { Button } from "@/components/ui/button";
import { useAuthGuard } from "@/hooks/use-auth-guard";

export default function StickerSettingsPage() {
  const t = useTranslations("stickers");
  const ts = useTranslations("settings");
  const tc = useTranslations("common");
  const authed = useAuthGuard();

  if (!authed) return null;

  return (
    <AppLayout>
      <div className="mx-auto flex h-full w-full max-w-6xl flex-col gap-5 px-4 py-5 md:px-6 md:py-6">
        <section className="paper-panel paper-shell rounded-[1.75rem] border border-border/60 bg-background/96 px-5 py-6 shadow-none">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
            <div className="space-y-2">
              <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">
                <Sticker className="size-3.5" />
                <span>{ts("title")}</span>
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <Button variant="ghost" size="icon" className="h-9 w-9 rounded-full" asChild>
                  <Link href="/settings" aria-label={tc("back")} title={tc("back")}>
                    <ArrowLeft className="h-4 w-4" />
                  </Link>
                </Button>
                <h1 className="text-2xl font-semibold tracking-[0.01em]">{t("managementTitle")}</h1>
              </div>
              <p className="max-w-2xl text-sm leading-6 text-muted-foreground">
                在这里整理贴纸包、补充新素材，并保持聊天里使用的贴纸库井然有序。
              </p>
            </div>
            <div className="paper-note flex max-w-md items-start gap-3 rounded-[1.35rem] border border-border/40 bg-background/90 px-4 py-3">
              <div className="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-[1rem] bg-background text-primary">
                <Sparkles className="size-4" />
              </div>
              <div className="space-y-1">
                <p className="text-sm font-medium text-foreground">贴纸管理提示</p>
                <p className="text-sm leading-6 text-muted-foreground">
                  先建贴纸包，再逐张上传并校正标签，方便后续搜索与复用。
                </p>
              </div>
            </div>
          </div>
        </section>

        <section className="paper-note min-h-0 flex-1 overflow-hidden rounded-[1.75rem] border border-border/40 bg-background/96 px-4 py-4 md:px-5 md:py-5">
          <StickerGrid />
        </section>
      </div>
    </AppLayout>
  );
}
