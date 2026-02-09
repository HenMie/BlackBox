"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { isAuthenticated } from "@/lib/auth";
import { AppLayout } from "@/components/app-layout";
import { PageTransition } from "@/components/motion";
import { MomentsFeed } from "@/components/moments-feed";

export default function MomentsPage() {
  const router = useRouter();

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/auth/login");
    }
  }, [router]);

  if (!isAuthenticated()) return null;

  return (
    <AppLayout>
      <PageTransition>
      <div className="flex h-full flex-col">
        <div className="border-b px-4 py-3 shrink-0">
          <h1 className="text-lg font-semibold">Moments</h1>
        </div>
        <MomentsFeed />
      </div>
      </PageTransition>
    </AppLayout>
  );
}
