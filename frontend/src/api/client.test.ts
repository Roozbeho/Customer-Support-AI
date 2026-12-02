import { afterEach, expect, it, vi } from "vitest";
import { ApiFailure, createApi } from "./client";

afterEach(() => vi.unstubAllGlobals());

it("renews and retries a read only once", async () => {
  const source = {
    token: vi.fn().mockResolvedValue("old"),
    renew: vi.fn().mockResolvedValue("new"),
  };
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(new Response(null, { status: 401 }))
    .mockResolvedValueOnce(Response.json({ actual: true }));
  vi.stubGlobal("fetch", fetcher);
  await expect(createApi(source)("/api/v1/users/me")).resolves.toEqual({
    actual: true,
  });
  expect(source.renew).toHaveBeenCalledWith("old");
  expect(
    fetcher.mock.calls.map((call) => call[1].headers.get("Authorization")),
  ).toEqual(["Bearer old", "Bearer new"]);
});

it.each([
  { status: 403, method: "GET" },
  { status: 401, method: "POST" },
])(
  "preserves server denial for $method $status",
  async ({ status, method }) => {
    const source = { token: vi.fn().mockResolvedValue("old"), renew: vi.fn() };
    const fetcher = vi
      .fn()
      .mockResolvedValue(
        Response.json(
          { error: { code: "denied", message: "private" } },
          { status },
        ),
      );
    vi.stubGlobal("fetch", fetcher);
    await expect(
      createApi(source)("/api/v1/users/me", { method }),
    ).rejects.toMatchObject({
      status,
      code: "denied",
      message: "denied",
    } satisfies Partial<ApiFailure>);
    expect(source.renew).not.toHaveBeenCalled();
    expect(fetcher).toHaveBeenCalledOnce();
  },
);

it("honors a long server Retry-After and sanitizes the request reference", async () => {
  const response = Response.json(
    { error: { code: "registration_in_progress" } },
    {
      status: 409,
      headers: { "Retry-After": "120", "X-Request-ID": "unsafe contents" },
    },
  );
  const result = await ApiFailure.from(response);
  expect(result).toMatchObject({
    status: 409,
    code: "registration_in_progress",
    retryAfter: 120,
  });
  expect(result.reference).toBeUndefined();
});

it.each([
  "https://outside.invalid/api/v1/users/me",
  "/api/v1/../../outside",
  "/api/v1/\\outside",
])("rejects the unsafe path %s before asking for credentials", async (path) => {
  const source = { token: vi.fn(), renew: vi.fn() };
  await expect(createApi(source)(path)).rejects.toThrow("Invalid API path");
  expect(source.token).not.toHaveBeenCalled();
});
