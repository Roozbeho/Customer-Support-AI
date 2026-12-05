import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { renderWorkspace } from "../../test/workspace";
import CallResults from "./CallResults";

const artifact = {
  model: "synthetic-model",
  model_version: "2026-01",
  model_revision: "revision-1",
  runtime: { device: "cpu", precision: "float32", inference_seconds: 1.5 },
  execution_ms: 1700,
};
const complaint = {
  id: "c1",
  call_id: "call",
  job_id: "run",
  extraction_id: "e1",
  transcript_id: "t1",
  title: "شکایت نمونه",
  summary: "پیگیری",
};
const transcript = {
  id: "t1",
  synthetic: true,
  artifact,
  segments: [
    {
      id: "s1",
      original_text: "الف🙂بپت",
      start_ms: 1000,
      end_ms: 2600,
      time_source: "window_bound",
    },
  ],
};
const revision = {
  transcript_id: "t1",
  evidence: [
    {
      segment_id: "s1",
      start_offset: 3,
      end_offset: 5,
      start_ms: 1000,
      text: "🙂ب",
    },
    {
      segment_id: "s1",
      start_offset: 4,
      end_offset: 6,
      start_ms: 1450,
      text: "بپ",
    },
    {
      segment_id: "s1",
      start_offset: -2,
      end_offset: 4,
      start_ms: 1500,
      text: "invalid",
    },
  ],
};
const prediction = {
  policy_id: "p1",
  synthetic: true,
  route_reason: "alignment_review",
  classification: {
    outcome: "complaint",
    requires_review: true,
    primary: "logistics",
    scores: [["logistics", 0.508]],
    artifact,
  },
  alignment: [
    {
      extraction_id: "e1",
      source: "reused",
      primary: "logistics",
      supporting: ["sales"],
      score: 0.508,
      valid_evidence: true,
      scores: [["logistics", 0.508]],
      runtime: artifact.runtime,
      reason: "low_confidence",
    },
  ],
};
function setup({
  otherRun = false,
  partial = false,
  polling = false,
  summaryStatus = polling ? "pending" : "unavailable",
}: {
  otherRun?: boolean;
  partial?: boolean;
  polling?: boolean;
  summaryStatus?: string;
} = {}) {
  const view = renderWorkspace(
    <CallResults callId="call" jobId="run" polling={polling} />,
    "/calls/call?job=run&complaint=c1",
  );
  view.api.mockImplementation(async (path) => {
    if (path === "/api/v1/complaints/c1")
      return otherRun ? { ...complaint, job_id: "previous" } : complaint;
    if (path.includes("/revisions/page?sort=newest&limit=1"))
      return { items: [revision], next_cursor: null };
    if (path.includes("/transcripts/segments?")) {
      const cursor = new URL(path, "http://localhost").searchParams.get(
        "cursor",
      );
      if (partial) return { transcript: null, items: [], next_cursor: null };
      if (cursor)
        return {
          transcript,
          items: [
            {
              ...transcript.segments[0],
              id: "another",
              original_text: "صفحهٔ دوم متن",
            },
          ],
          next_cursor: null,
        };
      return { transcript, items: transcript.segments, next_cursor: "second" };
    }
    if (path.includes("/predictions?"))
      return {
        ...prediction,
        ...(partial && { classification: null, alignment: [] }),
        summary_status: summaryStatus,
        summary:
          summaryStatus === "available"
            ? {
                highlights: ["تماس برای تأیید تحویل بود"],
                prompt_version: "persian-extractive-v3",
                artifact,
              }
            : null,
      };
    if (path.includes("/complaints?"))
      return {
        items: [
          complaint,
          {
            ...complaint,
            id: "c2",
            title: "شکایت دوم",
            extraction_id: "missing",
          },
        ],
        next_cursor: null,
      };
    throw new Error("Unexpected request");
  });
  const result = view.render();
  return { ...view, ...result };
}

