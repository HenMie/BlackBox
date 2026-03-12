"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { getUserRole } from "@/lib/auth";
import { useAuthGuard } from "@/hooks/use-auth-guard";

/**
 * Redirects non-admin users to an explicit forbidden screen.
 * Returns `true` once auth check confirms admin role.
 */
export function useAdminGuard(): boolean {
  const authed = useAuthGuard();
  const router = useRouter();
  const isAdmin = authed && getUserRole() === "admin";

  useEffect(() => {
    if (authed && !isAdmin) {
      router.replace("/forbidden");
    }
  }, [authed, isAdmin, router]);

  return isAdmin;
}
