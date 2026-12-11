"use client";

import { useEffect } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { getUserRole, isAuthenticated, logoutSession } from "@/lib/auth";

export default function ForbiddenPage() {
  const t = useTranslations("errors.forbidden");

  useEffect(() => {
    if (isAuthenticated() && getUserRole() !== "admin") {
      void logoutSession();
    }
  }, []);

  return (
    <main className="flex min-h-dvh items-center justify-center bg-background px-4 py-10 text-foreground sm:px-6">
      <section className="paper-panel paper-shell w-full max-w-xl rounded-[1.75rem] border border-paper-border/60 bg-paper px-6 py-8 shadow-none sm:px-8 sm:py-10">
        <div className="mb-6 flex items-start justify-between gap-4 border-b border-paper-border/60 pb-5">
          <div className="space-y-2">
            <h1 className="text-2xl font-semibold tracking-tight sm:text-[1.75rem]">
              {t("title")}
            </h1>
            <p className="text-sm leading-6 text-muted-foreground">
              {t("subtitle")}
            </p>
          </div>
          <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-destructive/10 text-destructive">
            <ShieldAlert className="size-6" aria-hidden="true" />
          </div>
        </div>

        <div className="space-y-5">
          <div className="rounded-2xl border border-paper-border/50 bg-paper-muted/50 px-4 py-4 text-sm leading-6 text-muted-foreground">
            {t("description")}
          </div>

          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs leading-5 text-muted-foreground">
              {t("hint")}
            </p>
            <Button asChild variant="outline" className="min-w-36 rounded-full">
              <Link href="/auth/login">{t("action")}</Link>
            </Button>
          </div>
        </div>
      </section>
    </main>
  );
}
