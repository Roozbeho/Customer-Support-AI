import { execFileSync } from "node:child_process";
import { expect, test } from "@playwright/test";
import { login } from "./login";

export function syntheticWav(seconds = 12) {
  const hz = 8_000;
  const samples = hz * seconds;
  const wav = Buffer.alloc(44 + samples * 2);
  wav.write("RIFF", 0);
  wav.writeUInt32LE(wav.length - 8, 4);
  wav.write("WAVEfmt ", 8);
  wav.writeUInt32LE(16, 16);
  wav.writeUInt16LE(1, 20);
  wav.writeUInt16LE(1, 22);
  wav.writeUInt32LE(hz, 24);
  wav.writeUInt32LE(hz * 2, 28);
  wav.writeUInt16LE(2, 32);
  wav.writeUInt16LE(16, 34);
  wav.write("data", 36);
  wav.writeUInt32LE(samples * 2, 40);
  for (let sample = 0; sample < samples; sample += 1) {
    const frequency = sample < samples / 2 ? 220 : 330;
    wav.writeInt16LE(
      Math.round(600 * Math.sin((sample * 2 * Math.PI * frequency) / hz)),
      44 + sample * 2,
    );
  }
  return wav;
}

function publisher(command: "start" | "stop") {
  const compose = process.env.SUPPORT_M02_COMPOSE;
  if (
    !compose ||
    !/^support-test-[a-f0-9]{16}$/.test(process.env.SUPPORT_TEST_PROJECT ?? "")
  ) {
    throw new Error("Missing isolated Compose identity");
  }
  execFileSync(
    "../.venv/bin/python",
    [
      "-c",
      "import shlex,subprocess,sys; subprocess.run([*shlex.split(sys.argv[1]),sys.argv[2],'publisher'],check=True)",
      compose,
      command,
    ],
    { timeout: 45_000, stdio: "pipe" },
  );
}

