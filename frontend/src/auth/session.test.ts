import { deferred } from "../test/deferred";
import { QueryClient } from "@tanstack/react-query";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { BrowserSession } from "./session";

const adapter = vi.hoisted(() => ({
  token: "original-token",
  tokenParsed: { iss: "realm", sub: "user", sid: "session" },
  init: vi.fn(),
  updateToken: vi.fn(),
  clearToken: vi.fn(),
  login: vi.fn(),
  logout: vi.fn(),
}));

vi.mock("keycloak-js", () => ({
  default: class {
    constructor() {
      return adapter;
    }
  },
}));

const access = {
  id: "123e4567-e89b-42d3-a456-426614174000",
  roles: ["support_manager"],
  departments: [],
  sources: [],
};

beforeEach(() => {
  vi.resetAllMocks();
  vi.stubGlobal("BroadcastChannel", undefined);
  window.history.replaceState(null, "", "/auth/callback");
  sessionStorage.clear();
  adapter.token = "original-token";
  adapter.init.mockResolvedValue(true);
  adapter.updateToken.mockResolvedValue(false);
});

afterEach(() => {
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
});

function responses(...users: Response[]) {
  const mock = vi
    .fn()
    .mockResolvedValueOnce(Response.json({ realm: "synthetic" }));
  for (const user of users) mock.mockResolvedValueOnce(user);
  vi.stubGlobal("fetch", mock);
  return mock;
}

it("shares refresh and evicts data when PostgreSQL application grants change", async () => {
  const cache = new QueryClient();
  cache.setQueryData(["restricted"], { text: "synthetic" });
  responses(
    Response.json(access),
    Response.json({ ...access, roles: ["auditor"] }),
  );
  const session = new BrowserSession(cache);
  await session.start();
  adapter.updateToken.mockImplementation(async () => {
    await Promise.resolve();
    adapter.token = "fresh-token";
    return true;
  });
  await expect(
    Promise.all([session.token(), session.token()]),
  ).resolves.toEqual(["fresh-token", "fresh-token"]);
  expect(adapter.updateToken).toHaveBeenCalledOnce();
  expect(cache.getQueryData(["restricted"])).toBeUndefined();
  expect(session.snapshot()).toMatchObject({
    kind: "active",
    access: { roles: ["auditor"] },
  });
  await session.logout();
  expect(session.snapshot().kind).toBe("anonymous");
});

it("fails closed on a denied bootstrap and makes no refresh request", async () => {
  const fetcher = responses(new Response(null, { status: 403 }));
  const session = new BrowserSession(new QueryClient());
  await session.start();
  expect(session.snapshot()).toEqual({ kind: "denied" });
  await expect(session.token()).rejects.toMatchObject({ status: 401 });
  expect(fetcher).toHaveBeenCalledTimes(2);
  expect(adapter.updateToken).not.toHaveBeenCalled();
  await session.logout();
});

it("uses the adapter's top-level callback and logs out without token persistence", async () => {
  responses(Response.json(access));
  const session = new BrowserSession(new QueryClient());
  await session.start();
  expect(adapter.init).toHaveBeenCalledWith(
    expect.objectContaining({
      checkLoginIframe: false,
      pkceMethod: "S256",
      logoutMethod: "POST",
    }),
  );
  expect(sessionStorage.length).toBe(0);
  await session.logout();
  expect(adapter.logout).toHaveBeenCalledWith({
    redirectUri: `${location.origin}/signed-out`,
  });
});

it.each([
  new Response(null, { status: 503 }),
  Response.json({ realm: "//wrong-host" }),
])(
  "does not initialize the adapter with unusable configuration",
  async (response) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));
    const session = new BrowserSession(new QueryClient());
    await session.start();
    expect(session.snapshot()).toEqual({ kind: "unavailable" });
    expect(adapter.init).not.toHaveBeenCalled();
  },
);

