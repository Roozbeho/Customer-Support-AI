import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { activeBrowser, browserAuthorization, login } from "./login";

type Fixture = {
  review: string;
  call: string;
  supportingTicket: string;
  actor: Record<string, string>;
};

function fixture(): Fixture {
  const path = process.env.SUPPORT_FRONTEND_ARTIFACTS;
  if (!path) throw new Error("Missing isolated browser data");
  return JSON.parse(
    readFileSync(join(dirname(path), "browser-fixtures.json"), "utf8"),
  ) as Fixture;
}

async function pick(page: Page, label: string, option: string) {
  await page.getByRole("combobox", { name: label, exact: true }).click();
  await page.getByRole("option", { name: option, exact: true }).click();
}

async function decide(page: Page, reasonLabel: string, reason: string) {
  await page
    .getByRole("textbox", { name: new RegExp(reasonLabel) })
    .fill(reason);
  await page.getByRole("button", { name: "تأیید و ثبت", exact: true }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
}

test("assigned reviewer approves and primary team assigns and resolves exactly one ticket", async ({
  browser,
  baseURL,
}, testInfo) => {
  test.setTimeout(100_000);
  const sample = fixture();
  const contexts = await Promise.all(
    Array.from({ length: 5 }, () =>
      browser.newContext({ baseURL, viewport: { width: 1440, height: 900 } }),
    ),
  );
  const [
    adminContext,
    reviewerContext,
    leadContext,
    agentContext,
    supportContext,
  ] = contexts;
  if (
    !adminContext ||
    !reviewerContext ||
    !leadContext ||
    !agentContext ||
    !supportContext
  )
    throw new Error("Missing browser context");
  try {
    const admin = await adminContext.newPage();
    await login(admin, `/reviews/${sample.review}`, "synthetic-admin");
    await admin.getByRole("button", { name: "تعیین بازبین" }).click();
    await pick(admin, "بازبین", "بازبین آزمایشی");
    await decide(admin, "دلیل تصمیم", "واگذاری بازبینی آزمایشی");

    const reviewer = await reviewerContext.newPage();
    await login(reviewer, `/reviews/${sample.review}`, "synthetic-reviewer");
    await expect(
      reviewer.getByRole("heading", { name: "شواهد اصلی" }),
    ).toBeVisible();
    await reviewer.screenshot({
      path: testInfo.outputPath("review-desktop.png"),
    });
    await reviewer.setViewportSize({ width: 390, height: 844 });
    await reviewer.screenshot({
      path: testInfo.outputPath("review-mobile.png"),
    });
    await reviewer.getByRole("button", { name: "تأیید پیشنهاد" }).click();
    await decide(reviewer, "دلیل تصمیم", "شواهد اصلی بررسی و تأیید شد");
    await expect(reviewer.getByText("تصمیم ثبت شد")).toBeVisible();
    const reviewerHeaders = await browserAuthorization(reviewer, () =>
      reviewer.reload(),
    );
    const hidden = await reviewer.request.get(
      `/api/v1/reviews/${sample.review}/workspace`,
      { headers: reviewerHeaders },
    );
    expect(hidden.status()).toBe(404);

    const adminHeaders = await browserAuthorization(admin, () =>
      admin.reload(),
    );
    const list = await admin.request.get(
      `/api/v1/tickets?call_id=${sample.call}`,
      { headers: adminHeaders },
    );
    expect(list.status()).toBe(200);
    const items: { id: string }[] = (await list.json()).items;
    expect(items).toHaveLength(1);
    const id = items[0]!.id;

    const lead = await leadContext.newPage();
    await login(lead, `/tickets/${id}`, "synthetic-ui-lead");
    await expect(
      lead.getByRole("heading", { name: "جزئیات تیکت" }),
    ).toBeVisible();
    await lead.getByRole("button", { name: "واگذاری", exact: true }).click();
    await pick(lead, "مسئول", "کارشناس آزمایشی");
    await decide(lead, "دلیل", "ارجاع به کارشناس واحد اصلی");

    const agent = await agentContext.newPage();
    await login(agent, `/tickets/${id}`, "synthetic-ui-agent");
    await expect(
      agent.getByRole("button", { name: "واگذاری", exact: true }),
    ).toHaveCount(0);
    for (const option of ["در حال رسیدگی", "حل شده"]) {
      await agent
        .getByRole("button", { name: "تغییر وضعیت", exact: true })
        .click();
      await pick(agent, "وضعیت جدید", option);
      await decide(agent, "دلیل", "پیگیری آزمایشی مشتری");
    }
    await expect(
      agent.getByText("حل شده", { exact: true }).first(),
    ).toBeVisible();
    const agentHeaders = await browserAuthorization(agent, () =>
      agent.reload(),
    );
    await expect(
      agent.getByText("حل شده", { exact: true }).first(),
    ).toBeVisible();
    const history = await agent.request.get(`/api/v1/tickets/${id}/history`, {
      headers: agentHeaders,
    });
    expect(history.status()).toBe(200);
    expect(
      (await history.json()).map((entry: { state: string }) => entry.state),
    ).toEqual(["OPEN", "ASSIGNED", "IN_PROGRESS", "RESOLVED"]);
    await agent.screenshot({ path: testInfo.outputPath("ticket-desktop.png") });
    await agent.setViewportSize({ width: 390, height: 844 });
    await agent.screenshot({ path: testInfo.outputPath("ticket-mobile.png") });

    const supporting = await supportContext.newPage();
    const supportHeaders = await activeBrowser(
      supporting,
      `/tickets/${sample.supportingTicket}`,
      "synthetic-ui-support",
    );
    await expect(supporting.getByText("فروش · همکار")).toBeVisible();
    await expect(
      supporting.getByRole("button", { name: "واگذاری", exact: true }),
    ).toHaveCount(0);
    expect(
      (
        await supporting.request.get(`/api/v1/tickets/${id}/workspace`, {
          headers: supportHeaders,
        })
      ).status(),
    ).toBe(404);
    expect(
      (
        await supporting.request.get(`/api/v1/calls/${sample.call}/audio`, {
          headers: supportHeaders,
        })
      ).status(),
    ).toBe(404);
  } finally {
    await Promise.allSettled(contexts.map((context) => context.close()));
  }
});

test("overview and calls render without horizontal page overflow and with keyboard accessible data", async ({
  page,
}, testInfo) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.name));
  await page.setViewportSize({ width: 1440, height: 900 });
  await login(page, "/", "synthetic-admin");
  await expect(
    page.getByRole("heading", { name: "روند دریافت تماس‌ها" }),
  ).toBeVisible();
  await expect(page.locator(".trend-chart canvas").first()).toBeVisible();
  for (const [width, height] of [
    [1440, 900],
    [1280, 800],
    [768, 1024],
    [390, 844],
    [320, 844],
  ] as const) {
    await page.setViewportSize({ width, height });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
    await page.screenshot({
      path: testInfo.outputPath(`overview-${width}.png`),
    });
  }
  await page.getByText("جدول روزانه", { exact: true }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("table").first()).toBeVisible();
  const scan = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(
    scan.violations.map(({ id, nodes }) => ({
      id,
      targets: nodes.map((node) => node.target),
    })),
  ).toEqual([]);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page
    .getByRole("link", { name: "تماس‌ها", exact: true })
    .first()
    .click();
  await expect(
    page.getByRole("columnheader", { name: "زمان ضبط" }),
  ).toBeVisible();
  for (const [width, height] of [
    [1440, 900],
    [390, 844],
  ] as const) {
    await page.setViewportSize({ width, height });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
    await page.screenshot({ path: testInfo.outputPath(`calls-${width}.png`) });
  }
  expect(errors).toEqual([]);
});

