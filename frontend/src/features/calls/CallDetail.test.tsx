import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { expect, it } from "vitest";
import { renderWorkspace } from "../../test/workspace";
import CallDetail from "./CallDetail";

const date = "2026-12-01T10:00:00Z";
const call = { id: "call", recorded_at: date, customer_id: "customer" };
const job = {
  id: "run",
  call_id: "call",
  run_number: 1,
  version: 3,
  created_at: date,
  started_at: date,
  state: "PROCESSING",
};
const stages = [
  {
    id: "three",
    name: "classify",
    state: "FAILED",
    attempt_count: 2,
    error_code: "retry",
  },
  { id: "two", name: "transcribe", state: "SUCCEEDED", attempt_count: 1 },
  { id: "one", name: "diarize", state: "SKIPPED", attempt_count: 0 },
];

function fixture({ noRun = false, foreign = false, failed = false } = {}) {
  const view = renderWorkspace(
    <Routes>
      <Route path="/calls/:id" element={<CallDetail />} />
    </Routes>,
    "/calls/call",
  );
  view.api.mockImplementation(async (path, init) => {
    if (path === "/api/v1/calls/call")
      return noRun ? call : { ...call, latest_job: job };
    if (path.startsWith("/api/v1/jobs?"))
      return { items: noRun ? [] : [job], next_cursor: null };
    if (path.endsWith("/stages")) return stages;
    if (path === "/api/v1/jobs/run") {
      if (foreign) return { ...job, call_id: "another" };
      return failed
        ? {
            ...job,
            state: "FAILED",
            error_code: "processing_error",
            finished_at: date,
          }
        : job;
    }
    if (path === "/api/v1/jobs/run/retry" && init?.method === "POST")
      return job;
    if (path.includes("/transcripts/segments"))
      return { items: [], next_cursor: null, transcript: null };
    if (path.includes("/predictions"))
      return { synthetic: true, policy_id: "p1" };
    if (path.includes("/complaints")) return { items: [], next_cursor: null };
    throw new Error("Unexpected request");
  });
  view.render();
  return view;
}

it("shows active stages in order and closes a cancellation after another operator changes the job", async () => {
  const view = fixture();
  expect(await screen.findByText("تبدیل گفتار به متن")).toBeVisible();
  expect(screen.getByText("طبقه‌بندی تماس")).toBeVisible();
  expect(screen.getByText("تلاش ۲")).toBeVisible();
  expect(screen.getByText("retry")).toBeVisible();
  expect(screen.queryByText("مرحلهٔ پردازش")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "لغو پردازش" }));
  expect(await screen.findByRole("dialog")).toBeInTheDocument();
  await act(async () => {
    view.client.setQueryData(["local", "/api/v1/jobs/run"], {
      ...job,
      version: 4,
      state: "CANCELLED",
    });
  });
  await waitFor(() =>
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
  );
  expect(view.api.mock.calls.some(([, init]) => init?.method === "POST")).toBe(
    false,
  );
}, 20_000);

it("uses the reviewed version for an explicit retry of a failed job", async () => {
  const view = fixture({ failed: true });
  const button = await screen.findByRole("button", { name: "تلاش دوباره" });
  expect(screen.getByText("processing_error")).toBeVisible();
  fireEvent.click(button);
  const reason = await screen.findByRole("textbox", { name: "دلیل" });
  fireEvent.change(reason, { target: { value: "تلاش مجدد پس از بررسی" } });
  fireEvent.click(screen.getByRole("button", { name: "تأیید و ثبت" }));
  await waitFor(() => {
    const mutation = view.api.mock.calls.find(
      ([, init]) => init?.method === "POST",
    );
    expect(mutation?.[0]).toBe("/api/v1/jobs/run/retry");
    expect(JSON.parse(String(mutation?.[1]?.body))).toEqual({
      reason: "تلاش مجدد پس از بررسی",
      expected_version: 3,
    });
  });
}, 20_000);

it("rejects a job returned for a different call before loading stages or results", async () => {
  const view = fixture({ foreign: true });
  expect(await screen.findByRole("alert")).toBeVisible();
  expect(view.api.mock.calls.some(([path]) => path.endsWith("/stages"))).toBe(
    false,
  );
}, 15_000);

it("keeps the call details available without an existing run", async () => {
  const view = fixture({ noRun: true });
  expect(await screen.findByText("customer")).toBeVisible();
  expect(
    screen.queryByRole("heading", { name: "مراحل پردازش" }),
  ).not.toBeInTheDocument();
  expect(
    view.api.mock.calls.some(([path]) => path === "/api/v1/jobs/run"),
  ).toBe(false);
}, 15_000);
