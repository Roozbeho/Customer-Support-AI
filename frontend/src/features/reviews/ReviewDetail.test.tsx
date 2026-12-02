import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { expect, it } from "vitest";
import { ApiFailure } from "../../api/client";
import type { components } from "../../api/generated";
import { renderWorkspace } from "../../test/workspace";
import ReviewDetail from "./ReviewDetail";

const resource =
  "/api/v1/reviews/review/workspace?include_history=false&include_issues=false";
const initial: components["schemas"]["ReviewWorkspace"] = {
  review: {
    id: "review",
    job_id: "job",
    complaint_id: null,
    reviewer_id: "reviewer",
    version: 5,
    state: "OPEN",
    reason_code: "excluded",
    created_at: "2026-12-01T10:00:00Z",
  },
  call_id: null,
  transcript_id: null,
  proposal: null,
  allowed_actions: ["reject"],
  dispositions: [],
  departments: [],
  evidence: [],
  history: [],
  issues: [],
};

function fixture(data = initial, roles = ["ai_reviewer"]) {
  const view = renderWorkspace(
    <Routes>
      <Route path="/reviews/:id" element={<ReviewDetail />} />
    </Routes>,
    "/reviews/review",
    roles,
  );
  view.client.setQueryDefaults(["local", resource], { staleTime: Infinity });
  view.client.setQueryData(["local", resource], data);
  view.api.mockResolvedValue(data);
  view.render();
  return view;
}

it("does not submit a reason drafted against a review that changed", async () => {
  const view = fixture();
  fireEvent.click(await screen.findByRole("button", { name: "رد بازبینی" }));
  fireEvent.change(await screen.findByRole("textbox", { name: /دلیل تصمیم/ }), {
    target: { value: "تهیهٔ دلیل" },
  });
  await act(async () => {
    view.client.setQueryData(["local", resource], {
      ...initial,
      review: { ...initial.review, version: 6 },
    });
  });
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(
    view.api.mock.calls.every(([, options]) => options?.method !== "POST"),
  ).toBe(true);
});

it("resolves a lost decision response using the receipt for the exact command key", async () => {
  const view = fixture();
  view.api.mockImplementation(async (path, options) => {
    if (options?.method === "POST") throw new Error("response lost");
    if (path.includes("/receipt?"))
      return { id: "review", state: "REJECTED", version: 6 };
    return initial;
  });
  fireEvent.click(await screen.findByRole("button", { name: "رد بازبینی" }));
  fireEvent.change(await screen.findByRole("textbox", { name: /دلیل تصمیم/ }), {
    target: { value: "شاهد کافی نیست" },
  });
  fireEvent.click(screen.getByRole("button", { name: "تأیید و ثبت" }));
  expect(await screen.findByText("تصمیم ثبت شد")).toBeVisible();
  const post = view.api.mock.calls.find(([, opt]) => opt?.method === "POST");
  const receipt = view.api.mock.calls.find(([path]) =>
    path.endsWith("/receipt?action=reject"),
  );
  expect(JSON.parse(String(post?.[1]?.body))).toEqual({
    expected_version: 5,
    reason: "شاهد کافی نیست",
  });
  expect(new Headers(receipt?.[1]?.headers).get("Idempotency-Key")).toBe(
    new Headers(post?.[1]?.headers).get("Idempotency-Key"),
  );
});

