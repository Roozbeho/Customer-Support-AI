import { fireEvent, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { renderWorkspace } from "../test/workspace";
import { Paged } from "./Paged";

it("returns from a subsequent page depleted by concurrent changes", async () => {
  const view = renderWorkspace(
    <Paged<string>
      path="/api/v1/tickets"
      render={(items) => items.join(", ")}
    />,
  );
  view.api.mockImplementation(async (path) =>
    path.includes("cursor=")
      ? { items: [], next_cursor: null }
      : { items: ["تیکت نمونه"], next_cursor: "fixture" },
  );
  view.render();
  expect(await screen.findByText("تیکت نمونه")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "صفحهٔ بعد" }));
  expect(await screen.findByText("موردی پیدا نشد")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "صفحهٔ قبل" }));
  expect(await screen.findByText("تیکت نمونه")).toBeVisible();
});
