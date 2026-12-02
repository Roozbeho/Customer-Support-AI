import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { expect, it, vi } from "vitest";
import { App } from "./App";
import { BrowserSession } from "../auth/session";
import { SessionContext } from "../auth/SessionContext";

function mount(
  path = "/",
  state: ReturnType<BrowserSession["snapshot"]>["kind"] = "active",
  roles = ["super_admin"],
) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const session = new BrowserSession(client);
  const returnTo = "/profile";
  vi.spyOn(session, "snapshot").mockReturnValue(
    state === "active"
      ? {
          kind: "active",
          access: { id: "local", roles, departments: [], sources: [] },
          scope: "local",
          returnTo,
        }
      : state === "anonymous"
        ? { kind: state, returnTo }
        : { kind: state },
  );
  vi.spyOn(session, "api").mockResolvedValue({ items: [], next_cursor: null });
  const login = vi.spyOn(session, "login").mockResolvedValue(undefined);
  const logout = vi.spyOn(session, "logout").mockResolvedValue(undefined);
  render(
    <QueryClientProvider client={client}>
      <SessionContext value={session}>
        <MemoryRouter initialEntries={[path]}>
          <App />
        </MemoryRouter>
      </SessionContext>
    </QueryClientProvider>,
  );
  return { login, logout };
}

it("renders Persian navigation and a keyboard shortcut to the main content", async () => {
  mount("/profile");
  expect(
    await screen.findByRole("navigation", { name: "ناوبری اصلی" }),
  ).toHaveTextContent("نمای کلی");
  expect(
    screen.getByRole("link", { name: "رفتن به محتوای اصلی" }),
  ).toHaveAttribute("href", "#main-content");
  expect(
    await screen.findByRole("heading", { name: "حساب کاربری" }),
  ).toBeVisible();
}, 15_000);

it("offers recovery for an unknown route", () => {
  mount("/unknown");
  expect(screen.getByText("صفحه پیدا نشد")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "بازگشت به خانه" })).toHaveAttribute(
    "href",
    "/",
  );
});

it("hides workspace content before authentication", () => {
  mount("/profile", "anonymous");
  expect(
    screen.getByRole("button", { name: "ورود با حساب سازمانی" }),
  ).toBeVisible();
  expect(screen.queryByRole("navigation")).not.toBeInTheDocument();
});

it.each([
  ["loading", "بررسی نشست کاربری"],
  ["denied", "دسترسی به فضای کار مجاز نیست"],
  ["unavailable", "ورود موقتاً در دسترس نیست"],
] as const)(
  "shows %s session feedback without rendering workspace routes",
  (state, message) => {
    const { logout } = mount("/reviews/restricted", state);
    expect(screen.getByText(message)).toBeVisible();
    expect(screen.queryByRole("navigation")).not.toBeInTheDocument();
    if (state === "denied") {
      fireEvent.click(screen.getByRole("button", { name: "خروج از حساب" }));
      expect(logout).toHaveBeenCalledTimes(1);
    }
  },
);

it("sends the known return route to an anonymous callback login", () => {
  const { login } = mount("/auth/callback", "anonymous");
  fireEvent.click(screen.getByRole("button", { name: "ورود با حساب سازمانی" }));
  expect(login).toHaveBeenCalledExactlyOnceWith("/profile");
});

it("retains a signed-out message and allows a new sign-in", () => {
  const { login } = mount("/signed-out", "anonymous");
  expect(
    screen.getByRole("heading", { name: "از حساب خارج شدید" }),
  ).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "ورود با حساب سازمانی" }));
  expect(login).toHaveBeenCalledTimes(1);
});

it.each([
  ["auditor", "/calls/new"],
  ["department_employee", "/reviews/restricted"],
  ["ai_reviewer", "/admin"],
  ["ml_engineer", "/calls"],
] as const)(
  "enforces %s permissions on direct navigation to %s",
  (role, path) => {
    mount(path, "active", [role]);
    expect(screen.getByText("دسترسی به این صفحه مجاز نیست")).toBeVisible();
    expect(
      screen.queryByRole("heading", { name: "جزئیات بازبینی" }),
    ).not.toBeInTheDocument();
  },
);

it("routes a user with no workspace grant to the profile from the home URL", async () => {
  const { logout } = mount("/", "active", []);
  expect(
    await screen.findByRole("heading", { name: "حساب کاربری" }),
  ).toBeVisible();
  expect(screen.getByText("بدون نقش")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "خروج از حساب" }));
  expect(logout).toHaveBeenCalledTimes(1);
}, 15_000);
