"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { isAuthenticated } from "@/lib/auth";
import { AppLayout } from "@/components/app-layout";
import { PageTransition } from "@/components/motion";
import { MemoryManager } from "@/components/memory/memory-manager";
import { Button } from "@/components/ui/button";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";

export default function MemorySettingsPage() {
  const router = useRouter();
  const t = useTranslations("memory");
  const ts = useTranslations("settings");
  const [authed, setAuthed] = useState(false);

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/auth/login");
    } else {
      setAuthed(true);
    }
  }, [router]);

  if (!authed) return null;

  return (
    <AppLayout>
      <PageTransition>
        <div className="flex h-full flex-col">
          <div className="border-b px-4 pt-4 pb-3 shrink-0 flex items-center gap-3">
            <Link href="/settings">
              <Button variant="ghost" size="icon" className="h-8 w-8">
                <ArrowLeft className="h-4 w-4" />
              </Button>
            </Link>
            <div className="flex items-center gap-1.5">
              <span className="text-sm text-muted-foreground">{ts("title")} /</span>
              <h1 className="text-xl font-bold">{t("manageMemory")}</h1>
            </div>
          </div>
          <div className="flex-1 overflow-y-auto">
            <div className="mx-auto max-w-3xl p-4 md:p-6">
              <MemoryManager />
            </div>
          </div>
        </div>
      </PageTransition>
    </AppLayout>
  );
}
