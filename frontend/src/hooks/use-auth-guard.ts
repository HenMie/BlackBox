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
  const [authed, setAuthed] = useState(false);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const syncAuthState = () => {
      setAuthed(isAuthenticated());
      setReady(true);
    };

    syncAuthState();
    return onAuthStateChanged(syncAuthState);
  }, []);

  useEffect(() => {
    if (ready && !authed) {
      router.replace("/auth/login");
    }
  }, [authed, ready, router]);

  return ready && authed;
}
