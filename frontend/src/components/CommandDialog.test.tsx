import { deferred } from "../test/deferred";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { ApiFailure } from "../api/client";
import { renderWorkspace } from "../test/workspace";
import { CommandDialog } from "./CommandDialog";

function open(
  confirm: (reason: string, key: string) => Promise<void>,
  ready = true,
) {
  const close = vi.fn();
  const refresh = vi.fn().mockRejectedValue(new Error("offline"));
  renderWorkspace(
    <CommandDialog
      title="تصمیم"
      ready={ready}
      confirm={confirm}
      onClose={close}
      onConflict={refresh}
    />,
  ).render();
  return {
    close,
    refresh,
    submit: screen.getByRole("button", { name: "تأیید و ثبت" }),
  };
}

function reason(value: string) {
  fireEvent.change(screen.getByRole("textbox", { name: "دلیل" }), {
    target: { value },
  });
}

it("validates the reason and sends one trimmed command during repeated submits", async () => {
  const result = deferred<void>();
  const confirm = vi.fn(() => result.promise);
  const { close, submit } = open(confirm);
  reason("   ");
  fireEvent.click(submit);
  expect(await screen.findByText("دلیل این اقدام را بنویسید")).toBeVisible();
  expect(confirm).not.toHaveBeenCalled();
  reason("  بررسی شد  ");
  fireEvent.click(submit);
  fireEvent.click(submit);
  await waitFor(() =>
    expect(confirm).toHaveBeenCalledExactlyOnceWith(
      "بررسی شد",
      expect.stringMatching(/^[a-f0-9-]{36}$/),
    ),
  );
  expect(close).not.toHaveBeenCalled();
  result.resolve();
  await waitFor(() => expect(close).toHaveBeenCalledTimes(1));
}, 12_000);

it.each([new ApiFailure(409, "version_conflict"), new Error("lost response")])(
  "blocks a repeated command after conflict or network uncertainty",
  async (error) => {
    const confirm = vi.fn().mockRejectedValue(error);
    const { refresh, submit } = open(confirm);
    reason("بررسی شد");
    fireEvent.click(submit);
    await waitFor(() => expect(submit).toBeDisabled());
    expect(refresh).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(screen.getByRole("alert")).toBeVisible());
    fireEvent.click(submit);
    expect(confirm).toHaveBeenCalledTimes(1);
    expect(
      screen.getByRole("button", { name: "بازگشت به وضعیت فعلی" }),
    ).toBeVisible();
  },
  12_000,
);

it("does not submit without the required action input", () => {
  const confirm = vi.fn();
  const { submit } = open(confirm, false);
  expect(submit).toBeDisabled();
  fireEvent.click(submit);
  expect(confirm).not.toHaveBeenCalled();
});
