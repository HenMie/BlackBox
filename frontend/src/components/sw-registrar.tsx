"use client";

import { useEffect } from "react";

const SHELL_CACHE_PREFIX = "blackbox-shell";

function reportServiceWorkerError(operation: string, error: unknown) {
  console.error(`Service worker ${operation} failed`, error);
}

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
      void unregisterAllServiceWorkers().catch((error) => {
        reportServiceWorkerError("unregister", error);
      });
      void clearShellCaches().catch((error) => {
        reportServiceWorkerError("cache cleanup", error);
      });
      return;
    }

    navigator.serviceWorker.register("/sw.js").catch((error) => {
      reportServiceWorkerError("registration", error);
    });
  }, []);

  return null;
}