test("registers synthetic WAV through the edge and reloads a durable queued job", async ({
  page,
}, testInfo) => {
  test.setTimeout(110_000);
  await login(page, "/calls/new");
  const file = page.getByLabel("فایل ضبط تماس", { exact: true });
  await file.setInputFiles({
    name: "fixture.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("test"),
  });
  await expect(page.getByRole("alert")).toContainText("MP3");
  await file.setInputFiles({
    name: "synthetic.wav",
    mimeType: "audio/wav",
    buffer: syntheticWav(),
  });
  await page.getByLabel("زمان ضبط به وقت تهران", { exact: true }).fill("12:00");
  publisher("stop");
  try {
    const durable = page.waitForResponse(
      (response) =>
        response.url().endsWith("/api/v1/calls") &&
        response.request().method() === "POST",
    );
    await page.getByRole("button", { name: "ثبت تماس", exact: true }).click();
    expect((await durable).status()).toBe(202);
    await page.getByRole("link", { name: "پیگیری پردازش" }).click();
    await expect(
      page.getByText("در صف", { exact: true }).first(),
    ).toBeVisible();
    await page.reload();
    await expect(
      page.getByRole("heading", { name: "جزئیات تماس" }),
    ).toBeVisible();
    await expect(
      page.getByText("در صف", { exact: true }).first(),
    ).toBeVisible();
  } finally {
    publisher("start");
  }
  await expect(
    page.getByText("انجام شده", { exact: true }).first(),
  ).toBeVisible({ timeout: 60_000 });
  await expect(
    page.getByRole("heading", { name: "مراحل پردازش" }),
  ).toBeVisible();

  await expect(
    page.locator(".stage-row").filter({ hasText: "تعیین واحد مسئول" }),
  ).toContainText("انجام شده");
  await expect(
    page.getByRole("heading", { name: "متن اصلی تماس" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "طبقه‌بندی تماس" }),
  ).toBeVisible();
  const range = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname.endsWith("/audio") &&
      response.status() === 206,
  );
  await page.getByRole("button", { name: "آماده‌سازی پخش" }).click();
  const streamed = await range;
  expect(streamed.headers()["content-range"]).toMatch(/^bytes /);
  const audio = page.getByLabel("پخش صدای تماس", { exact: true });
  await expect
    .poll(() => audio.evaluate((node: HTMLAudioElement) => node.readyState))
    .toBeGreaterThan(0);
  await audio.evaluate((node: HTMLAudioElement) => {
    node.currentTime = 8;
  });
  await expect
    .poll(() => audio.evaluate((node: HTMLAudioElement) => node.currentTime))
    .toBeGreaterThan(7.5);
  const grant = (await page.context().cookies(streamed.url())).find((row) =>
    row.name.startsWith("support_recording_"),
  );
  expect(grant?.httpOnly).toBe(true);
  expect(grant?.sameSite).toBe("Strict");
  const metadata = {
    "Sec-Fetch-Site": "same-origin",
    "Sec-Fetch-Dest": "audio",
  };
  expect(
    (
      await page.request.get(streamed.url(), {
        headers: { ...metadata, Range: "bytes=0-31" },
      })
    ).status(),
  ).toBe(206);
  expect(
    (
      await page.request.get(streamed.url(), {
        headers: { ...metadata, Authorization: "Bearer invalid" },
      })
    ).status(),
  ).toBe(401);
  expect(
    (
      await page.request.get(streamed.url(), {
        headers: { ...metadata, Range: "bytes=999999999-" },
      })
    ).status(),
  ).toBe(416);
  expect(
    (
      await page.request.get(streamed.url(), {
        headers: { ...metadata, "Sec-Fetch-Site": "cross-site" },
      })
    ).status(),
  ).toBe(401);
  await page.getByRole("button", { name: "نمایش شواهد" }).first().click();
  await expect(
    page.getByRole("heading", { name: "شواهد شکایت انتخاب‌شده" }),
  ).toBeVisible();
  for (const [width, height] of [
    [1440, 900],
    [390, 844],
  ] as const) {
    await page.setViewportSize({ width, height });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
    await page.screenshot({
      path: testInfo.outputPath(`detail-${width}.png`),
      fullPage: true,
    });
  }
  const second = await page.context().newPage();
  try {
    await second.goto(page.url());
    const anotherRange = second.waitForResponse(
      (response) =>
        new URL(response.url()).pathname.endsWith("/audio") &&
        response.status() === 206,
    );
    await second.getByRole("button", { name: "آماده‌سازی پخش" }).click();
    const secondUrl = (await anotherRange).url();
    expect(new URL(secondUrl).searchParams.get("player")).not.toBe(
      new URL(streamed.url()).searchParams.get("player"),
    );
    const release = page.waitForResponse(
      (response) =>
        new URL(response.url()).pathname.endsWith("/audio/session") &&
        response.request().method() === "DELETE",
    );
    await page.getByRole("link", { name: "حساب کاربری" }).click();
    expect((await release).status()).toBe(204);
    await expect(audio).toHaveCount(0);
    expect(
      (await page.request.get(streamed.url(), { headers: metadata })).status(),
    ).toBe(401);
    expect(
      (
        await second.request.get(secondUrl, {
          headers: { ...metadata, Range: "bytes=0-31" },
        })
      ).status(),
    ).toBe(206);
  } finally {
    await second.close();
  }
});

test("reconciles an accepted upload when the response is lost", async ({
  page,
}) => {
  await login(page, "/calls/new");
  let committed = 0;
  let reference: string | null = null;
  await page.route("**/api/v1/calls", async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    reference = await route.request().headerValue("idempotency-key");
    const result = await route.fetch();
    committed = result.status();
    await route.abort("connectionreset");
  });
  const receipt = page.waitForResponse(
    (response) =>
      response.url().includes("/api/v1/calls/registration-status?") &&
      response.ok(),
  );
  await page.getByLabel("فایل ضبط تماس", { exact: true }).setInputFiles({
    name: "synthetic-reconciliation.wav",
    mimeType: "audio/wav",
    buffer: syntheticWav(5),
  });
  await page.getByLabel("زمان ضبط به وقت تهران", { exact: true }).fill("12:00");
  await page.getByRole("button", { name: "ثبت تماس", exact: true }).click();
  expect((await (await receipt).json()).status).toBe("accepted");
  expect(committed).toBe(202);
  expect(Boolean(reference)).toBe(true);
  await expect(page.getByRole("link", { name: "پیگیری پردازش" })).toBeVisible();
  expect(
    await page.evaluate(
      () =>
        Object.keys(sessionStorage).filter((key) =>
          key.startsWith("support:registration:"),
        ).length,
    ),
  ).toBe(0);
});

