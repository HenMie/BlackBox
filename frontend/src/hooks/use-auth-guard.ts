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
  const [authState, setAuthState] = useState<Readonly<{
    authenticated: boolean;
    ready: boolean;
  }>>({
    authenticated: false,
    ready: false,
  });

  useEffect(() => {
    const syncAuthState = () => {
      setAuthState({
        authenticated: isAuthenticated(),
        ready: true,
      });
    };

    syncAuthState();
    return onAuthStateChanged(syncAuthState);
  }, []);

  useEffect(() => {
    if (authState.ready && !authState.authenticated) {
      router.replace("/auth/login");
    }
  }, [authState, router]);

  return authState.ready && authState.authenticated;
}
