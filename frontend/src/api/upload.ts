import { ApiFailure } from "./client";
import type { AccessTokenSource } from "./client";

export function createUpload(source: AccessTokenSource) {
  return async (
    form: FormData,
    key: string,
    signal: AbortSignal,
    progress: (bytes: number, total: number) => void,
  ): Promise<unknown> => {
    const token = await source.token();
    signal.throwIfAborted();
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", "/api/v1/calls");
      xhr.responseType = "json";
      xhr.timeout = 120_000;
      xhr.setRequestHeader("Authorization", `Bearer ${token}`);
      xhr.setRequestHeader("Idempotency-Key", key);
      const abort = () => xhr.abort();
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) progress(event.loaded, event.total);
      };
      xhr.onloadend = () => signal.removeEventListener("abort", abort);
      xhr.onerror = xhr.ontimeout = () =>
        reject(new Error("Upload connection ended"));
      xhr.onabort = () =>
        reject(new DOMException("Upload cancelled", "AbortError"));
      xhr.onload = () => {
        if (xhr.status === 202) {
          resolve(xhr.response);
          return;
        }
        if (xhr.status < 200 || xhr.status > 599) {
          reject(new Error("Upload connection ended"));
          return;
        }
        const headers = new Headers();
        for (const name of ["X-Request-ID", "Retry-After"]) {
          const value = xhr.getResponseHeader(name);
          if (value) headers.set(name, value);
        }
        const body = [204, 205, 304].includes(xhr.status)
          ? null
          : JSON.stringify(xhr.response);
        const response = new Response(body, {
          status: xhr.status,
          headers,
        });
        void ApiFailure.from(response).then(reject, reject);
      };
      signal.addEventListener("abort", abort, { once: true });
      xhr.send(form);
    });
  };
}
