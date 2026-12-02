import type { QueryClient } from "@tanstack/react-query";
import Keycloak from "keycloak-js";
import { z } from "zod";
import { ApiFailure, createApi } from "../api/client";
import { createUpload } from "../api/upload";
import type { components } from "../api/generated";
import { rememberReturnRoute, takeReturnRoute } from "./returnRoute";

export type UserAccess = components["schemas"]["UserAccess"];

const userAccess: z.ZodType<UserAccess> = z.object({
  id: z.uuid(),
  roles: z.array(z.string()),
  departments: z.array(z.uuid()),
  sources: z.array(z.uuid()),
});

type Snapshot =
  | { kind: "loading" | "denied" | "unavailable" }
  | { kind: "anonymous"; returnTo: string }
  | { kind: "active"; access: UserAccess; scope: string; returnTo: string };

export class BrowserSession {
  #snapshot: Snapshot = { kind: "loading" };
  #listeners = new Set<() => void>();
  #cleanups = new Set<
    (api?: ReturnType<typeof createApi>) => Promise<unknown>
  >();
  #adapter?: Keycloak;
  #boot?: Promise<void>;
  #refresh?: Promise<string>;
  #recognize?: Promise<void>;
  #revision = 0;
  #returnTo = "/";
  #channel?: BroadcastChannel;
  #closed = false;

  readonly api = createApi(this);
  readonly upload = createUpload(this);

  constructor(private readonly queryClient: QueryClient) {}

  subscribe = (listener: () => void) => {
    this.#listeners.add(listener);
    return () => this.#listeners.delete(listener);
  };

  snapshot = () => this.#snapshot;

  onLogout = (
    cleanup: (api?: ReturnType<typeof createApi>) => Promise<unknown>,
  ) => {
    this.#cleanups.add(cleanup);
    return () => {
      this.#cleanups.delete(cleanup);
    };
  };

  start = () => (this.#boot ??= this.#initialize());

  async #initialize() {
    try {
      const response = await fetch("/workspace-config.json", {
        cache: "no-store",
        credentials: "same-origin",
        redirect: "error",
      });
      if (!response.ok) throw new Error("Workspace configuration unavailable");
      const { realm } = z
        .object({ realm: z.string().regex(/^[a-zA-Z0-9_-]{1,128}$/) })
        .parse(await response.json());
      if (this.#closed) return;
      const adapter = new Keycloak({
        url: location.origin,
        realm,
        clientId: "support-browser",
      });
      this.#adapter = adapter;
      this.#channel =
        typeof BroadcastChannel === "function"
          ? new BroadcastChannel("support:session")
          : undefined;
      this.#channel?.addEventListener("message", (event) => {
        const identity = this.#logoutIdentity();
        if (identity && event.data === identity && !this.#closed) {
          void this.#closeWithCleanup().finally(() => adapter.clearToken());
        }
      });
      const { pathname, search, hash } = location;
      const callback = pathname === "/auth/callback";
      const preserve = !callback && pathname !== "/signed-out";
      if (preserve) rememberReturnRoute(pathname + search + hash);
      const authenticated = await adapter.init({
        ...(preserve ? { onLoad: "check-sso" as const } : {}),
        pkceMethod: "S256",
        checkLoginIframe: false,
        logoutMethod: "POST",
        responseMode: "fragment",
        redirectUri: this.#callback,
      });
      this.#returnTo = takeReturnRoute();
      if (this.#closed) return;
      if (authenticated && adapter.token) {
        await this.#identify(adapter.token);
        if (this.#closed) return;
        window.addEventListener("focus", this.verifyScope);
        document.addEventListener("visibilitychange", this.verifyScope);
      } else {
        this.#set({ kind: "anonymous", returnTo: this.#returnTo });
      }
    } catch {
      if (!this.#closed) this.#set({ kind: "unavailable" });
    }
  }

  get #callback() {
    return `${location.origin}/auth/callback`;
  }

  login = async (target: string) => {
    if (!this.#adapter) return;
    rememberReturnRoute(target);
    try {
      await this.#adapter.login({ redirectUri: this.#callback });
    } catch {
      this.#set({ kind: "unavailable" });
    }
  };

  #logoutIdentity() {
    const claims = this.#adapter?.tokenParsed;
    return claims?.iss && claims.sub && claims.sid
      ? JSON.stringify(["logout", claims.iss, claims.sub, claims.sid])
      : undefined;
  }

  async #closeWithCleanup() {
    const token = this.#adapter?.token;
    const cleanupApi = token
      ? createApi({ token: async () => token, renew: async () => token })
      : undefined;
    const cleanups = [...this.#cleanups];
    this.#cleanups.clear();
    const pending = Promise.allSettled(
      cleanups.map(async (cleanup) => cleanup(cleanupApi)),
    );
    this.#end();
    let timer: ReturnType<typeof setTimeout> | undefined;
    try {
      await Promise.race([
        pending,
        new Promise<void>((resolve) => {
          timer = setTimeout(resolve, 1200);
        }),
      ]);
    } finally {
      clearTimeout(timer);
    }
  }

  logout = async () => {
    if (this.#closed) return;
    const adapter = this.#adapter;
    const identity = this.#logoutIdentity();
    if (identity) this.#channel?.postMessage(identity);
    await this.#closeWithCleanup();
    if (adapter) {
      try {
        await adapter.logout({ redirectUri: `${location.origin}/signed-out` });
      } catch {
        await adapter.clearToken();
        location.replace("/signed-out");
      }
    }
  };

  #set(snapshot: Snapshot) {
    this.#snapshot = snapshot;
    for (const listener of this.#listeners) listener();
  }

  #resetScope() {
    this.#revision++;
    void this.queryClient.cancelQueries();
    this.queryClient.clear();
  }

  #end() {
    this.#closed = true;
    this.#channel?.close();
    this.#channel = undefined;
    window.removeEventListener("focus", this.verifyScope);
    document.removeEventListener("visibilitychange", this.verifyScope);
    takeReturnRoute();
    this.#resetScope();
    this.#set({ kind: "anonymous", returnTo: "/" });
  }

