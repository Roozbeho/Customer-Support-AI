import { expect, test } from "@playwright/test";

const item = (page, id) => page.locator(`[data-entity="${id}"]`);
const side = (page) => page.getByRole("navigation");
const dismiss = (page) => page.keyboard.press("Escape");

test("loads real source data and drills to code", async ({ page }) => {
  const pageErrors = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "System architecture" }),
  ).toBeVisible();
  await expect(item(page, "application:backend")).toBeVisible();
  await item(page, "application:backend").dblclick();
  await expect(
    page.getByRole("button", { name: "Components", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: /Search components, files/ }).click();
  const search = page.getByRole("textbox", { name: "Search components" });
  await search.fill("create_app src/support_ai/api.py");
  await expect(
    page
      .getByRole("dialog")
      .getByRole("button", { name: /create_app/ })
      .first(),
  ).toBeVisible();
  await search.press("Enter");
  await expect(
    page.getByRole("heading", { name: "create_app", exact: true }),
  ).toBeVisible();
  await page.getByRole("tab", { name: "Source" }).click();
  await expect(page.getByText("Redacted declaration preview")).toBeVisible();
  await expect(
    page.getByText("src/support_ai/api.py", { exact: true }).last(),
  ).toBeVisible();
  expect(pageErrors).toEqual([]);
});