test("auditor sees the audit tab and disabled enrollment is denied", async ({
  page,
  browser,
  baseURL,
}) => {
  const headers = await activeBrowser(page, "/admin", "synthetic-ui-auditor");
  await expect(
    page.getByRole("button", { name: "رویدادهای حسابرسی" }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "کاربران" })).toHaveCount(0);
  expect(
    (await page.request.get("/api/v1/dashboard", { headers })).status(),
  ).toBe(403);
  expect((await page.request.get("/api/v1/users", { headers })).status()).toBe(
    403,
  );
  const disabled = await browser.newContext({ baseURL });
  try {
    const denied = await disabled.newPage();
    await login(denied, "/profile", "synthetic-ui-disabled");
    await expect(
      denied.getByText("دسترسی به فضای کار مجاز نیست"),
    ).toBeVisible();
  } finally {
    await disabled.close();
  }
});

test("administrator can operate responsive sections without a tablist overflow", async ({
  page,
}, testInfo) => {
  await login(page, "/admin");
  for (const width of [1440, 390, 320]) {
    await page.setViewportSize({ width, height: 900 });
    const policies = page.getByRole("button", { name: "سیاست‌های ارجاع" });
    await policies.focus();
    await page.keyboard.press("Enter");
    await expect(policies).toHaveAttribute("aria-pressed", "true");
    await expect(
      page.getByRole("region", { name: "سیاست‌های ارجاع" }),
    ).toBeVisible();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
    const scan = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();
    expect(scan.violations.map(({ id }) => id)).toEqual([]);
    await page.screenshot({ path: testInfo.outputPath(`admin-${width}.png`) });
  }
});

