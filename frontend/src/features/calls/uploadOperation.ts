import { z } from "zod";
import type { components } from "../../api/generated";

const prefix = "support:registration:";
const uuid = z.uuid();
export const registration: z.ZodType<components["schemas"]["Registration"]> =
  z.object({
    call_id: uuid,
    job_id: uuid,
    status: z.literal("queued"),
    message: z.string(),
  });

export const registrationStatus = z.discriminatedUnion("status", [
  z.object({ status: z.literal("accepted"), registration }),
  z.object({
    status: z.literal("in_progress"),
    retry_after_seconds: z.number().optional(),
  }),
  z.object({ status: z.literal("retryable") }),
  z.object({ status: z.literal("abandoned") }),
]);

export function readOperation(actor: string) {
  const operation = uuid.safeParse(window.localStorage.getItem(prefix + actor));
  return operation.success ? operation.data : undefined;
}

export function recordOperation(actor: string, key: string) {
  window.localStorage.setItem(prefix + actor, key);
}

export function clearOperation(actor: string, expected?: string) {
  if (!expected || readOperation(actor) === expected)
    window.localStorage.removeItem(prefix + actor);
}

export function fileIssue(file: File) {
  if (!file.size || file.size > 32 * 1024 * 1024)
    return "اندازهٔ فایل باید بین یک بایت و ۳۲ مگابایت باشد.";
  if (!/\.(wav|mp3|ogg|flac|m4a)$/i.test(file.name))
    return "فایل WAV، MP3، OGG، FLAC یا M4A انتخاب کنید.";
  if (Array.from(file.name).length > 240)
    return "نام فایل بیش از حد طولانی است.";
}

export function ambiguousUpload(error: unknown) {
  return (
    !(
      error instanceof Error &&
      "status" in error &&
      typeof error.status === "number"
    ) ||
    [409, 429].includes(error.status) ||
    error.status >= 500
  );
}

export async function waitForRegistrationRetry(
  seconds: number,
  signal: AbortSignal,
) {
  const maximumTimer = 2_147_483_647;
  let remaining = seconds * 1000;
  while (remaining > 0) {
    signal.throwIfAborted();
    const duration = Math.min(remaining, maximumTimer);
    await new Promise<void>((resolve, reject) => {
      const timer = setTimeout(() => {
        signal.removeEventListener("abort", cancel);
        resolve();
      }, duration);
      function cancel() {
        clearTimeout(timer);
        reject(signal.reason);
      }
      signal.addEventListener("abort", cancel, { once: true });
    });
    remaining -= duration;
  }
}

export function claimOperation(actor: string, expected?: string) {
  return navigator.locks.request(prefix + actor, () => {
    const current = readOperation(actor);
    if (current && current !== expected)
      return { key: current, claimed: false };
    const key = expected ?? crypto.randomUUID();
    recordOperation(actor, key);
    return { key, claimed: true };
  });
}
