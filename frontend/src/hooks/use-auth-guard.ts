"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { isAuthenticated } from "@/lib/auth";

/**
 * Redirects unauthenticated users to /auth/login.
 * Returns `true` once the client-side auth check has passed.
 */
export function useAuthGuard(): boolean {
  const router = useRouter();
  const [authed, setAuthed] = useState(false);

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/auth/login");
    } else {
      setAuthed(true);
    }
  }, [router]);

  return authed;
}