test("clearing a ticket department also clears its dependent role in the live API", async ({
  page,
}) => {
  const headers = await activeBrowser(page, "/tickets", "synthetic-admin");
  const response = await page.request.get("/api/v1/departments?active=true", {
    headers,
  });
  expect(response.ok()).toBe(true);
  const { items }: { items: { id: string }[] } = await response.json();
  expect(items.length).toBeGreaterThan(0);
  const initial = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname === "/api/v1/tickets" &&
      new URL(response.url()).searchParams.get("department_role") === "primary",
  );
  await page.goto(
    `/tickets?department_id=${items[0]!.id}&department_role=primary`,
  );
  expect((await initial).status()).toBe(200);
  const department = page.getByRole("combobox", { name: "واحد", exact: true });
  const control = department.locator(
    "xpath=ancestor::div[contains(@class,'ant-select') and contains(@class,'ant-select-allow-clear')][1]",
  );
  await control.hover();
  await control.locator(".ant-select-clear").click();
  const updated = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return (
      url.pathname === "/api/v1/tickets" &&
      !url.searchParams.has("department_id")
    );
  });
  await page.getByRole("button", { name: "اعمال فیلتر" }).click();
  const result = await updated;
  expect(result.status()).toBe(200);
  expect(new URL(result.url()).searchParams.has("department_role")).toBe(false);
  await expect(page).not.toHaveURL(/department_role/);
  await page.goBack();
  await expect(page).toHaveURL(/department_role=primary/);
});

test("creates and edits an authorized department from the responsive workspace", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await login(page, "/admin");
  await page.getByRole("button", { name: "ایجاد واحد" }).click();
  const dialog = page.getByRole("dialog", { name: "ایجاد واحد" });
  await expect(dialog).toBeVisible();
  await expect
    .poll(() =>
      dialog.evaluate((element) =>
        element
          .getAnimations({ subtree: true })
          .every((animation) => animation.playState !== "running"),
      ),
    )
    .toBe(true);
  const scan = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(
    scan.violations.map(({ id, nodes }) => ({
      id,
      targets: nodes.map((node) => node.target),
    })),
  ).toEqual([]);
  await page.screenshot({
    path: testInfo.outputPath("department-editor-390.png"),
  });
  await dialog
    .getByRole("textbox", { name: "کد واحد" })
    .fill("part3a_synthetic");
  await dialog.getByRole("textbox", { name: /نام/ }).fill("واحد آزمایشی رابط");
  await dialog
    .getByRole("textbox", { name: "توضیحات" })
    .fill("واحد مصنوعی برای آزمون رابط");
  await dialog
    .getByRole("textbox", { name: "مسئولیت‌ها" })
    .fill("پیگیری مورد آزمایشی");
  await dialog
    .getByRole("textbox", { name: "راهنمای ارجاع" })
    .fill("ارجاع آزمایشی");
  const created = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname === "/api/v1/departments" &&
      response.request().method() === "POST",
  );
  await dialog.getByRole("button", { name: "ثبت" }).click();
  const saved = await created;
  expect(saved.ok()).toBe(true);
  const initial: { id: string; version: number } = await saved.json();
  await expect(dialog).toBeHidden();
  const entry = page
    .getByRole("listitem")
    .filter({ hasText: "واحد آزمایشی رابط" });
  await entry.getByRole("button", { name: /ویرایش/ }).click();
  const edit = page.getByRole("dialog", { name: "ویرایش واحد" });
  await edit.getByRole("textbox", { name: /نام/ }).fill("واحد ویرایش شده");
  const edited = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname ===
        `/api/v1/departments/${initial.id}` &&
      response.request().method() === "PATCH",
  );
  await edit.getByRole("button", { name: "ثبت" }).click();
  const result = await edited;
  expect(result.ok()).toBe(true);
  expect(result.request().postDataJSON().expected_version).toBe(
    initial.version,
  );
  await expect(edit).toBeHidden();
  await expect(
    page.getByRole("strong").filter({ hasText: "واحد ویرایش شده" }),
  ).toBeVisible();
});