test("restores a committed upload after its tab closes before the response arrives", async ({
  page,
}) => {
  await login(page, "/calls/new");
  let notify!: (value: { status: number; call: string; job: string }) => void;
  const committed = new Promise<{ status: number; call: string; job: string }>(
    (resolve) => {
      notify = resolve;
    },
  );
  let release!: () => void;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  let posts = 0;
  await page.context().route("**/api/v1/calls", async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    posts++;
    const response = await route.fetch();
    const body = await response.json();
    notify({ status: response.status(), call: body.call_id, job: body.job_id });
    await held;
    await route.abort("connectionreset").catch(() => undefined);
  });
  const context = page.context();
  try {
    await page.getByLabel("فایل ضبط تماس", { exact: true }).setInputFiles({
      name: "synthetic-tab-close.wav",
      mimeType: "audio/wav",
      buffer: syntheticWav(5),
    });
    await page
      .getByLabel("زمان ضبط به وقت تهران", { exact: true })
      .fill("12:00");
    await page.getByRole("button", { name: "ثبت تماس", exact: true }).click();
    const saved = await committed;
    expect(saved.status).toBe(202);
    await page.close();
    release();
    const reopened = await context.newPage();
    await reopened.goto("/calls/new");
    await expect(
      reopened.getByRole("link", { name: "پیگیری پردازش" }),
    ).toHaveAttribute("href", `/calls/${saved.call}?job=${saved.job}`);
    expect(posts).toBe(1);
  } finally {
    release();
  }
});

test("re-login recovers the same upload intent after a pre-storage disconnect", async ({
  page,
}) => {
  await login(page, "/calls/new");
  const file = {
    name: "pre-storage-recovery.wav",
    mimeType: "audio/wav",
    buffer: syntheticWav(4),
  };
  const path = "**/api/v1/calls";
  let key: string | null = null;
  await page.route(path, async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    key = await route.request().headerValue("idempotency-key");
    await route.abort("connectionreset");
  });
  const putFile = async () => {
    await page.getByLabel("فایل ضبط تماس", { exact: true }).setInputFiles(file);
    await page
      .getByLabel("زمان ضبط به وقت تهران", { exact: true })
      .fill("12:00");
  };
  await putFile();
  const interrupted = page.waitForEvent("requestfailed", {
    predicate: (request) =>
      request.method() === "POST" && request.url().endsWith("/api/v1/calls"),
  });
  await page.getByRole("button", { name: "ثبت تماس", exact: true }).click();
  await interrupted;
  expect(key).toMatch(/^[a-f0-9-]{36}$/);
  await page.unroute(path);
  await page.getByRole("link", { name: "حساب کاربری" }).click();
  await page.getByRole("button", { name: "خروج از حساب" }).click();
  await expect(page).toHaveURL(/\/signed-out$/);
  const missing = page.waitForResponse(
    (response) =>
      response
        .url()
        .includes(`/registration-status?client_reference=ui-${key}`) &&
      response.status() === 404,
  );
  await login(page, "/calls/new");
  await missing;
  const replay = page.getByRole("button", { name: "ارسال دوبارهٔ همین ثبت" });
  await expect(replay).toBeEnabled({ timeout: 10_000 });
  await putFile();
  const committed = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/v1/calls") &&
      response.request().method() === "POST",
  );
  await replay.click();
  const accepted = await committed;
  expect(accepted.status()).toBe(202);
  expect(await accepted.request().headerValue("idempotency-key")).toBe(key);
  const receipt = await accepted.json();
  await expect(
    page.getByRole("link", { name: "پیگیری پردازش" }),
  ).toHaveAttribute("href", `/calls/${receipt.call_id}?job=${receipt.job_id}`);
  const authorization = await accepted.request().headerValue("authorization");
  if (!authorization) throw new Error("Missing browser authorization");
  const headers = { Authorization: authorization };
  const jobs = await page.request.get(
    `/api/v1/jobs?call_id=${receipt.call_id}`,
    { headers },
  );
  expect(jobs.ok()).toBe(true);
  expect(
    (await jobs.json()).items.map((job: { id: string }) => job.id),
  ).toEqual([receipt.job_id]);
  const status = await page.request.get(
    `/api/v1/calls/registration-status?client_reference=ui-${key}`,
    { headers },
  );
  expect(status.ok()).toBe(true);
  expect(await status.json()).toMatchObject({
    status: "accepted",
    registration: receipt,
  });
});
