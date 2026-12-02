import { fireEvent, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { SelectorPages } from "../components/SelectorPages";
import { renderWorkspace } from "../test/workspace";
import { useSelector } from "./selector";

function Directory({ paging }: { paging: "cursor" | "after" }) {
  const options = useSelector<{ id: string }>(
    "/api/v1/synthetic",
    true,
    paging,
  );
  return (
    <>
      <output>{options.items.map((row) => row.id).join("،")}</output>
      <SelectorPages query={options} />
    </>
  );
}

it("loads choices past the first cursor page", async () => {
  const view = renderWorkspace(<Directory paging="cursor" />);
  view.api
    .mockResolvedValueOnce({ items: [{ id: "یک" }], next_cursor: "cursor-2" })
    .mockResolvedValueOnce({ items: [{ id: "دو" }], next_cursor: null });
  view.render();
  fireEvent.click(
    await screen.findByRole("button", { name: "گزینه‌های بیشتر" }),
  );
  expect(await screen.findByText("یک،دو")).toBeVisible();
  expect(view.api.mock.calls[1]?.[0]).toContain("cursor=cursor-2");
});

it("uses the last identifier for eligible reviewer pagination", async () => {
  const view = renderWorkspace(<Directory paging="after" />);
  view.api
    .mockResolvedValueOnce(
      Array.from({ length: 25 }, (_, n) => ({ id: String(n + 1) })),
    )
    .mockResolvedValueOnce([{ id: "آخر" }]);
  view.render();
  fireEvent.click(
    await screen.findByRole("button", { name: "گزینه‌های بیشتر" }),
  );
  expect(await screen.findByText(/آخر/)).toBeVisible();
  expect(view.api.mock.calls[1]?.[0]).toContain("after=25");
});
