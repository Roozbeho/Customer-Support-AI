import { deferred } from "../test/deferred";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createUpload } from "./upload";

class UploadRequest {
  static latest: UploadRequest;
  open = vi.fn();
  send = vi.fn();
  setRequestHeader = vi.fn();
  getResponseHeader = vi.fn();
  status = 202;
  response: unknown = { call_id: "call", job_id: "job" };
  upload = { onprogress: vi.fn<(event: ProgressEvent) => void>() };
  onload = () => {};
  onloadend = () => {};
  onerror = () => {};
  ontimeout = () => {};
  onabort = () => {};
  abort = vi.fn(() => {
    this.onabort();
    this.onloadend();
  });

  constructor() {
    UploadRequest.latest = this;
  }
}

async function start() {
  vi.stubGlobal("XMLHttpRequest", UploadRequest);
  const controller = new AbortController();
  const form = new FormData();
  form.set("source_id", "synthetic");
  const progress = vi.fn();
  const upload = createUpload({
    token: async () => "in-memory",
    renew: vi.fn(),
  });
  const result = upload(form, "operation-key", controller.signal, progress);
  await Promise.resolve();
  return { request: UploadRequest.latest, result, controller, form, progress };
}

afterEach(() => vi.unstubAllGlobals());

describe("authenticated upload transport", () => {
  it("uses the same key and sends computable progress only", async () => {
    const { request, result, form, progress, controller } = await start();
    expect(request.open).toHaveBeenCalledWith("POST", "/api/v1/calls");
    expect(request.send).toHaveBeenCalledExactlyOnceWith(form);
    expect(request.setRequestHeader).toHaveBeenCalledWith(
      "Authorization",
      "Bearer in-memory",
    );
    expect(request.setRequestHeader).toHaveBeenCalledWith(
      "Idempotency-Key",
      "operation-key",
    );
    request.upload.onprogress(new ProgressEvent("progress", { loaded: 4 }));
    request.upload.onprogress(
      new ProgressEvent("progress", {
        lengthComputable: true,
        loaded: 4,
        total: 16,
      }),
    );
    expect(progress).toHaveBeenCalledExactlyOnceWith(4, 16);
    request.onload();
    request.onloadend();
    controller.abort();
    await expect(result).resolves.toEqual({ call_id: "call", job_id: "job" });
    expect(request.abort).not.toHaveBeenCalled();
  });

  it.each([401, 409, 422, 429, 503])(
    "reports HTTP %s and a safe retry interval and reference",
    async (status) => {
      const { request, result } = await start();
      request.status = status;
      request.response = { error: { code: "registration_in_progress" } };
      request.getResponseHeader.mockImplementation((name: string) =>
        name === "Retry-After" ? "120" : "0123456789abcdef0123456789abcdef",
      );
      request.onload();
      request.onloadend();
      await expect(result).rejects.toMatchObject({
        status,
        code: "registration_in_progress",
        retryAfter: 120,
        reference: "0123456789abcdef0123456789abcdef",
      });
      expect(request.send).toHaveBeenCalledTimes(1);
    },
  );

  it.each([204, 304, 500])("settles an unexpected HTTP %s", async (status) => {
    const { request, result } = await start();
    request.status = status;
    request.response = null;
    request.onload();
    request.onloadend();
    await expect(result).rejects.toMatchObject({
      status,
      code: "request_failed",
    });
  });

  it.each(["onerror", "ontimeout"] as const)(
    "reports interrupted transport through %s",
    async (event) => {
      const { request, result } = await start();
      request[event]();
      request.onloadend();
      await expect(result).rejects.toThrow("Upload connection ended");
    },
  );

  it("aborts one in-flight request on cancellation", async () => {
    const { request, result, controller } = await start();
    controller.abort();
    await expect(result).rejects.toMatchObject({ name: "AbortError" });
    expect(request.abort).toHaveBeenCalledTimes(1);
  });

  it("does not construct an XHR when cancelled during credential renewal", async () => {
    const request = vi.fn();
    vi.stubGlobal("XMLHttpRequest", request);
    const token = deferred<string>();
    const controller = new AbortController();
    const result = createUpload({ token: () => token.promise, renew: vi.fn() })(
      new FormData(),
      "operation-key",
      controller.signal,
      vi.fn(),
    );
    controller.abort();
    token.resolve("in-memory");
    await expect(result).rejects.toMatchObject({ name: "AbortError" });
    expect(request).not.toHaveBeenCalled();
  });
});
