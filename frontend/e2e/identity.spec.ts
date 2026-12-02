import { expect, test } from "@playwright/test";
import { login } from "./login";

test("real PKCE login, protected reload, token renewal, and logout", async ({
  page,
  request,
}) => {
  test.setTimeout(60_000);
  await login(page, "/profile?restore=1");
  await expect(page).toHaveURL(/\/profile\?restore=1$/);
  await expect(
    page.getByRole("heading", { name: "حساب کاربری" }),
  ).toBeVisible();
  expect((await request.get("/api/v1/users/me")).status()).toBe(401);

  const firstUserResponse = page.waitForResponse(
    (response) => response.url().endsWith("/api/v1/users/me") && response.ok(),
  );
  await page.reload();
  await firstUserResponse;
  await expect(page).toHaveURL(/\/profile\?restore=1$/);

  const refresh = page.waitForResponse(
    (response) =>
      response.url().endsWith("/protocol/openid-connect/token") &&
      response.request().postData()?.startsWith("grant_type=refresh_token") ===
        true &&
      response.ok(),
  );
  await expect(async () => {
    await page.evaluate(() => window.dispatchEvent(new Event("focus")));
    const response = await Promise.race([
      refresh,
      new Promise<null>((resolve) => setTimeout(() => resolve(null), 900)),
    ]);
    expect(Boolean(response)).toBe(true);
  }).toPass({ timeout: 20_000 });
  await expect(
    page.getByRole("heading", { name: "حساب کاربری" }),
  ).toBeVisible();

  const storedCredential = await page.evaluate(() =>
    [sessionStorage, localStorage].some((storage) =>
      Object.values(storage).some((value) =>
        /(?:access_token|refresh_token|eyJ[a-zA-Z0-9_-]+\.)/.test(value),
      ),
    ),
  );
  expect(storedCredential).toBe(false);
  await page.getByRole("button", { name: "خروج از حساب" }).click();
  await expect(page).toHaveURL(/\/signed-out$/);
  await expect(
    page.getByRole("heading", { name: "از حساب خارج شدید" }),
  ).toBeVisible();
});

test("Keycloak identity without application enrollment is denied", async ({
  page,
}) => {
  await login(page, "/profile", "synthetic-burst-1");
  await expect(page.getByText("دسترسی به فضای کار مجاز نیست")).toBeVisible();
  await expect(page.getByRole("navigation")).toHaveCount(0);
});