it("retains a safe intended route across anonymous bootstrap and an unsuccessful login", async () => {
  window.history.replaceState(null, "", "/tickets?state=OPEN");
  responses();
  adapter.init.mockResolvedValue(false);
  const session = new BrowserSession(new QueryClient());
  await session.start();
  expect(session.snapshot()).toEqual({
    kind: "anonymous",
    returnTo: "/tickets?state=OPEN",
  });
  expect(adapter.init).toHaveBeenCalledWith(
    expect.objectContaining({ onLoad: "check-sso" }),
  );
  adapter.login.mockRejectedValue(new Error("provider unavailable"));
  await session.login("/tickets?state=OPEN");
  expect(adapter.login).toHaveBeenCalledWith({
    redirectUri: location.origin + "/auth/callback",
  });
  expect(session.snapshot().kind).toBe("unavailable");
});

it.each([
  { response: new Response(null, { status: 401 }), kind: "anonymous" },
  { response: Response.json({ id: "invalid" }), kind: "unavailable" },
])(
  "rejects malformed or expired enrollment as $kind",
  async ({ response, kind }) => {
    responses(response);
    const session = new BrowserSession(new QueryClient());
    await session.start();
    expect(session.snapshot().kind).toBe(kind);
    await expect(session.token()).rejects.toMatchObject({ status: 401 });
  },
);

it("fails closed when the renewed token has lost backend authorization", async () => {
  responses(Response.json(access), new Response(null, { status: 403 }));
  const session = new BrowserSession(new QueryClient());
  await session.start();
  adapter.updateToken.mockImplementation(async () => {
    adapter.token = "renewed";
    return true;
  });
  await expect(session.renew("original-token")).rejects.toMatchObject({
    status: 403,
  });
  expect(adapter.updateToken).toHaveBeenCalledWith(-1);
  expect(session.snapshot()).toEqual({ kind: "denied" });
  await session.logout();
});

it("does not apply authorization after a late identity response during logout", async () => {
  const identity = deferred<Response>();
  const fetcher = responses();
  fetcher.mockReturnValueOnce(identity.promise);
  const session = new BrowserSession(new QueryClient());
  const bootstrap = session.start();
  await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2));
  await session.logout();
  identity.resolve(Response.json(access));
  await bootstrap;
  expect(session.snapshot().kind).toBe("anonymous");
  await expect(session.token()).rejects.toMatchObject({ status: 401 });
});

it("broadcasts logout and evicts cached data when another tab signs out", async () => {
  class Channel extends EventTarget {
    static latest: Channel;
    postMessage = vi.fn();
    close = vi.fn();
    constructor() {
      super();
      Channel.latest = this;
    }
  }
  vi.stubGlobal("BroadcastChannel", Channel);
  responses(Response.json(access));
  const cache = new QueryClient();
  cache.setQueryData(["restricted"], "synthetic");
  const session = new BrowserSession(cache);
  await session.start();
  const channel = Channel.latest;
  const dispatch = (sid: string) =>
    channel.dispatchEvent(
      new MessageEvent("message", {
        data: JSON.stringify(["logout", "realm", "user", sid]),
      }),
    );
  dispatch("unrelated");
  expect(session.snapshot().kind).toBe("active");
  const released = deferred<void>();
  const observed = vi.fn();
  session.onLogout(async (api) => {
    await released.promise;
    await api?.("/api/v1/calls/test/audio/session", {
      method: "DELETE",
      keepalive: true,
    });
    observed();
  });
  vi.mocked(fetch).mockResolvedValueOnce(new Response(null, { status: 204 }));
  dispatch("session");
  expect(adapter.clearToken).not.toHaveBeenCalled();
  expect(session.snapshot().kind).toBe("anonymous");
  expect(cache.getQueryData(["restricted"])).toBeUndefined();
  expect(channel.close).toHaveBeenCalledTimes(1);
  await expect(session.token()).rejects.toMatchObject({ status: 401 });
  released.resolve();
  await vi.waitFor(() => expect(adapter.clearToken).toHaveBeenCalledTimes(1));
  expect(observed).toHaveBeenCalledOnce();
  const [path, request] = vi.mocked(fetch).mock.lastCall!;
  expect(path).toBe("/api/v1/calls/test/audio/session");
  expect(request?.method).toBe("DELETE");
  expect(new Headers(request?.headers).get("Authorization")).toBe(
    "Bearer original-token",
  );
});
