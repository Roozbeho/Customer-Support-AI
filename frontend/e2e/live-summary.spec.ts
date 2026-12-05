import { writeFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import { login } from "./login";

test("uploads the approved Persian recording and reloads its live summary", async ({
  page,
}, testInfo) => {
  test.setTimeout(300_000);
  const fixture = process.env.SUPPORT_LIVE_AI_FIXTURE;
  const resultPath = process.env.SUPPORT_LIVE_AI_BROWSER_RESULT;
  if (!fixture || !resultPath) throw new Error("Missing isolated live fixture");

  await page.setViewportSize({ width: 1440, height: 900 });
  await login(page, "/calls/new");
  await page
    .getByLabel("فایل ضبط تماس", { exact: true })
    .setInputFiles(fixture);
  await page.getByLabel("زمان ضبط به وقت تهران", { exact: true }).fill("12:00");
  const accepted = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname === "/api/v1/calls" &&
      response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "ثبت تماس", exact: true }).click();
  const response = await accepted;
  expect(response.status()).toBe(202);
  const { call_id, job_id } = await response.json();
  await page.getByRole("link", { name: "پیگیری پردازش" }).click();
  const card = page.locator(".ant-card").filter({
    has: page.getByRole("heading", { name: "خلاصهٔ تماس", exact: true }),
  });
  const highlights = card.getByRole("listitem");
  await expect(highlights.first()).toBeVisible({ timeout: 240_000 });
  const saved = await highlights.allTextContents();
  expect(saved.join(" ")).toMatch(/\p{Script=Arabic}/u);
  await expect(
    page.getByRole("heading", { name: "طبقه‌بندی تماس" }),
  ).toBeVisible({ timeout: 60_000 });
  await card.screenshot({ path: testInfo.outputPath("summary-desktop.png") });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload();
  await expect(highlights).toHaveText(saved);
  await card.scrollIntoViewIfNeeded();
  await expect(card).toBeInViewport();
  expect(
    await card.evaluate((element) => element.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await card.screenshot({ path: testInfo.outputPath("summary-mobile.png") });
  await writeFile(
    resultPath,
    JSON.stringify({ call_id, job_id, highlights: saved }),
  );
});