it("permits exact replay only while the original action is still allowed on the same version", async () => {
  const view = fixture();
  let submissions = 0;
  let workspaceReads = 0;
  view.api.mockImplementation(async (path, init) => {
    if (init?.method === "POST") {
      submissions += 1;
      throw new Error("response lost");
    }
    if (path.includes("/receipt?")) throw new ApiFailure(404, "not_found");
    workspaceReads += 1;
    return workspaceReads === 1
      ? initial
      : {
          ...initial,
          review: { ...initial.review, version: 6 },
        };
  });
  fireEvent.click(await screen.findByRole("button", { name: "رد بازبینی" }));
  fireEvent.change(await screen.findByRole("textbox", { name: /دلیل تصمیم/ }), {
    target: { value: "رد بر پایهٔ شاهد اصلی" },
  });
  fireEvent.click(screen.getByRole("button", { name: "تأیید و ثبت" }));
  const replay = await screen.findByRole("button", {
    name: "ارسال دوبارهٔ همین تصمیم",
  });
  fireEvent.click(replay);
  await waitFor(() => expect(workspaceReads).toBe(2));
  expect(submissions).toBe(2);
  const attempts = view.api.mock.calls.filter(
    ([, init]) => init?.method === "POST",
  );
  expect(attempts[0]?.[1]?.body).toBe(attempts[1]?.[1]?.body);
  expect(new Headers(attempts[0]?.[1]?.headers).get("Idempotency-Key")).toBe(
    new Headers(attempts[1]?.[1]?.headers).get("Idempotency-Key"),
  );
  expect(
    screen.queryByRole("button", { name: "ارسال دوبارهٔ همین تصمیم" }),
  ).not.toBeInTheDocument();
}, 20_000);

const proposed: components["schemas"]["ReviewWorkspace"] = {
  ...initial,
  review: { ...initial.review, reason_code: "alignment_uncertain" },
  proposal: {
    title: "شکایت اصلی",
    requested_action: "بازپرداخت",
    score: 0.6,
    primary: "sales",
    priority: 2,
    supporting: [],
    resolved: false,
  },
  allowed_actions: ["approve", "correct"],
  dispositions: ["no_ticket", "new", "link"],
  evidence: [
    {
      segment_id: "seg",
      start_offset: 10,
      end_offset: 13,
      start_ms: 1000,
      end_ms: 2000,
      text: "ن😀م",
    },
  ],
};

it("rejects empty or split Unicode evidence and submits the valid original subrange", async () => {
  const view = fixture(proposed);
  view.api.mockImplementation(async (_path, init) =>
    init?.method === "POST"
      ? { id: "review", state: "CORRECTED", version: 6 }
      : proposed,
  );
  fireEvent.click(await screen.findByRole("button", { name: "اصلاح پیشنهاد" }));
  fireEvent.change(screen.getByRole("textbox", { name: "عنوان اصلاح‌شده" }), {
    target: { value: "عنوان اصلاح‌شده" },
  });
  fireEvent.change(screen.getByRole("textbox", { name: /دلیل تصمیم/ }), {
    target: { value: "اصلاح بر پایهٔ متن" },
  });
  fireEvent.click(screen.getByRole("button", { name: "تأیید و ثبت" }));
  expect(
    await screen.findByText("حداقل یک شاهد انتخاب کنید."),
  ).toBeInTheDocument();
  expect(
    screen.queryByText("نمایش متن کامل برای انتخاب شاهد"),
  ).not.toBeInTheDocument();
  const textarea = screen.getByRole("textbox", {
    name: /شاهد ۱/,
  }) as HTMLTextAreaElement;
  const add = screen.getByRole("button", { name: "افزودن بخش انتخاب‌شده" });
  textarea.setSelectionRange(2, 4);
  fireEvent.click(add);
  expect(
    await screen.findByText("ابتدا بخشی از متن را انتخاب کنید."),
  ).toBeInTheDocument();
  textarea.setSelectionRange(1, 3);
  fireEvent.click(add);
  fireEvent.click(add);
  expect(screen.getAllByRole("button", { name: "حذف شاهد" })).toHaveLength(1);
  fireEvent.click(screen.getByRole("button", { name: "حذف شاهد" }));
  expect(
    screen.queryByRole("button", { name: "حذف شاهد" }),
  ).not.toBeInTheDocument();
  fireEvent.click(add);
  fireEvent.click(screen.getByRole("button", { name: "تأیید و ثبت" }));
  expect(await screen.findByText("تصمیم ثبت شد")).toBeVisible();
  const command = view.api.mock.calls.find(
    ([, init]) => init?.method === "POST",
  );
  expect(command?.[0]).toBe("/api/v1/reviews/review/correct");
  expect(JSON.parse(String(command?.[1]?.body))).toMatchObject({
    expected_version: 5,
    disposition: "no_ticket",
    title: "عنوان اصلاح‌شده",
    evidence: [{ segment_id: "seg", start: 11, end: 12 }],
  });
  expect(
    view.api.mock.calls.every(([path]) => !path.includes("/transcripts")),
  ).toBe(true);
}, 20_000);

