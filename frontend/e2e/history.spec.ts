import { expect, test, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { activeBrowser, browserAuthorization, login } from "./login";

type PagingFixture = {
  paging: {
    call: string;
    job: string;
    review: string;
    ticket: string;
    complaint: string;
  };
};

function fixture() {
  const directory = process.env.SUPPORT_FRONTEND_ARTIFACTS;
  if (!directory) throw new Error("Missing browser fixtures");
  return (
    JSON.parse(
      readFileSync(join(dirname(directory), "browser-fixtures.json"), "utf8"),
    ) as PagingFixture
  ).paging;
}

async function startPlayback(page: Page) {
  const streamed = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname.endsWith("/audio") &&
      response.status() === 206,
  );
  await page.getByRole("button", { name: "آماده‌سازی پخش" }).click();
  const url = new URL((await streamed).url());
  const audio = page.getByLabel("پخش صدای تماس", { exact: true });
  const element = await audio.elementHandle();
  const rotation = page.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      response.url().includes("/audio/session?") &&
      response.ok(),
  );
  await element.evaluate(async (node: HTMLAudioElement) => {
    node.loop = true;
    await node.play();
  });
  await rotation;
  const player = url.searchParams.get("player")?.replaceAll("-", "");
  const grant = (await page.context().cookies(url.href)).find(
    (cookie) => cookie.name === `support_recording_${player}`,
  );
  if (!grant) throw new Error("Missing grant for active player");
  return { url, grant, element };
}

test("same-session tab logout stops both players and revokes their server grants", async ({
  page,
  browser,
  baseURL,
}) => {
  const sample = fixture();
  const path = `/calls/${sample.call}?job=${sample.job}`;
  await login(page, path);
  const peer = await page.context().newPage();
  await browserAuthorization(peer, () => peer.goto(path));
  const other = await browser.newContext({ baseURL });
  try {
    const independent = await other.newPage();
    await login(independent, path);
    const [first, second, unrelated] = await Promise.all([
      startPlayback(page),
      startPlayback(peer),
      startPlayback(independent),
    ]);
    const replay = async (item: typeof first) =>
      (
        await page.request.get(item.url.href, {
          headers: {
            Cookie: `${item.grant.name}=${item.grant.value}`,
            Range: "bytes=0-31",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-Dest": "audio",
          },
        })
      ).status();
    expect(await replay(first)).toBe(206);
    expect(await replay(second)).toBe(206);
    expect(await replay(unrelated)).toBe(206);
    const revoke = (tab: Page, player: typeof first) =>
      tab.waitForResponse(
        (response) =>
          response.request().method() === "DELETE" &&
          new URL(response.url()).searchParams.get("player") ===
            player.url.searchParams.get("player"),
      );
    const releases = Promise.all([revoke(page, first), revoke(peer, second)]);
    const account = await page.context().newPage();
    await browserAuthorization(account, () => account.goto("/profile"));
    await account.getByRole("button", { name: "خروج از حساب" }).click();
    expect((await releases).map((response) => response.status())).toEqual([
      204, 204,
    ]);
    await expect(account).toHaveURL(/\/signed-out$/);
    await expect(page.getByLabel("پخش صدای تماس", { exact: true })).toHaveCount(
      0,
    );
    expect(
      await first.element.evaluate(
        (node: HTMLAudioElement) =>
          node.paused && node.getAttribute("src") === null,
      ),
    ).toBe(true);
    await expect(peer.getByLabel("پخش صدای تماس", { exact: true })).toHaveCount(
      0,
    );
    expect(
      await second.element.evaluate(
        (node: HTMLAudioElement) =>
          node.paused && node.getAttribute("src") === null,
      ),
    ).toBe(true);
    expect(await replay(first)).toBe(401);
    expect(await replay(second)).toBe(401);
    expect(await replay(unrelated)).toBe(206);
    await expect(
      independent.getByLabel("پخش صدای تماس", { exact: true }),
    ).toBeVisible();
  } finally {
    await other.close();
  }
});

test("uses compact workspace and bounded transcript pages with exact evidence navigation", async ({
  page,
}, testInfo) => {
  const sample = fixture();
  const original = `/api/v1/calls/${sample.call}/transcripts`;
  const requests: string[] = [];
  page.on("request", (request) => requests.push(request.url()));
  await login(
    page,
    `/calls/${sample.call}?job=${sample.job}&complaint=${sample.complaint}`,
  );
  const transcript = page
    .locator(".ant-card")
    .filter({ has: page.getByRole("heading", { name: "متن اصلی تماس" }) });
  await transcript.getByRole("button", { name: "صفحهٔ بعد" }).click();
  await expect(transcript.getByText(/page segment/).first()).toBeVisible();
  await expect(transcript.getByText("صفحهٔ ۲", { exact: true })).toBeVisible();
  const exact = page.waitForResponse(
    (response) =>
      new URL(response.url()).searchParams.has("start_segment_id") &&
      response.ok(),
  );
  await page
    .getByRole("button", { name: /^پخش شاهد/ })
    .first()
    .click();
  const evidence = await exact;
  const body = await evidence.json();
  expect(body.items[0].id).toBe(
    new URL(evidence.url()).searchParams.get("start_segment_id"),
  );
  await expect(transcript.locator("mark").first()).toBeVisible();
  await expect(
    transcript.getByRole("button", { name: "ابتدای متن" }),
  ).toBeVisible();
  await page.screenshot({
    path: testInfo.outputPath("paged-exact-evidence.png"),
  });
  expect(requests.some((url) => new URL(url).pathname === original)).toBe(
    false,
  );
  expect(
    requests.some((url) => /\/revisions$/.test(new URL(url).pathname)),
  ).toBe(false);

  const compact = page.waitForResponse(
    (response) =>
      new URL(response.url()).searchParams.get("include_history") === "false" &&
      response.ok(),
  );
  await page.goto(`/reviews/${sample.review}`);
  const workspace = await compact;
  expect(new URL(workspace.url()).searchParams.get("include_issues")).toBe(
    "false",
  );
  expect(await workspace.json()).toMatchObject({ history: [], issues: [] });
  await page.getByRole("button", { name: "اصلاح پیشنهاد" }).click();
  const dialog = page.getByRole("dialog");
  await dialog
    .getByRole("checkbox", { name: "نمایش متن کامل برای انتخاب شاهد" })
    .check();
  await dialog.getByRole("button", { name: "افزودن کل شاهد" }).first().click();
  await dialog.getByRole("button", { name: "صفحهٔ بعد" }).click();
  await expect(dialog.getByText("صفحهٔ ۲", { exact: true })).toBeVisible();
  await dialog.getByRole("button", { name: "افزودن کل شاهد" }).first().click();
  await expect(dialog.getByRole("button", { name: "حذف شاهد" })).toHaveCount(2);
  await dialog.getByRole("button", { name: "صفحهٔ قبل" }).click();
  await expect(dialog.getByRole("button", { name: "حذف شاهد" })).toHaveCount(2);
  await page.screenshot({
    path: testInfo.outputPath("paged-review-selection.png"),
  });
});

