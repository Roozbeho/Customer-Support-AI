import { expect, test } from "@playwright/test";
import { login } from "./login";

test("edge serves RTL deep links, hashed assets, and its reserved service paths", async ({
  page,
  request,
}) => {
  const scriptResponse = page.waitForResponse(
    (response) =>
      response.url().includes("/assets/") && response.url().endsWith(".js"),
  );
  const deepLink = await request.get("/calls/example");
  await page.goto("/signed-out");
  expect(deepLink?.status()).toBe(200);
  expect(deepLink?.headers()["cache-control"]).toBe("no-store");
  expect(deepLink?.headers()["content-security-policy"]).toContain(
    "script-src 'self'",
  );
  expect((await scriptResponse).headers()["cache-control"]).toContain(
    "immutable",
  );
  await expect(page.locator("html")).toHaveAttribute("lang", "fa");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  const adminAlias = await request.get("/admin/", { maxRedirects: 0 });
  expect(adminAlias.status()).toBe(308);
  expect(adminAlias.headers().location).toBe("/admin");
  expect((await request.get("/admin")).headers()["cache-control"]).toBe(
    "no-store",
  );
  for (const path of [
    "/api/unknown",
    "/api/v1/nonexistent",
    "/health/internal",
    "/metrics",
    "/admin/master/console/",
    "/assets/missing-A1234567.js",
  ]) {
    const response = await request.get(path);
    expect(response.status(), path).toBe(404);
    expect(await response.text(), path).not.toContain('id="root"');
  }
  expect((await request.get("/health/live")).ok()).toBe(true);
  expect((await request.get("/openapi.json")).ok()).toBe(true);
});

test("shell keeps navigation accessible at desktop and mobile widths", async ({
  page,
}, testInfo) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.name));
  await page.setViewportSize({ width: 1440, height: 900 });
  await login(page, "/");
  await expect(
    page.getByRole("navigation", { name: "ناوبری اصلی" }),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: "نمای کلی" })).toBeFocused();
  const skip = page.getByRole("link", { name: "رفتن به محتوای اصلی" });
  for (let step = 0; step < 15; step++) {
    await page.keyboard.press("Shift+Tab");
    if (await skip.evaluate((element) => element === document.activeElement))
      break;
  }
  await expect(skip).toBeFocused();
  await page.screenshot({ path: testInfo.outputPath("desktop.png") });
  await page.setViewportSize({ width: 390, height: 844 });
  const button = page.getByRole("button", { name: "باز کردن ناوبری اصلی" });
  await page.keyboard.press("Tab");
  await expect(button).toBeFocused();
  await page.keyboard.press("Enter");
  const drawer = page.getByRole("dialog");
  await expect(drawer.getByRole("navigation")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(drawer).toBeHidden();
  await page.screenshot({ path: testInfo.outputPath("narrow.png") });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  expect(errors).toEqual([]);
});
