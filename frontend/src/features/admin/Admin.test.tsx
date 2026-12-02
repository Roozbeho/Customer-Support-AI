import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { ApiFailure } from "../../api/client";
import { renderWorkspace } from "../../test/workspace";
import Admin from "./Admin";

const department = {
  id: "sales",
  code: "sales",
  name: "فروش",
  active: true,
  version: 3,
  description: "شرح فروش",
  responsibilities: "پیگیری سفارش",
  routing_instructions: "رسیدگی",
};

it("shows only the authorized audit section to an auditor", async () => {
  const view = renderWorkspace(<Admin />, "/admin", ["auditor"]);
  view.api.mockResolvedValue({ items: [], next_cursor: null });
  view.render();
  const nav = screen.getByRole("navigation", { name: "بخش‌های مدیریت" });
  expect(within(nav).getAllByRole("button")).toHaveLength(1);
  expect(within(nav).getByRole("button")).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  expect(await screen.findByText("موردی پیدا نشد")).toBeVisible();
  expect(
    view.api.mock.calls.every(([path]) =>
      path.startsWith("/api/v1/audit-logs"),
    ),
  ).toBe(true);
});

it("requires a fresh department edit after the server reports a conflict", async () => {
  const view = renderWorkspace(<Admin />, "/admin");
  view.api.mockImplementation(async (_path, options) => {
    if (options?.method === "PATCH")
      throw new ApiFailure(409, "version_conflict");
    return { items: [department], next_cursor: null };
  });
  view.render();
  fireEvent.click(await screen.findByRole("button", { name: /ویرایش/ }));
  const dialog = await screen.findByRole("dialog");
  fireEvent.change(within(dialog).getByRole("textbox", { name: /نام/ }), {
    target: { value: "فروش جدید" },
  });
  fireEvent.click(within(dialog).getByRole("button", { name: "ثبت" }));
  expect(await within(dialog).findByRole("alert")).toBeVisible();
  expect(within(dialog).getByRole("button", { name: "ثبت" })).toBeDisabled();
  const mutation = view.api.mock.calls.find(
    ([, opt]) => opt?.method === "PATCH",
  );
  expect(JSON.parse(String(mutation?.[1]?.body))).toMatchObject({
    name: "فروش جدید",
    expected_version: 3,
  });
}, 15_000);

it("renders only allowlisted policy fields and handles an older persisted snapshot", async () => {
  const view = renderWorkspace(<Admin />, "/admin");
  const created_at = "2026-12-01T10:00:00Z";
  const policies = [
    {
      id: "valid",
      revision: 2,
      active: true,
      created_at,
      snapshot: {
        name: "سیاست نمونه",
        threshold: 0.75,
        departments: [{ code: "sales", name: "فروش" }],
        secret_metadata: "not-an-approved-field",
      },
    },
    {
      id: "legacy",
      revision: 1,
      active: false,
      created_at,
      snapshot: { name: 234 },
    },
  ];
  view.api.mockImplementation(async (path) => ({
    items: path.startsWith("/api/v1/routing-policies")
      ? policies
      : [department],
    next_cursor: null,
  }));
  view.render();
  fireEvent.click(screen.getByRole("button", { name: "سیاست‌های ارجاع" }));
  expect(await screen.findByText("سیاست نمونه")).toBeVisible();
  expect(screen.getByText("سیاست ۱")).toBeVisible();
  expect(screen.getByText(/آستانهٔ ارجاع خودکار/)).toBeVisible();
  expect(screen.queryByText("not-an-approved-field")).not.toBeInTheDocument();
}, 15_000);

it("uses the last identifier to page users and preserves back navigation when that page is empty", async () => {
  const view = renderWorkspace(<Admin />, "/admin");
  const people = Array.from({ length: 25 }, (_, index) => ({
    id: `agent-${index}`,
    display_name: index ? null : "کارشناس نمونه",
    active: index === 0,
    roles: index ? [] : ["department_employee"],
    departments: index ? [] : ["sales"],
    sources: index ? [] : ["manual"],
  }));
  view.api.mockImplementation(async (path) => {
    if (!path.startsWith("/api/v1/users"))
      return { items: [department], next_cursor: null };
    return path.includes("after=agent-24") ? [] : people;
  });
  view.render();
  fireEvent.click(screen.getByRole("button", { name: "کاربران" }));
  expect(await screen.findByText("کارشناس نمونه")).toBeVisible();
  expect(screen.getByText("department_employee")).toBeVisible();
  expect(screen.getByText("manual")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "صفحهٔ بعد" }));
  expect(await screen.findByText("موردی پیدا نشد")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "صفحهٔ قبل" }));
  expect(await screen.findByText("کارشناس نمونه")).toBeVisible();
  expect(
    view.api.mock.calls.some(
      ([path]) => path === "/api/v1/users?after=agent-24",
    ),
  ).toBe(true);
}, 20_000);

it("keeps a failed department-create form from submitting a modified request with an uncertain key", async () => {
  const view = renderWorkspace(<Admin />, "/admin");
  view.api.mockImplementation(async (_, init) => {
    if (init?.method === "POST") throw new Error("response lost");
    return { items: [department], next_cursor: null };
  });
  view.render();
  fireEvent.click(screen.getByRole("button", { name: "ایجاد واحد" }));
  const detail = within(await screen.findByRole("dialog"));
  for (const [label, value] of [
    ["کد واحد", "external_sales"],
    ["نام", "فروش خارجی"],
    ["توضیحات", "فروش بین‌المللی"],
    ["مسئولیت‌ها", "پیگیری سفارش"],
    ["راهنمای ارجاع", "سوابق سفارش"],
  ]) {
    fireEvent.change(detail.getByRole("textbox", { name: label }), {
      target: { value },
    });
  }
  const submit = detail.getByRole("button", { name: "ثبت" });
  fireEvent.click(submit);
  await waitFor(() =>
    expect(detail.getByText(/آخرین وضعیت واحدها/)).toBeVisible(),
  );
  expect(submit).toBeDisabled();
  fireEvent.click(submit);
  const mutations = view.api.mock.calls.filter(
    ([, init]) => init?.method === "POST",
  );
  expect(mutations).toHaveLength(1);
  const headers = new Headers(mutations[0]?.[1]?.headers);
  expect(headers.get("Idempotency-Key")).toMatch(/^[a-f0-9-]{36}$/);
}, 20_000);
