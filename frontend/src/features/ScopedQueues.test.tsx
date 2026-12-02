import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it } from "vitest";
import { renderWorkspace } from "../test/workspace";
import Complaints from "./complaints/Complaints";
import Reviews from "./reviews/Reviews";
import Tickets from "./tickets/Tickets";

const date = "2026-12-01T10:00:00Z";
const empty = { items: [], next_cursor: null };

it("shows only the available complaint summary and approval status in a department queue", async () => {
  const view = renderWorkspace(
    <Complaints />,
    "/complaints?latest_run=true&department_id=dept",
    ["department_employee"],
  );
  view.api.mockImplementation(async (path) =>
    path.startsWith("/api/v1/complaints")
      ? {
          items: [
            {
              id: "approved",
              title: "شکایت تأییدشده",
              summary: "پیگیری سفارش 🙂 ORDER-39",
              approved: true,
              created_at: date,
            },
            {
              id: "proposal",
              title: "شکایت ثبت‌شده",
              approved: false,
              created_at: date,
            },
          ],
          next_cursor: null,
        }
      : { items: [{ id: "dept", name: "فروش" }], next_cursor: null },
  );
  view.render();
  expect(
    await screen.findByRole("link", { name: "شکایت تأییدشده" }),
  ).toHaveAttribute("href", "/complaints/approved");
  expect(screen.getByText("پیگیری سفارش 🙂 ORDER-39")).toHaveAttribute(
    "dir",
    "auto",
  );
  expect(screen.getByText("تأیید شده")).toBeVisible();
  expect(screen.getByText("پیشنهاد اولیه")).toBeVisible();
  expect(
    view.api.mock.calls.some(
      ([path]) =>
        path.includes("department_id=dept") && path.includes("latest_run=true"),
    ),
  ).toBe(true);
}, 15_000);

it("does not fetch department choices or disclose assignment details to an assigned reviewer", async () => {
  const view = renderWorkspace(<Reviews />, "/reviews?job_id=run", [
    "ai_reviewer",
  ]);
  view.api.mockResolvedValue({
    items: [
      {
        id: "review",
        state: "OPEN",
        created_at: date,
        reason_code: "new_reason",
        reviewer_id: "agent",
      },
    ],
    next_cursor: null,
  });
  view.render();
  expect(
    await screen.findByRole("link", { name: "بازبینی پردازش" }),
  ).toHaveAttribute("href", "/reviews/review");
  expect(screen.queryByText("بازبین تعیین شده")).not.toBeInTheDocument();
  expect(
    view.api.mock.calls.every(([path]) =>
      path.startsWith("/api/v1/reviews?job_id=run"),
    ),
  ).toBe(true);
}, 15_000);

it("gives a support manager queue reason, reviewer status and department filters", async () => {
  const view = renderWorkspace(<Reviews />, "/reviews", ["support_manager"]);
  view.api.mockImplementation(async (path) =>
    path.startsWith("/api/v1/reviews")
      ? {
          items: [
            {
              id: "review1",
              state: "OPEN",
              created_at: date,
              reason_code: "low_confidence",
              reviewer_id: "agent",
            },
            {
              id: "review2",
              state: "APPROVED",
              created_at: date,
              reason_code: "invalid_evidence",
              reviewer_id: null,
            },
          ],
          next_cursor: null,
        }
      : empty,
  );
  view.render();
  expect(
    await screen.findByRole("link", { name: "امتیاز پایین مدل" }),
  ).toBeVisible();
  expect(screen.getByText("بازبین تعیین شده")).toBeVisible();
  expect(screen.getByText("بدون بازبین")).toBeVisible();
  expect(screen.getByRole("combobox", { name: "واحد" })).toBeInTheDocument();
}, 15_000);

it("supports ticket number validation and keeps independent scope filters after editing", async () => {
  const view = renderWorkspace(
    <Tickets />,
    "/tickets?assignment=mine&department_id=dept&department_role=primary",
  );
  view.api.mockImplementation(async (path) =>
    path.startsWith("/api/v1/tickets")
      ? {
          items: [
            {
              id: "one",
              number: 12,
              state: "OPEN",
              priority: 2,
              created_at: date,
              assignee_id: "agent",
            },
            {
              id: "two",
              number: 13,
              state: "RESOLVED",
              priority: 1,
              created_at: date,
              assignee_id: null,
            },
          ],
          next_cursor: null,
        }
      : { items: [{ id: "dept", name: "فروش" }], next_cursor: null },
  );
  view.render();
  expect(await screen.findByRole("link", { name: "تیکت ۱۲" })).toHaveAttribute(
    "href",
    "/tickets/one",
  );
  expect(screen.getByText("مسئول تعیین شده")).toBeVisible();
  expect(screen.getByText("بدون مسئول")).toBeVisible();
  const number = screen.getByRole("textbox", { name: "شمارهٔ تیکت" });
  const submit = screen.getByRole("button", { name: "اعمال فیلتر" });
  fireEvent.change(number, { target: { value: "invalid" } });
  fireEvent.click(submit);
  expect(await screen.findByText("مقدار این فیلتر معتبر نیست.")).toBeVisible();
  fireEvent.change(number, { target: { value: "12" } });
  fireEvent.click(submit);
  await waitFor(() => {
    const path = view.api.mock.calls
      .map(([url]) => url)
      .find((url) => url.includes("number=12"));
    expect(path).toContain("department_role=primary");
    expect(path).toContain("assignment=mine");
  });
}, 20_000);