test("a department grant removed between pages denies the live continuation", async ({
  page,
  browser,
  baseURL,
}) => {
  const { ticket } = fixture();
  const context = await browser.newContext({ baseURL });
  try {
    const admin = await context.newPage();
    const adminHeaders = await activeBrowser(
      admin,
      "/profile",
      "synthetic-admin",
    );
    const scoped = "synthetic-ui-support";
    const scopedHeaders = await activeBrowser(
      page,
      `/tickets/${ticket}`,
      scoped,
    );
    const me = await page.request.get("/api/v1/users/me", {
      headers: scopedHeaders,
    });
    expect(me.ok()).toBe(true);
    const { id } = await me.json();
    const who = await admin.request.get(`/api/v1/users/${id}`, {
      headers: adminHeaders,
    });
    expect(who.ok()).toBe(true);
    const user = await who.json();
    const permissions = {
      roles: user.roles,
      sources: user.sources,
      active: user.active,
      display_name: user.display_name,
    };
    const panel = page
      .locator(".ant-card")
      .filter({ has: page.getByRole("heading", { name: "تاریخچهٔ تیکت" }) });
    const next = panel.getByRole("button", { name: "صفحهٔ بعد" });
    await expect(next).toBeEnabled();
    const update = await admin.request.patch(`/api/v1/users/${id}`, {
      headers: adminHeaders,
      data: { ...permissions, expected_version: user.version, departments: [] },
    });
    expect(update.ok()).toBe(true);
    try {
      const denied = page.waitForResponse(
        (response) =>
          response.url().includes("/history/page?") &&
          new URL(response.url()).searchParams.has("cursor"),
      );
      await next.click();
      expect((await denied).status()).toBe(404);
      await expect(panel.getByRole("alert")).toBeVisible();
      await expect(panel.getByText("paging fixture")).toHaveCount(0);
    } finally {
      const restored = await admin.request.patch(`/api/v1/users/${id}`, {
        headers: adminHeaders,
        data: {
          ...permissions,
          expected_version: (await update.json()).version,
          departments: user.departments,
        },
      });
      expect(restored.ok()).toBe(true);
    }
  } finally {
    await context.close();
  }
});

test("native playback recovers after the Redis grant expires during playback", async ({
  page,
}) => {
  const sample = fixture();
  await login(page, `/calls/${sample.call}?job=${sample.job}`);
  const playing = await startPlayback(page);
  await expect
    .poll(() =>
      playing.element.evaluate((audio: HTMLAudioElement) =>
        audio.paused ? 0 : audio.currentTime,
      ),
    )
    .toBeGreaterThan(1);
  const namespace = process.env.SUPPORT_TEST_PROJECT;
  const compose = process.env.SUPPORT_M02_COMPOSE;
  if (
    !namespace ||
    !/^support-test-[a-f0-9]{16}$/.test(namespace) ||
    !compose
  ) {
    throw new Error("Missing isolated Redis namespace");
  }
  // Expire only this synthetic player's live grant, using Redis's own TTL behavior.
  const hash = createHash("sha256").update(playing.grant.value).digest("hex");
  const key = `${namespace}:media:${sample.call}:${hash}`;
  const expiry = execFileSync(
    "../.venv/bin/python",
    [
      "-c",
      "import shlex,subprocess,sys; subprocess.run([*shlex.split(sys.argv[1]),'exec','-T','redis','redis-cli','PEXPIRE',sys.argv[2],'1'],check=True)",
      compose,
      key,
    ],
    { encoding: "utf8", timeout: 10_000 },
  );
  expect(expiry.trim()).toBe("1");
  // A fresh media URL forces Chromium to ask the edge again instead of reusing fully buffered bytes.
  const reconnect = new URL(playing.url);
  reconnect.searchParams.set("reconnect", "1");
  const oldRange = page.waitForResponse(
    (response) =>
      response.url() === reconnect.href && response.status() === 401,
  );
  const recoveredRange = page.waitForResponse(
    (response) =>
      response.url() === reconnect.href && response.status() === 206,
  );
  await playing.element.evaluate((audio: HTMLAudioElement, url) => {
    audio.src = url;
  }, reconnect.href);
  await oldRange;
  await recoveredRange;
  await expect
    .poll(() =>
      playing.element.evaluate((audio: HTMLAudioElement) =>
        audio.paused ? 0 : audio.currentTime,
      ),
    )
    .toBeGreaterThan(1);
});
