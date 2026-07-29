"use client";

import { useEffect, type ReactNode } from "react";
import { getAccessToken, onAuthStateChanged } from "@/lib/auth";
import { runSessionResets } from "@/lib/session-reset";

export function SessionResetBoundary({ children }: Readonly<{ children: ReactNode }>) {
  useEffect(
    () =>
      onAuthStateChanged(() => {
        if (!getAccessToken()) {
          runSessionResets();
        }
      }),
    [],
  );

  return children;
}
