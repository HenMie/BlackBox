"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { getUserRole } from "@/lib/auth";

/** Sends legacy user-facing URLs to the administrator web entry point. */
export function AdminOnlyRedirect() {
  const router = useRouter();
  const authenticated = useAuthGuard();

  useEffect(() => {
    if (!authenticated) return;
    router.replace(getUserRole() === "admin" ? "/admin" : "/forbidden");
  }, [authenticated, router]);

  return null;
}