it("uses the exact run, shows provenance and highlights overlapping Unicode evidence", async () => {
  const view = setup();
  expect(await screen.findByText("زمان تقریبی")).toBeVisible();
  expect(
    await screen.findByRole("heading", { name: "شواهد شکایت انتخاب‌شده" }),
  ).toBeVisible();
  const evidence = await screen.findByRole("button", { name: "پخش شاهد ۱" });
  expect(evidence).toBeVisible();
  await waitFor(() => {
    const marked = Array.from(view.container.querySelectorAll("mark"));
    expect(marked.map((item) => item.textContent).join("")).toBe("🙂بپ");
  });
  const provenance = screen.getByText("مشخصات تبدیل گفتار");
  fireEvent.click(provenance);
  expect(screen.getAllByText("synthetic-model").length).toBeGreaterThan(0);
  expect(screen.getByText("بازاستفاده از تصمیم تماس")).toBeVisible();
  expect(
    screen.getByText("هم‌ترازی ثبت‌شده برای این شکایت در دسترس نیست."),
  ).toBeVisible();
  const toggles = screen.getAllByRole("button", { name: "نمایش شواهد" });
  expect(toggles[0]).toHaveAttribute("aria-pressed", "true");
  fireEvent.click(toggles[0]!);
  expect(
    screen.queryByRole("heading", { name: "شواهد شکایت انتخاب‌شده" }),
  ).not.toBeInTheDocument();
  expect(view.api.mock.calls.map(([path]) => path)).toContain(
    "/api/v1/calls/call/transcripts/segments?job_id=run&limit=25",
  );
}, 12_000);

it("exposes missing persisted results without requesting evidence for a foreign run", async () => {
  const view = setup({ partial: true, otherRun: true });
  expect(
    await screen.findByText("نتیجهٔ طبقه‌بندی این پردازش موجود نیست"),
  ).toBeVisible();
  expect(
    screen.queryByRole("heading", { name: "شواهد شکایت انتخاب‌شده" }),
  ).not.toBeInTheDocument();
  expect(view.api.mock.calls.map(([path]) => path)).not.toContain(
    "/api/v1/complaints/c1/revisions/page?sort=newest&limit=1",
  );
});

it("loads summary status while deferring transcript and complaint history", async () => {
  const view = setup({ polling: true });
  expect(
    await screen.findByRole("heading", { name: "صدای ضبط‌شده" }),
  ).toBeVisible();
  expect(await screen.findByText("در انتظار خلاصه‌سازی تماس")).toBeVisible();
  expect(view.api.mock.calls.map(([path]) => path)).toEqual([
    "/api/v1/calls/call/predictions?job_id=run",
  ]);
});

it("renders the call summary independently of complaint data", async () => {
  setup({ polling: true, summaryStatus: "available" });
  expect(
    await screen.findByRole("heading", { name: "خلاصهٔ تماس" }),
  ).toBeVisible();
  expect(await screen.findByText("تماس برای تأیید تحویل بود")).toBeVisible();
});

it.each([
  ["no_speech", "گفتاری برای خلاصه‌سازی یافت نشد"],
  ["withheld", "ارسال متن این تماس برای خلاصه‌سازی مجاز نیست"],
  ["failed", "خلاصه‌سازی این تماس انجام نشد"],
])("renders the %s summary state", async (summaryStatus, message) => {
  setup({ summaryStatus, partial: true });
  expect(await screen.findByText(message)).toBeVisible();
});

it("pages the selected transcript, returns to the first page, and opens an exact evidence segment", async () => {
  const view = setup();
  const panel = (
    await screen.findByRole("heading", { name: "متن اصلی تماس" })
  ).closest(".ant-card")!;
  const transcript = within(panel as HTMLElement);
  fireEvent.click(await transcript.findByRole("button", { name: "صفحهٔ بعد" }));
  expect(await transcript.findByText("صفحهٔ دوم متن")).toBeVisible();
  fireEvent.click(transcript.getByRole("button", { name: "صفحهٔ قبل" }));
  expect(await transcript.findByText("زمان تقریبی")).toBeVisible();
  fireEvent.click(await screen.findByRole("button", { name: "پخش شاهد ۱" }));
  await waitFor(() =>
    expect(view.api.mock.calls.map(([url]) => url)).toContain(
      `/api/v1/calls/call/transcripts/segments?job_id=run&start_segment_id=${revision.evidence[0]!.segment_id}&limit=25`,
    ),
  );
  fireEvent.click(
    await transcript.findByRole("button", { name: "ابتدای متن" }),
  );
});
