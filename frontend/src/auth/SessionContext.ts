import { createContext, useContext, useSyncExternalStore } from "react";
import type { BrowserSession } from "./session";

export const SessionContext = createContext<BrowserSession | null>(null);

export function useSession() {
  const session = useContext(SessionContext);
  if (!session) throw new Error("Missing browser session");
  return session;
}

export function useIdentity() {
  const session = useSession();
  return useSyncExternalStore(session.subscribe, session.snapshot);
}

export function useAccess() {
  const snapshot = useIdentity();
  if (snapshot.kind !== "active")
    throw new Error("Protected view requires an active session");
  return snapshot;
}