  async #identify(token: string) {
    const revision = this.#revision;
    const response = await fetch("/api/v1/users/me", {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
      credentials: "same-origin",
      redirect: "error",
    });
    if (revision !== this.#revision) return;
    if (response.status === 403 || response.status === 401) {
      this.#resetScope();
      this.#set(
        response.status === 403
          ? { kind: "denied" }
          : { kind: "anonymous", returnTo: this.#returnTo },
      );
      return;
    }
    if (!response.ok) throw await ApiFailure.from(response);
    const access = userAccess.parse(await response.json());
    if (revision !== this.#revision) return;
    const scope = JSON.stringify([
      access.id,
      access.roles,
      access.departments,
      access.sources,
    ]);
    if (this.#snapshot.kind === "active" && scope !== this.#snapshot.scope)
      this.#resetScope();
    this.#set({ kind: "active", access, scope, returnTo: this.#returnTo });
  }

  verifyScope = () => {
    if (
      document.visibilityState === "hidden" ||
      this.#snapshot.kind !== "active" ||
      this.#recognize
    )
      return;
    this.#recognize = this.token()
      .then((token) => this.#identify(token))
      .catch(() => undefined)
      .finally(() => {
        this.#recognize = undefined;
      });
  };

  token = () => this.#validToken(30);

  renew = async (rejectedToken: string) => {
    if (this.#refresh) await this.#refresh;
    return this.#validToken(this.#adapter?.token === rejectedToken ? -1 : 30);
  };

  async #validToken(minValidity: number) {
    const adapter = this.#adapter;
    if (this.#snapshot.kind !== "active" || !adapter || this.#closed) {
      throw new ApiFailure(401, "session_expired");
    }
    this.#refresh ??= (async () => {
      try {
        const renewed = await adapter.updateToken(minValidity);
        if (!adapter.token || this.#closed)
          throw new ApiFailure(401, "session_expired");
        if (renewed) await this.#identify(adapter.token);
        if (this.#snapshot.kind !== "active") {
          throw new ApiFailure(
            this.#snapshot.kind === "denied" ? 403 : 401,
            "session_expired",
          );
        }
        return adapter.token;
      } catch (error) {
        if (!adapter.token && !this.#closed) this.#end();
        throw error;
      }
    })().finally(() => {
      this.#refresh = undefined;
    });
    return this.#refresh;
  }
}
