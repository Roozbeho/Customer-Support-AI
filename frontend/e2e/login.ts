import { expect, type Page } from "@playwright/test";

export async function login(
  page: Page,
  path: string,
  username = "synthetic-admin",
) {
  const password = process.env.SUPPORT_BROWSER_PASSWORD;
  if (!password) throw new Error("Missing isolated browser credential");
  await page.goto(path);
  await page.getByRole("button", { name: "ورود با حساب سازمانی" }).click();
  await page.locator("#username").fill(username);
  await page.locator("#password").fill(password);
  const outcome = page.waitForResponse(
    (response) => response.url().endsWith("/api/v1/users/me"),
    { timeout: 15_000 },
  );
  await page.locator("#kc-login").click();
  if ((await outcome).ok()) {
    await expect
      .poll(() => {
        const current = new URL(page.url());
        return current.pathname + current.search + current.hash;
      })
      .toBe(path);
  }
  await expect(
    page.getByRole("button", { name: "ورود با حساب سازمانی" }),
  ).toBeHidden();
}

export async function activeBrowser(
  page: Page,
  path: string,
  username: string,
) {
  return browserAuthorization(page, () => login(page, path, username));
}

export async function browserAuthorization(
  page: Page,
  open: () => Promise<unknown>,
) {
  const identity = page.waitForRequest((request) =>
    request.url().endsWith("/api/v1/users/me"),
  );
  await open();
  const authorization = await (await identity).headerValue("authorization");
  if (!authorization) throw new Error("Missing browser identity");
  return { Authorization: authorization };
}
