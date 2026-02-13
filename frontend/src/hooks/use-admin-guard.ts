"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getUserRole } from "@/lib/auth";
import { useAuthGuard } from "@/hooks/use-auth-guard";

/**
 * Redirects non-admin users to `/`.
 * Returns `true` once auth check confirms admin role.
 */
export function useAdminGuard(): boolean {
  const authed = useAuthGuard();
  const router = useRouter();
  const [isAdmin, setIsAdmin] = useState(false);

  useEffect(() => {
    if (authed) {
      const role = getUserRole();
      if (role !== "admin") {
        router.replace("/");
      } else {
        setIsAdmin(true);
      }
    }
  }, [authed, router]);

  return authed && isAdmin;
}
