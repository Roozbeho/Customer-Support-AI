import { ConfigProvider } from "antd";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { BrowserSession } from "../auth/session";
import { SessionContext } from "../auth/SessionContext";

export function renderWorkspace(
  children: ReactNode,
  path = "/",
  roles = ["super_admin"],
) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const session = new BrowserSession(client);
  const api = vi.spyOn(session, "api");
  vi.spyOn(session, "snapshot").mockReturnValue({
    kind: "active",
    access: { id: "local", roles, departments: [], sources: [] },
    scope: "local",
    returnTo: "/",
  });
  return {
    api,
    client,
    session,
    render: () =>
      render(
        <QueryClientProvider client={client}>
          <SessionContext value={session}>
            <MemoryRouter initialEntries={[path]}>
              <ConfigProvider theme={{ token: { motion: false } }}>
                {children}
              </ConfigProvider>
            </MemoryRouter>
          </SessionContext>
        </QueryClientProvider>,
      ),
  };
}