test("shows real field-level ERD and filters API operations", async ({
  page,
}) => {
  await page.goto("/");
  await side(page)
    .getByRole("button", { name: "Database", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Database explorer" }),
  ).toBeVisible();
  await page.getByRole("button", { name: /Search components, files/ }).click();
  await page
    .getByRole("textbox", { name: "Search components" })
    .fill("user_roles table");
  await page
    .getByRole("dialog")
    .getByRole("button", { name: /user_roles/ })
    .first()
    .click();
  await expect(
    page.getByRole("heading", { name: "user_roles", exact: true }),
  ).toBeVisible();
  await expect(page.getByText("Columns and constraints")).toBeVisible();
  await expect(page.getByText("Migration history")).toBeVisible();
  const table = item(page, "table:user_roles");
  await expect(
    table.locator('.react-flow__handle[data-handleid="user_id"]'),
  ).toHaveCount(2);
  await table.getByRole("button", { name: "Collapse table" }).click();
  await expect(
    table.locator('.react-flow__handle[data-handleid="user_id"]'),
  ).toHaveCount(0);
  await table.getByRole("button", { name: "Expand table" }).click();
  await expect(
    table.locator('.react-flow__handle[data-handleid="user_id"]'),
  ).toHaveCount(2);
  await side(page)
    .getByRole("button", { name: "API explorer", exact: true })
    .click();
  await page.getByRole("button", { name: "Filters", exact: true }).click();
  await page.getByLabel("HTTP method").selectOption("POST");
  await expect(page.locator('[data-entity^="api:GET:"]')).toHaveCount(0);
  await expect(item(page, "api:POST:/api/v1/calls")).toBeAttached();
});

test("edits separate proposals and persists positions, undo and saved views", async ({
  page,
}) => {
  await page.goto("/");
  await expect(item(page, "application:backend")).toBeVisible();
  await page.getByRole("button", { name: "Proposed", exact: true }).click();
  await page.getByRole("button", { name: "Workspace actions" }).click();
  await page
    .getByRole("button", { name: "Add component", exact: true })
    .click();
  await page
    .getByLabel("Name", { exact: true })
    .fill("Proposed notification service");
  await page
    .getByLabel("Description", { exact: true })
    .fill("Design proposal for a separate boundary.");
  await page.getByRole("button", { name: "Add to diagram" }).click();
  await expect(
    page.getByRole("heading", { name: "Proposed notification service" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Undo", exact: true }).click();
  await expect(page.locator('[data-entity^="local:"]')).toHaveCount(0);
  await page.getByRole("button", { name: "Redo", exact: true }).click();
  await expect(page.locator('[data-entity^="local:"]')).toHaveCount(1);
  await page.getByRole("button", { name: "Actual", exact: true }).click();
  await expect(page.locator('[data-entity^="local:"]')).toHaveCount(0);
  await page.getByRole("button", { name: "Layout options" }).click();
  await page.getByRole("button", { name: /Auto layout vertically/ }).click();
  await expect
    .poll(() =>
      page.evaluate(
        () =>
          JSON.parse(localStorage.getItem("support-architecture-workspace-v1"))
            .state.workspace.positions["actual||system||1|"]?.[
            "application:backend"
          ]?.x,
      ),
    )
    .toEqual(expect.any(Number));
  await page.getByRole("button", { name: "Workspace actions" }).click();
  await page.getByRole("button", { name: "Save current view" }).click();
  await page.getByLabel("Name", { exact: true }).fill("Vertical system");
  await page.getByRole("button", { name: "Save view", exact: true }).click();
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Vertical system" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Proposed", exact: true }).click();
  await expect(page.locator('[data-entity^="local:"]')).toHaveCount(1);
});

test("opens evidence-backed workflows, traces dependencies, and exports diagrams", async ({
  page,
}) => {
  await page.goto("/");
  await side(page)
    .getByRole("button", { name: "Workflows", exact: true })
    .click();
  await item(page, "workflow:ingestion").dblclick();
  await page.getByRole("button", { name: "Next workflow step" }).click();
  await expect(page.getByText(/Step 1 \//)).toBeVisible();
  await side(page)
    .getByRole("button", { name: "Dependencies", exact: true })
    .click();
  await page.getByRole("button", { name: "Find path", exact: true }).click();
  await expect(
    page.getByRole("dialog", { name: "Find dependency path" }),
  ).toBeVisible();
  await dismiss(page);
  await page.getByRole("button", { name: "Export", exact: true }).click();
  const exported = page.waitForEvent("download");
  await page.getByRole("button", { name: "Mermaid", exact: true }).click();
  expect((await exported).suggestedFilename()).toBe("architecture-diagram.mmd");
  await page.getByRole("button", { name: "Light theme" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
});

test("adapts the navigation and canvas on a smaller viewport", async ({
  page,
}) => {
  await page.setViewportSize({ width: 768, height: 850 });
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "System architecture" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Collapse navigation" }).click();
  await expect(
    page.getByRole("button", { name: "Expand navigation" }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Fit diagram" })).toBeVisible();
  await page.getByRole("button", { name: "Expand inspector" }).click();
  await expect(
    page.getByRole("complementary", { name: "Node inspector" }),
  ).toBeVisible();
});

test("downloads SVG and PNG from the actual diagram on a narrow viewport", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "System architecture" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Expand navigation" }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Fit diagram" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  for (const [label, suffix] of [
    ["SVG", "svg"],
    ["PNG", "png"],
  ]) {
    await page.getByRole("button", { name: "Export", exact: true }).click();
    const download = page.waitForEvent("download");
    await page.getByRole("button", { name: label, exact: true }).click();
    const file = await download;
    expect(file.suggestedFilename()).toBe(`architecture-diagram.${suffix}`);
    expect(await file.failure()).toBeNull();
  }
});

test("persists manual drag positions and leaves source topology intact after refresh", async ({
  page,
}) => {
  await page.goto("/");
  const api = item(page, "application:backend");
  await expect(api).toBeVisible();
  const box = await api.boundingBox();
  if (!box) throw new Error("Backend node was not rendered.");
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(
    box.x + box.width / 2 + 28,
    box.y + box.height / 2 + 25,
    { steps: 6 },
  );
  await page.mouse.up();
  const stored = () =>
    page.evaluate(
      () =>
        JSON.parse(
          localStorage.getItem("support-architecture-workspace-v1") ?? "{}",
        ).state?.workspace.positions["actual||system||1|"]?.[
          "application:backend"
        ],
    );
  await expect
    .poll(stored)
    .toMatchObject({ x: expect.any(Number), y: expect.any(Number) });
  const position = await stored();
  await page.getByRole("button", { name: "Refresh", exact: true }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Architecture refreshed" }),
  ).toBeVisible();
  await page.reload();
  await expect(api).toBeVisible();
  expect(await stored()).toEqual(position);
});
