"use client";

import { useSyncExternalStore } from "react";

const subscribe = (cb: () => void) => {
  window.addEventListener("online", cb);
  window.addEventListener("offline", cb);
  return () => {
    window.removeEventListener("online", cb);
    window.removeEventListener("offline", cb);
  };
};

/** True while the device has no connection (the server render assumes online). */
export const useOnline = () =>
  useSyncExternalStore(
    subscribe,
    () => navigator.onLine,
    () => true,
  );

/** A calm note when the connection drops: practice keeps working, anything that needs the service waits. */
export function OfflineBanner() {
  const online = useOnline();
  if (online) return null;
  return (
    <p role="status" className="bg-warning-soft px-4 py-2 text-center text-small font-semibold text-text">
      You&apos;re offline. Lessons you&apos;ve already opened still work; asking questions and new journeys need the internet.
    </p>
  );
}
