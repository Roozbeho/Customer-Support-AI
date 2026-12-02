import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it } from "vitest";
import { ApiFailure } from "../../api/client";
import { renderWorkspace } from "../../test/workspace";
import Calls from "./Calls";

const call = {
  id: "123e4567-e89b-42d3-a456-426614174000",
  source_id: "manual",
  recorded_at: "2026-12-01T10:00:00Z",
};

it("preserves the exact cohort while updating filters and clears the cohort explicitly", async () => {
  const view = renderWorkspace(
    <Calls />,
    "/calls?since=2026-11-30T20%3A30%3A00Z&before=2026-12-02T20%3A30%3A00Z",
  );
  view.api.mockImplementation(async (path) => ({
    items: path.startsWith("/api/v1/calls?") ? [call] : [],
    next_cursor: null,
  }));
  view.render();
  expect(await screen.findByRole("link", { name: call.id })).toHaveAttribute(
    "href",
    "/calls/" + call.id,
  );
  expect(
    screen.getByRole("textbox", { name: "ضبط از تاریخ میلادی" }),
  ).toHaveValue("2026-12-01");
  expect(
    screen.getByRole("textbox", { name: "ضبط تا تاریخ میلادی" }),
  ).toHaveValue("2026-12-02");
  fireEvent.change(screen.getByRole("textbox", { name: "شناسهٔ تماس" }), {
    target: { value: call.id },
  });
  fireEvent.click(screen.getByRole("button", { name: "جست‌وجو" }));
  await waitFor(() => {
    const path = view.api.mock.calls
      .map(([url]) => url)
      .find((url) => url.includes("call_id="));
    const { searchParams } = new URL(path!, location.origin);
    expect(searchParams.get("since")).toBe("2026-11-30T20:30:00Z");
    expect(searchParams.get("before")).toBe("2026-12-02T20:30:00Z");
    expect(searchParams.get("call_id")).toBe(call.id);
  });
  fireEvent.click(screen.getByRole("button", { name: "حذف فیلترها" }));
  await waitFor(() =>
    expect(screen.getByRole("textbox", { name: "شناسهٔ تماس" })).toHaveValue(""),
  );
}, 20_000);

it("gives auditors a read-only list and recovers after a transport failure", async () => {
  const view = renderWorkspace(<Calls />, "/calls", ["auditor"]);
  view.api.mockRejectedValueOnce(new ApiFailure(503, "not_ready"));
  view.api.mockResolvedValue({ items: [call], next_cursor: null });
  view.render();
  const retry = await screen.findByRole("button", { name: "تلاش دوباره" });
  expect(
    screen.queryByRole("link", { name: "بارگذاری تماس" }),
  ).not.toBeInTheDocument();
  fireEvent.click(retry);
  expect(await screen.findByText(call.id)).toBeVisible();
  expect(screen.queryByRole("link", { name: call.id })).not.toBeInTheDocument();
  expect(
    screen.queryByRole("combobox", { name: "مشتری" }),
  ).not.toBeInTheDocument();
  expect(
    view.api.mock.calls.every(([path]) => path.startsWith("/api/v1/calls")),
  ).toBe(true);
}, 20_000);
