import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ApiFailure } from "../../api/client";
import { deferred } from "../../test/deferred";
import { renderWorkspace } from "../../test/workspace";
import Upload from "./Upload";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

it("restores and reconciles the actor's pending upload before offering a new submission", async () => {
  const operation = "123e4567-e89b-42d3-a456-426614174000";
  const storage = {
    getItem: vi.fn((name: string) =>
      name === "support:registration:local" ? operation : null,
    ),
    removeItem: vi.fn(),
  };
  vi.stubGlobal("localStorage", storage);
  const view = renderWorkspace(<Upload />, "/calls/new");
  view.api.mockImplementation(async (path) =>
    path.includes("/registration-status?")
      ? {
          status: "accepted",
          registration: {
            call_id: operation,
            job_id: operation,
            status: "queued",
            message: "stored",
          },
        }
      : { items: [], next_cursor: null },
  );
  view.render();
  expect(
    screen.queryByRole("button", { name: "ثبت تماس" }),
  ).not.toBeInTheDocument();
  expect(
    await screen.findByRole("link", { name: "پیگیری پردازش" }),
  ).toHaveAttribute("href", expect.stringContaining(operation));
  expect(
    view.api.mock.calls.some(([path]) => path.endsWith("ui-" + operation)),
  ).toBe(true);
  expect(storage.removeItem).toHaveBeenCalledWith("support:registration:local");
});

const operation = "123e4567-e89b-42d3-a456-426614174000";
const receipt = {
  call_id: operation,
  job_id: operation,
  status: "queued",
  message: "stored",
};
const pendingItem = "support:registration:local";
const validAudio = new File(["synthetic audio"], "fixture.wav", {
  type: "audio/wav",
});

function entry(pending?: string) {
  const values = new Map<string, string>(
    pending ? [[pendingItem, pending]] : [],
  );
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
    removeItem: (key: string) => values.delete(key),
  });
  vi.spyOn(window, "navigator", "get").mockReturnValue(
    Object.assign(Object.create(window.navigator), {
      locks: {
        request: async (_key: string, callback: () => unknown) => callback(),
      },
    }),
  );
  const preview = vi
    .spyOn(URL, "createObjectURL")
    .mockReturnValue("blob:synthetic-preview");
  const release = vi
    .spyOn(URL, "revokeObjectURL")
    .mockImplementation(() => undefined);
  const view = renderWorkspace(<Upload />, "/calls/new");
  view.api.mockResolvedValue({ items: [], next_cursor: null });
  const upload = vi.spyOn(view.session, "upload");
  const rendered = view.render();
  return { ...view, ...rendered, upload, preview, release, values };
}

function fill(file = validAudio, date = "2026-12-01") {
  fireEvent.change(screen.getByLabelText("فایل ضبط تماس"), {
    target: { files: [file] },
  });
  fireEvent.change(screen.getByRole("textbox", { name: "تاریخ میلادی ضبط" }), {
    target: { value: date },
  });
  fireEvent.change(screen.getByLabelText("زمان ضبط به وقت تهران"), {
    target: { value: "12:00" },
  });
}

it("replaces previews, reports progress, and sends the exact multipart operation once", async () => {
  const view = entry();
  const response = deferred<unknown>();
  view.upload.mockImplementation((_form, _key, _signal, progress) => {
    progress(4, 8);
    return response.promise;
  });
  fill(new File(["one"], "first.ogg"));
  fill();
  expect(view.preview).toHaveBeenCalledTimes(2);
  expect(view.release).toHaveBeenCalledTimes(1);
  const button = screen.getByRole("button", { name: "ثبت تماس" });
  fireEvent.click(button);
  fireEvent.click(button);
  await waitFor(() => expect(view.upload).toHaveBeenCalledTimes(1));
  expect(await screen.findByText(/۴ بایت ارسال شد/)).toBeVisible();
  const [form, key] = view.upload.mock.calls[0]!;
  expect(form.get("recorded_at")).toBe("2026-12-01T08:30:00.000Z");
  expect(form.get("audio")).toMatchObject({
    name: validAudio.name,
    size: validAudio.size,
  });
  expect(form.get("external_call_id")).toBe("ui-" + key);
  expect(view.values.get(pendingItem)).toBe(key);
  await act(async () => response.resolve(receipt));
  expect(
    await screen.findByRole("link", { name: "پیگیری پردازش" }),
  ).toBeVisible();
  expect(view.values.has(pendingItem)).toBe(false);
  view.unmount();
  expect(view.release).toHaveBeenCalledTimes(2);
}, 20_000);

it("uses the previously reconciled key for deliberate retry and preserves it when inputs differ", async () => {
  const view = entry(operation);
  view.api.mockImplementation(async (path) =>
    path.includes("/registration-status?")
      ? { status: "retryable" }
      : { items: [], next_cursor: null },
  );
  view.upload.mockRejectedValue(new ApiFailure(409, "idempotency_conflict"));
  const button = screen.getByRole("button", { name: "ارسال دوبارهٔ همین ثبت" });
  expect(button).toBeDisabled();
  await waitFor(() => expect(button).toBeEnabled());
  fill();
  fireEvent.click(button);
  await waitFor(() => expect(view.upload.mock.calls[0]?.[1]).toBe(operation));
  expect(view.values.get(pendingItem)).toBe(operation);
  expect(
    await screen.findByText("ثبت دوباره با همین شناسه ممکن است"),
  ).toBeVisible();
  expect(
    await screen.findByText(/اطلاعات با ثبت قبلی متفاوت است/),
  ).toBeVisible();
}, 20_000);

