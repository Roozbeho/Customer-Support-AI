import { fireEvent, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { ApiFailure } from "../../api/client";
import { renderWorkspace } from "../../test/workspace";
import Dashboard from "./Dashboard";

vi.mock("./Trend", () => ({
  default: () => <div aria-hidden="true" data-testid="trend" />,
}));

const counts = {
  total: 0,
  states: {},
  daily: [{ day: "2026-12-01", count: 0 }],
};
const payload = {
  date_from: "2026-12-01",
  date_to: "2026-12-01",
  window_from: "2026-11-30T20:30:00Z",
  window_before: "2026-12-01T20:30:00Z",
  calls: counts,
  complaints: counts,
  tickets: counts,
  reviews: counts,
  workload: [],
  my_tickets: 0,
  unassigned_tickets: 0,
};

it("shows an empty cohort with a drill-down to the exact authorized half-open dates", async () => {
  const view = renderWorkspace(
    <Dashboard />,
    "/?date_from=2026-12-01&date_to=2026-12-01",
  );
  view.api.mockImplementation(async (path) =>
    path.startsWith("/api/v1/dashboard")
      ? payload
      : { items: [], next_cursor: null },
  );
  view.render();
  const link = await screen.findByRole("link", { name: /تماس‌ها/ });
  const href = new URL(link.getAttribute("href")!, window.location.origin);
  expect(href.searchParams.get("since")).toBe(payload.window_from);
  expect(href.searchParams.get("before")).toBe(payload.window_before);
  expect(screen.getByText("در این بازه داده‌ای ثبت نشده است")).toBeVisible();
  expect(screen.getByText("جدول روزانه")).toBeVisible();
  expect(document.title).toContain("نمای کلی");
}, 15_000);

it("recovers a failed overview without assuming successful counts", async () => {
  const view = renderWorkspace(<Dashboard mode="analysis" />);
  let requests = 0;
  view.api.mockImplementation(async (path) => {
    if (!path.startsWith("/api/v1/dashboard"))
      return { items: [], next_cursor: null };
    if (++requests === 1) throw new ApiFailure(503, "not_ready");
    return payload;
  });
  view.render();
  expect(await screen.findByRole("alert")).toBeVisible();
  expect(
    screen.queryByRole("link", { name: /تماس‌ها/ }),
  ).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "تلاش دوباره" }));
  expect(
    await screen.findByText("در این بازه داده‌ای ثبت نشده است"),
  ).toBeVisible();
  expect(requests).toBe(2);
});

it("keeps department ticket counts and primary/supporting drill-downs in the same scope", async () => {
  const view = renderWorkspace(
    <Dashboard mode="department" />,
    "/department?date_from=2026-12-01&date_to=2026-12-01&department_id=sales",
    ["department_manager"],
  );
  view.api.mockImplementation(async (path) =>
    path.startsWith("/api/v1/dashboard")
      ? {
          ...payload,
          calls: undefined,
          reviews: undefined,
          tickets: {
            total: 3,
            states: { OPEN: 2, RESOLVED: 1 },
            daily: [{ day: "2026-12-01", count: 3 }],
          },
          workload: [
            { department_id: "sales", name: "فروش", primary: 2, supporting: 1 },
          ],
          my_tickets: 1,
          unassigned_tickets: 2,
        }
      : { items: [{ id: "sales", name: "فروش" }], next_cursor: null },
  );
  view.render();
  expect(
    await screen.findByRole("heading", { name: "روند ثبت تیکت‌ها" }),
  ).toBeVisible();
  expect(
    screen.queryByRole("link", { name: /تماس‌ها/ }),
  ).not.toBeInTheDocument();
  expect(
    screen.queryByRole("link", { name: /بازبینی‌های باز/ }),
  ).not.toBeInTheDocument();
  const links = screen
    .getAllByRole("link")
    .map((link) => new URL(link.getAttribute("href")!, location.origin));
  for (const [key, value] of [
    ["assignment", "mine"],
    ["assignment", "unassigned"],
    ["department_role", "primary"],
    ["department_role", "supporting"],
    ["state", "RESOLVED"],
  ]) {
    const link = links.find((url) => url.searchParams.get(key!) === value)!;
    expect(link.pathname).toBe("/tickets");
    expect(link.searchParams.get("department_id")).toBe("sales");
    expect(link.searchParams.get("created_before")).toBe(payload.window_before);
  }
  expect(await screen.findByTestId("trend")).toHaveAttribute(
    "aria-hidden",
    "true",
  );
}, 20_000);
