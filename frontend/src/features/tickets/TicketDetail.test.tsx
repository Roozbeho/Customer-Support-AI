import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { expect, it } from "vitest";
import type { components } from "../../api/generated";
import { renderWorkspace } from "../../test/workspace";
import TicketDetail from "./TicketDetail";

const path =
  "/api/v1/tickets/fixture/workspace?include_related_complaints=false";
const initial: components["schemas"]["TicketWorkspace"] = {
  ticket: {
    id: "fixture",
    call_id: "call",
    issue_id: "issue",
    number: 12,
    priority: 2,
    state: "ASSIGNED",
    assignee_id: "agent",
    version: 3,
    created_at: "2026-12-02T09:00:00Z",
    updated_at: "2026-12-02T09:00:00Z",
  },
  departments: [
    { id: "sales", name: "فروش", code: "sales", role: "PRIMARY", active: true },
  ],
  related_complaints: [],
  allowed_transitions: ["IN_PROGRESS"],
  can_assign: true,
  can_edit: true,
  assignee: { id: "agent", display_name: "کارشناس" },
};

it("invalidates a ticket confirmation when its version changes", async () => {
  const view = renderWorkspace(
    <Routes>
      <Route path="/tickets/:id" element={<TicketDetail />} />
    </Routes>,
    "/tickets/fixture",
  );
  view.client.setQueryDefaults(["local", path], { staleTime: Infinity });
  view.client.setQueryData(["local", path], initial);
  view.api.mockResolvedValue({ items: [], next_cursor: null });
  view.render();
  fireEvent.click(await screen.findByRole("button", { name: "تغییر وضعیت" }));
  await waitFor(() => expect(screen.getByRole("dialog")).toBeVisible());
  await act(async () => {
    view.client.setQueryData(["local", path], {
      ...initial,
      ticket: { ...initial.ticket, version: 4, assignee_id: null },
    });
  });
  await waitFor(() =>
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
  );
  expect(view.api.mock.calls.every(([, options]) => !options?.method)).toBe(
    true,
  );
}, 15_000);

function ticketView(workspace = initial, roles = ["support_manager"]) {
  const view = renderWorkspace(
    <Routes>
      <Route path="/tickets/:id" element={<TicketDetail />} />
    </Routes>,
    "/tickets/fixture",
    roles,
  );
  view.api.mockImplementation(async (resource) => {
    if (resource === path) return workspace;
    if (resource.startsWith("/api/v1/departments"))
      return {
        items: [
          { id: "sales", code: "sales", name: "فروش" },
          { id: "fulfillment", code: "fulfillment", name: "تحویل" },
        ],
        next_cursor: null,
      };
    if (resource.includes("/eligible-assignees"))
      return [{ id: "agent", display_name: "کارشناس فعلی" }];
    if (resource.includes("/complaints?"))
      return {
        items: workspace.related_complaints.map((id) => ({ id })),
        next_cursor: null,
      };
    if (resource.includes("/history/page?"))
      return {
        items: [
          {
            id: "123e4567-e89b-42d3-a456-426614174000",
            action: "priority_changed",
            state: "ASSIGNED",
            previous_state: "OPEN",
            created_at: "2026-12-01T10:00:00Z",
            reason: "پیگیری سفارش ORDER-30",
          },
        ],
        next_cursor: null,
      };
    return workspace.ticket;
  });
  view.render();
  return view;
}

function submitTicketReason() {
  fireEvent.change(screen.getByRole("textbox", { name: "دلیل" }), {
    target: { value: "پیگیری مورد آزمایشی" },
  });
  fireEvent.click(screen.getByRole("button", { name: "تأیید و ثبت" }));
}

it("sends a priority-only update with the current version and displays scoped evidence history", async () => {
  const view = ticketView({ ...initial, related_complaints: ["approved"] });
  expect(await screen.findByText("پیگیری سفارش ORDER-30")).toHaveAttribute(
    "dir",
    "auto",
  );
  expect(
    screen.getByRole("link", { name: /مشاهدهٔ شواهد شکایت/ }),
  ).toHaveAttribute("href", "/complaints/approved");
  fireEvent.click(
    screen.getByRole("button", { name: "ویرایش اولویت و واحدها" }),
  );
  const submit = await screen.findByRole("button", { name: "تأیید و ثبت" });
  expect(submit).toBeDisabled();
  fireEvent.change(screen.getByRole("spinbutton", { name: "اولویت" }), {
    target: { value: "4" },
  });
  await waitFor(() => expect(submit).toBeEnabled());
  submitTicketReason();
  await waitFor(() => {
    const command = view.api.mock.calls.find(
      ([, init]) => init?.method === "PATCH",
    );
    expect(command?.[0]).toBe("/api/v1/tickets/fixture");
    expect(JSON.parse(String(command?.[1]?.body))).toEqual({
      expected_version: 3,
      priority: 4,
      reason: "پیگیری مورد آزمایشی",
    });
  });
}, 20_000);

it("uses a versioned, keyed command when a manager removes an assignee", async () => {
  const view = ticketView();
  fireEvent.click(await screen.findByRole("button", { name: "واگذاری" }));
  const submit = await screen.findByRole("button", { name: "تأیید و ثبت" });
  expect(submit).toBeDisabled();
  fireEvent.mouseDown(screen.getByRole("combobox", { name: "مسئول" }));
  fireEvent.click(await screen.findByText("بدون مسئول"));
  await waitFor(() => expect(submit).toBeEnabled());
  submitTicketReason();
  await waitFor(() => {
    const command = view.api.mock.calls.find(
      ([, init]) => init?.method === "POST",
    );
    expect(command?.[0]).toBe("/api/v1/tickets/fixture/assign");
    expect(new Headers(command?.[1]?.headers).get("Idempotency-Key")).toMatch(
      /^[a-f0-9-]{36}$/,
    );
    expect(JSON.parse(String(command?.[1]?.body))).toEqual({
      expected_version: 3,
      assignee_id: null,
      reason: "پیگیری مورد آزمایشی",
    });
  });
}, 20_000);

it("hides administrative actions and assignee details from a read-only department context", async () => {
  const view = ticketView(
    {
      ...initial,
      assignee: null,
      can_assign: false,
      can_edit: false,
      allowed_transitions: [],
      ticket: { ...initial.ticket, state: "CLOSED" },
    },
    ["department_employee"],
  );
  expect(await screen.findByText("بسته")).toBeVisible();
  expect(
    screen.queryByRole("button", { name: "واگذاری" }),
  ).not.toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "تغییر وضعیت" }),
  ).not.toBeInTheDocument();
  expect(
    screen.queryByRole("link", { name: "مشاهدهٔ تماس اصلی" }),
  ).not.toBeInTheDocument();
  expect(view.api.mock.calls.every(([, options]) => !options?.method)).toBe(
    true,
  );
}, 20_000);
