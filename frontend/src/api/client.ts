import { z } from "zod";

export class ApiFailure extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    readonly reference?: string,
    readonly retryAfter?: number,
  ) {
    super(code);
    this.name = "ApiFailure";
  }

  static async from(response: Response) {
    const envelope = z
      .object({
        error: z.object({ code: z.string().regex(/^[a-z0-9_]{1,80}$/) }),
      })
      .safeParse(await response.json().catch(() => undefined));
    const reference = response.headers.get("X-Request-ID");
    const retry = response.headers.get("Retry-After");
    const parsedRetry =
      retry && /^\d+$/.test(retry)
        ? Number(retry)
        : retry
          ? Math.ceil((Date.parse(retry) - Date.now()) / 1000)
          : NaN;
    const retryAfter = Number.isSafeInteger(parsedRetry)
      ? Math.max(0, parsedRetry)
      : undefined;
    return new ApiFailure(
      response.status,
      envelope.success ? envelope.data.error.code : "request_failed",
      reference && /^[a-f0-9]{32}$/.test(reference) ? reference : undefined,
      retryAfter,
    );
  }
}

export interface AccessTokenSource {
  token(): Promise<string>;
  renew(rejectedToken: string): Promise<string>;
}

export function createApi(source: AccessTokenSource) {
  return async function api<T>(
    path: string,
    init: RequestInit = {},
  ): Promise<T> {
    const url = new URL(path, location.origin);
    if (
      !path.startsWith("/api/v1/") ||
      path.includes("\\") ||
      url.origin !== location.origin ||
      !url.pathname.startsWith("/api/v1/")
    ) {
      throw new Error("Invalid API path");
    }
    function send(token: string) {
      const headers = new Headers(init.headers);
      headers.set("Authorization", `Bearer ${token}`);
      return fetch(path, {
        ...init,
        headers,
        cache: "no-store",
        credentials: "same-origin",
        redirect: "error",
      });
    }
    const token = await source.token();
    let response = await send(token);
    const method = (init.method ?? "GET").toUpperCase();
    if (response.status === 401 && (method === "GET" || method === "HEAD")) {
      response = await send(await source.renew(token));
    }
    if (!response.ok) throw await ApiFailure.from(response);
    if (response.status === 204) return undefined as T;
    return response.json() as Promise<T>;
  };
}

const errorText: Record<number, string> = {
  400: "درخواست معتبر نیست.",
  401: "نشست پایان یافته است. دوباره وارد شوید.",
  403: "به این بخش دسترسی ندارید.",
  404: "مورد درخواستی در دسترس نیست.",
  409: "وضعیت تغییر کرده است. اطلاعات را دوباره بررسی کنید.",
  413: "اندازهٔ فایل بیش از حد مجاز است.",
  422: "اطلاعات واردشده را بررسی کنید.",
  429: "درخواست‌های زیادی ارسال شد. کمی بعد تلاش کنید.",
  503: "سرویس موقتاً در دسترس نیست.",
};

export function describeFailure(error: unknown) {
  if (error instanceof ApiFailure) {
    if (error.code === "idempotency_conflict")
      return "اطلاعات با ثبت قبلی متفاوت است. فایل و اطلاعات اولیه را بررسی کنید.";
    if (error.code === "registration_in_progress")
      return "ثبت قبلی هنوز در جریان است.";
    return errorText[error.status] ?? "در انجام درخواست مشکلی پیش آمد.";
  }
  return "ارتباط با سرویس برقرار نشد.";
}

type Paths = import("./generated").paths;
type RegistrationStatusOperation =
  Paths["/api/v1/calls/registration-status"]["get"];
type RegistrationAbandonmentOperation =
  Paths["/api/v1/calls/registration-status/abandon"]["post"];

export function registrationStatusPath(
  query: RegistrationStatusOperation["parameters"]["query"],
): `/api/v1/calls/registration-status?${string}` {
  return `/api/v1/calls/registration-status?${new URLSearchParams(query)}`;
}

export type RegistrationStatusResponse =
  RegistrationStatusOperation["responses"][200]["content"]["application/json"];

export function registrationAbandonmentPath(
  query: RegistrationAbandonmentOperation["parameters"]["query"],
): `/api/v1/calls/registration-status/abandon?${string}` {
  return `/api/v1/calls/registration-status/abandon?${new URLSearchParams(query)}`;
}

export type RegistrationAbandonmentResponse =
  RegistrationAbandonmentOperation["responses"][200]["content"]["application/json"];
