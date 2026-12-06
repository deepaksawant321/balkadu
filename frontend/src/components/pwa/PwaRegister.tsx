"use client";

import { useEffect } from "react";

/** Registers the service worker in production only (in development it would serve stale pages). */
export function PwaRegister() {
  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || !("serviceWorker" in navigator)) return;
    navigator.serviceWorker.register("/sw.js").catch(() => {
      // The app works without it.
    });
  }, []);
  return null;
}