it("cancels the local transport and reconciles the original operation when the backend accepted it", async () => {
  const view = entry();
  view.api.mockImplementation(async (path) =>
    path.includes("/registration-status?")
      ? { status: "accepted", registration: receipt }
      : { items: [], next_cursor: null },
  );
  view.upload.mockImplementation(
    (_form, _key, signal) =>
      new Promise((_, reject) =>
        signal.addEventListener("abort", () => reject(signal.reason), {
          once: true,
        }),
      ),
  );
  fill();
  fireEvent.click(screen.getByRole("button", { name: "ثبت تماس" }));
  fireEvent.click(await screen.findByRole("button", { name: "توقف ارسال" }));
  expect(
    await screen.findByRole("link", { name: "پیگیری پردازش" }),
  ).toBeVisible();
  const key = view.upload.mock.calls[0]?.[1];
  expect(view.upload.mock.calls[0]?.[2].aborted).toBe(true);
  expect(view.api.mock.calls.some(([path]) => path.endsWith("ui-" + key))).toBe(
    true,
  );
}, 20_000);

it("rejects multiple files, invalid dates and oversize duration before sending", async () => {
  const view = entry();
  const target = screen.getByLabelText("فایل ضبط تماس").parentElement!;
  fireEvent.dragOver(target);
  fireEvent.drop(target, { dataTransfer: { files: [validAudio, validAudio] } });
  expect(screen.getByText("فقط یک فایل انتخاب کنید.")).toBeVisible();
  fill(validAudio, "2026-02-31");
  const audio = screen.getByLabelText("پیش‌نمایش فایل صوتی");
  Object.defineProperty(audio, "duration", { value: 901 });
  fireEvent.loadedMetadata(audio);
  expect(
    screen.getByText("مدت فایل نباید از ۱۵ دقیقه بیشتر باشد."),
  ).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "ثبت تماس" }));
  expect(await screen.findByText(/تاریخ میلادی را به شکل/)).toBeVisible();
  expect(view.upload).not.toHaveBeenCalled();
}, 20_000);

it("starts a new operation only after the backend confirms abandonment", async () => {
  const view = entry(operation);
  view.api.mockImplementation(async (path, init) => {
    if (path.includes("/registration-status/abandon")) {
      expect(init?.method).toBe("POST");
      expect(path).toContain("client_reference=ui-" + operation);
      return { status: "abandoned" };
    }
    return path.includes("/registration-status?")
      ? { status: "retryable" }
      : { items: [], next_cursor: null };
  });
  const control = await screen.findByRole("button", {
    name: "صرف‌نظر از ثبت قبلی",
  });
  fireEvent.click(control);
  expect(view.values.get(pendingItem)).toBe(operation);
  fireEvent.click(await screen.findByRole("button", { name: "صرف‌نظر" }));
  await waitFor(() => expect(view.values.has(pendingItem)).toBe(false));
  expect(await screen.findByRole("button", { name: "ثبت تماس" })).toBeEnabled();
  expect(view.upload).not.toHaveBeenCalled();
}, 20_000);

it("preserves the receipt when the earlier upload commits before abandonment", async () => {
  const view = entry(operation);
  view.api.mockImplementation(async (path) => {
    if (path.includes("/registration-status/abandon"))
      return { status: "accepted", registration: receipt };
    return path.includes("/registration-status?")
      ? { status: "retryable" }
      : { items: [], next_cursor: null };
  });
  fireEvent.click(
    await screen.findByRole("button", { name: "صرف‌نظر از ثبت قبلی" }),
  );
  fireEvent.click(await screen.findByRole("button", { name: "صرف‌نظر" }));
  expect(
    await screen.findByRole("link", { name: "پیگیری پردازش" }),
  ).toHaveAttribute("href", expect.stringContaining(receipt.call_id));
  expect(view.values.has(pendingItem)).toBe(false);
  expect(view.upload).not.toHaveBeenCalled();
}, 20_000);

it.each([429, 503])(
  "keeps a final %i Retry-After across manual checks and cancellation",
  async (status) => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "Date"] });
    try {
      const view = entry(operation);
      let polls = 0;
      view.api.mockImplementation(async (path) => {
        if (!path.includes("/registration-status?"))
          return { items: [], next_cursor: null };
        polls += 1;
        expect(path).toContain("ui-" + operation);
        if (polls < 3)
          throw new ApiFailure(503, "service_unavailable", undefined, 1);
        if (polls === 3)
          throw new ApiFailure(status, "request_failed", undefined, 180);
        return { status: "accepted", registration: receipt };
      });
      const advance = (ms: number) =>
        act(() => vi.advanceTimersByTimeAsync(ms));
      await advance(2100);
      expect(polls).toBe(3);
      fireEvent.click(screen.getByRole("button", { name: "بررسی وضعیت ثبت" }));
      await advance(60_000);
      expect(polls).toBe(3);
      fireEvent.click(screen.getByRole("button", { name: "توقف بررسی" }));
      expect(view.values.get(pendingItem)).toBe(operation);
      fireEvent.click(screen.getByRole("button", { name: "بررسی وضعیت ثبت" }));
      await advance(119_000);
      expect(polls).toBe(3);
      await advance(1_000);
      expect(polls).toBe(4);
      expect(screen.getByRole("link", { name: "پیگیری پردازش" })).toBeVisible();
      expect(view.values.has(pendingItem)).toBe(false);
      expect(view.upload).not.toHaveBeenCalled();
      view.unmount();
    } finally {
      vi.useRealTimers();
    }
  },
);
