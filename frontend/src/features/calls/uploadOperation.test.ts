import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ApiFailure } from "../../api/client";
import {
  ambiguousUpload,
  clearOperation,
  fileIssue,
  readOperation,
  recordOperation,
  registrationStatus,
  waitForRegistrationRetry,
} from "./uploadOperation";

const actor = "first-user";
const operation = "123e4567-e89b-42d3-a456-426614174000";

beforeEach(() => {
  const values = new Map<string, string>();
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
    removeItem: (key: string) => values.delete(key),
  });
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("stores only the operation ID for the current identity", () => {
  recordOperation(actor, operation);
  expect(readOperation(actor)).toBe(operation);
  expect(readOperation("another-user")).toBeUndefined();
  expect(window.localStorage.getItem("support:registration:" + actor)).toBe(
    operation,
  );
  clearOperation(actor);
  expect(readOperation(actor)).toBeUndefined();
});

it("validates duration-independent file admission details", () => {
  expect(fileIssue(new File(["x"], "نمونه.WAV"))).toBeUndefined();
  expect(fileIssue(new File([], "empty.wav"))).toMatch(/مگابایت/);
  expect(fileIssue(new File(["x"], "recording.wav.txt"))).toMatch(/MP3/);
  expect(fileIssue(new File(["x"], "ب".repeat(240) + ".ogg"))).toMatch(
    /نام فایل/,
  );
});

it.each([409, 429, 500, 503])("reconciles an ambiguous HTTP %s", (status) => {
  expect(ambiguousUpload(new ApiFailure(status, "test"))).toBe(true);
});

it.each([400, 403, 413, 415, 422])(
  "keeps an explicit HTTP %s failure",
  (status) => {
    expect(ambiguousUpload(new ApiFailure(status, "test"))).toBe(false);
  },
);

it("reconciles network failures and validates the server receipt", () => {
  expect(ambiguousUpload(new Error("network"))).toBe(true);
  expect(registrationStatus.parse({ status: "retryable" })).toEqual({
    status: "retryable",
  });
  expect(registrationStatus.safeParse({ status: "accepted" }).success).toBe(
    false,
  );
});

it("cannot clear a replacement operation with a stale receipt", () => {
  recordOperation(actor, operation);
  clearOperation(actor, "123e4567-e89b-42d3-a456-426614174001");
  expect(readOperation(actor)).toBe(operation);
});

it("waits for the full retry interval and supports cancellation", async () => {
  vi.useFakeTimers();
  const controller = new AbortController();
  const done = vi.fn();
  const pause = waitForRegistrationRetry(120, controller.signal).then(done);
  await vi.advanceTimersByTimeAsync(119_999);
  expect(done).not.toHaveBeenCalled();
  await vi.advanceTimersByTimeAsync(1);
  await pause;
  expect(done).toHaveBeenCalledTimes(1);

  const waiting = waitForRegistrationRetry(120, controller.signal);
  controller.abort();
  await expect(waiting).rejects.toMatchObject({ name: "AbortError" });
  expect(vi.getTimerCount()).toBe(0);
});

it("does not overflow the browser timer when a service sends a long delay", async () => {
  vi.useFakeTimers();
  const controller = new AbortController();
  const done = vi.fn();
  const pause = waitForRegistrationRetry(2_147_484, controller.signal).then(
    done,
  );
  await vi.advanceTimersByTimeAsync(2_147_483_647);
  expect(done).not.toHaveBeenCalled();
  await vi.advanceTimersByTimeAsync(353);
  await pause;
  expect(done).toHaveBeenCalledTimes(1);
});
