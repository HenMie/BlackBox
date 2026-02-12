"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { isAuthenticated, onAuthStateChanged } from "@/lib/auth";

/**
 * Redirects unauthenticated users to /auth/login.
 * Returns `true` once the client-side auth check has passed.
 */
export function useAuthGuard(): boolean {
  const router = useRouter();
  const [authed, setAuthed] = useState(() => isAuthenticated());

  useEffect(() => {
    return onAuthStateChanged(() => {
      setAuthed(isAuthenticated());
    });
  }, []);

  useEffect(() => {
    if (!authed) {
      router.replace("/auth/login");
    }
  }, [authed, router]);

  return authed;
}
