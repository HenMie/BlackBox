"use client";

import { useEffect, useRef, type ReactNode } from "react";
import { onAuthStateChanged } from "@/lib/auth";
import { getSessionEpoch, runSessionResets } from "@/lib/session-reset";

export function SessionResetBoundary({ children }: Readonly<{ children: ReactNode }>) {
  const observedEpochRef = useRef(getSessionEpoch());

  useEffect(
    () =>
      onAuthStateChanged(() => {
        const nextEpoch = getSessionEpoch();
        if (nextEpoch === observedEpochRef.current) return;
        observedEpochRef.current = nextEpoch;
        runSessionResets();
      }),
    [],
  );

  return children;
}
