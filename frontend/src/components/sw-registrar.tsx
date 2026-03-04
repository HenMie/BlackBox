"use client";

import { useEffect } from "react";

const SHELL_CACHE_PREFIX = "blackbox-shell";

async function unregisterAllServiceWorkers() {
  if (!("serviceWorker" in navigator)) return;
  const registrations = await navigator.serviceWorker.getRegistrations();
  await Promise.all(registrations.map((registration) => registration.unregister()));
}

async function clearShellCaches() {
  if (typeof window === "undefined" || !("caches" in window)) return;
  const keys = await caches.keys();
  const targets = keys.filter((key) => key.startsWith(SHELL_CACHE_PREFIX));
  await Promise.all(targets.map((key) => caches.delete(key)));
}

export function ServiceWorkerRegistrar() {
  useEffect(() => {
    if (!("serviceWorker" in navigator)) return;

    if (process.env.NODE_ENV !== "production") {
      void unregisterAllServiceWorkers();
      void clearShellCaches();
      return;
    }

    navigator.serviceWorker.register("/sw.js").catch(() => {
      // SW registration failed, non-critical
    });
  }, []);

  return null;
}