it("uses the authorized manager history and permits unassigning a reviewer with the current version", async () => {
  const view = fixture(
    {
      ...proposed,
      call_id: "call",
      allowed_actions: ["assign"],
      history: [
        {
          id: "prior",
          action: "APPROVED",
          actor_id: "previous-reviewer",
          created_at: proposed.review.created_at,
          reason: "بازبینی قبلی",
          ticket_id: "ticket",
        },
      ],
    },
    ["support_manager"],
  );
  view.api.mockImplementation(async (path) => {
    if (path.includes("/eligible-reviewers")) return [];
    if (path.includes("/history?"))
      return {
        items: [
          {
            id: "action",
            actor_id: "previous-reviewer",
            action: "assigned",
            reason: "بازبینی قبلی",
            created_at: proposed.review.created_at,
            ticket_id: "ticket",
          },
        ],
        next_cursor: null,
      };
    return proposed;
  });
  const history = screen.getByText("تاریخچهٔ تصمیم‌ها");
  expect(view.api.mock.calls.some(([path]) => path.includes("/history?"))).toBe(
    false,
  );
  fireEvent.click(history);
  expect(await screen.findByText("previous-reviewer")).toBeVisible();
  expect(screen.getByRole("link", { name: "مشاهدهٔ تیکت" })).toHaveAttribute(
    "href",
    "/tickets/ticket",
  );
  fireEvent.click(screen.getByRole("button", { name: "تعیین بازبین" }));
  fireEvent.change(await screen.findByRole("textbox", { name: /دلیل تصمیم/ }), {
    target: { value: "برداشتن واگذاری" },
  });
  fireEvent.click(screen.getByRole("button", { name: "تأیید و ثبت" }));
  await waitFor(() => {
    const cmd = view.api.mock.calls.find(([, init]) => init?.method === "POST");
    expect(cmd?.[0]).toBe("/api/v1/reviews/review/assign");
    expect(JSON.parse(String(cmd?.[1]?.body))).toEqual({
      expected_version: 5,
      reviewer_id: null,
      reason: "برداشتن واگذاری",
    });
  });
}, 20_000);

it("blocks a lost assignment against a newer authoritative version", async () => {
  const snapshot = { ...proposed, allowed_actions: ["assign" as const] };
  const view = fixture(snapshot, ["support_manager"]);
  const reference = "0123456789abcdef0123456789abcdef";
  view.api.mockImplementation(async (path, init) => {
    if (path.includes("/eligible-reviewers")) return [];
    if (init?.method === "POST")
      throw new ApiFailure(503, "not_ready", reference);
    return { ...snapshot, review: { ...snapshot.review, version: 6 } };
  });
  fireEvent.click(await screen.findByRole("button", { name: "تعیین بازبین" }));
  const reason = await screen.findByRole("textbox", { name: /دلیل تصمیم/ });
  fireEvent.change(reason, { target: { value: "واگذاری در نشست آزمایشی" } });
  const confirm = screen.getByRole("button", { name: "تأیید و ثبت" });
  fireEvent.click(confirm);
  expect(await screen.findByText(reference)).toHaveAttribute("dir", "ltr");
  await waitFor(() => expect(confirm).toBeDisabled());
  expect(reason).toBeDisabled();
  fireEvent.click(confirm);
  expect(
    view.api.mock.calls.filter(([, init]) => init?.method === "POST"),
  ).toHaveLength(1);
  expect(view.api.mock.calls.some(([path]) => path === resource)).toBe(true);
  expect(
    screen.queryByRole("button", { name: "ارسال دوبارهٔ همین تصمیم" }),
  ).not.toBeInTheDocument();
}, 20_000);
