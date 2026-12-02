import { screen, waitFor } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { expect, it } from "vitest";
import { ApiFailure } from "../../api/client";
import { renderWorkspace } from "../../test/workspace";
import ComplaintDetail from "./ComplaintDetail";

const complaint = {
  id: "complaint",
  title: "پیگیری سفارش",
  issue_id: "issue",
  call_id: "call",
  job_id: "original-run",
};
const timestamp = "2026-12-01T10:00:00Z";
const original = {
  id: "one",
  revision: 1,
  title: "عنوان اولیه",
  created_at: timestamp,
  requested_action: "بازگشت سفارش",
  evidence: [{ segment_id: "one", start_ms: 1250, text: "سفارش 🙂 دیر رسید" }],
};
const current = {
  id: "two",
  revision: 2,
  title: "عنوان بازبینی",
  created_at: timestamp,
  actor_id: "authorized-reviewer",
  summary: "خلاصه بازبینی",
  evidence: [],
};
function fixture(roles = ["super_admin"]) {
  return renderWorkspace(
    <Routes>
      <Route path="/complaints/:id" element={<ComplaintDetail />} />
    </Routes>,
    "/complaints/complaint",
    roles,
  );
}

it("renders original and reviewed evidence independently and deep links to the generating run", async () => {
  const view = fixture();
  view.api.mockImplementation(async (path) =>
    path.includes("/revisions/page")
      ? {
          items: [path.includes("sort=newest") ? current : original],
          next_cursor: "more",
        }
      : complaint,
  );
  view.render();
  expect(
    await screen.findByRole("heading", { name: "نسخهٔ اولیه" }),
  ).toBeVisible();
  expect(
    screen.getByRole("heading", { name: "نسخهٔ بازبینی‌شده" }),
  ).toBeVisible();
  expect(screen.getByText("سفارش 🙂 دیر رسید")).toBeVisible();
  expect(
    screen.getByText("شاهد تأییدشده برای این نسخه موجود نیست"),
  ).toBeVisible();
  expect(screen.getByText("authorized-reviewer")).toBeVisible();
  expect(
    screen.getByRole("link", { name: "مشاهدهٔ تماس و متن اصلی" }),
  ).toHaveAttribute("href", "/calls/call?job=original-run&complaint=complaint");
});

it("links directly to the latest revision's exact evidence segment", async () => {
  const view = fixture();
  view.api.mockImplementation(async (path) =>
    path.includes("/revisions/page")
      ? { items: [original], next_cursor: null }
      : complaint,
  );
  view.render();
  await waitFor(() =>
    expect(
      screen.getByRole("link", { name: "مشاهدهٔ تماس و متن اصلی" }),
    ).toHaveAttribute(
      "href",
      "/calls/call?job=original-run&complaint=complaint&segment=one",
    ),
  );
});

it("keeps the call link out of a department member's restricted view", async () => {
  const view = fixture(["department_employee"]);
  view.api.mockImplementation(async (path) =>
    path.includes("/revisions/page")
      ? { items: [original], next_cursor: null }
      : complaint,
  );
  view.render();
  expect(
    await screen.findByRole("link", { name: "تیکت مرتبط" }),
  ).toHaveAttribute("href", "/tickets?issue_id=issue");
  expect(
    screen.queryByRole("link", { name: /متن اصلی/ }),
  ).not.toBeInTheDocument();
});

it("does not request original evidence after the complaint is denied", async () => {
  const view = fixture(["department_employee"]);
  view.api.mockRejectedValue(new ApiFailure(404, "not_found"));
  view.render();
  expect(await screen.findByRole("alert")).toBeVisible();
  expect(view.api).toHaveBeenCalledTimes(1);
  expect(view.api.mock.calls[0]?.[0]).toBe("/api/v1/complaints/complaint");
});
