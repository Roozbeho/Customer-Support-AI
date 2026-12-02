import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { renderWorkspace } from "../../test/workspace";
import { ApiFailure } from "../../api/client";
import RecordingPlayer from "./RecordingPlayer";

afterEach(() => vi.restoreAllMocks());

it("revokes a mint that completes after teardown and uses the same player identity", async () => {
  const env = renderWorkspace(
    <RecordingPlayer callId="one" onTime={vi.fn()} />,
  );
  let complete!: (value: unknown) => void;
  env.api
    .mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          complete = resolve;
        }),
    )
    .mockResolvedValue(undefined);
  const view = env.render();
  fireEvent.click(screen.getByRole("button", { name: "آماده‌سازی پخش" }));
  expect(env.api).toHaveBeenCalledTimes(1);
  view.unmount();
  expect(env.api).toHaveBeenCalledTimes(1);
  await act(async () => complete({ expires_in: 30 }));
  await waitFor(() => expect(env.api).toHaveBeenCalledTimes(2));
  expect(env.api.mock.calls[0]?.[0]).toBe(env.api.mock.calls[1]?.[0]);
  expect(env.api.mock.calls[1]?.[1]).toMatchObject({
    method: "DELETE",
    keepalive: true,
  });
});

it("recovers from a malformed grant by starting a fresh preparation", async () => {
  vi.spyOn(HTMLMediaElement.prototype, "pause").mockImplementation(
    () => undefined,
  );
  vi.spyOn(HTMLMediaElement.prototype, "load").mockImplementation(
    () => undefined,
  );
  const env = renderWorkspace(
    <RecordingPlayer callId="one" onTime={vi.fn()} />,
  );
  env.api
    .mockResolvedValueOnce({ expires_in: 200 })
    .mockResolvedValueOnce({ expires_in: 30 })
    .mockResolvedValue(undefined);
  env.render();
  fireEvent.click(screen.getByRole("button", { name: "آماده‌سازی پخش" }));
  expect(await screen.findByRole("alert")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "آماده‌سازی پخش" }));
  const audio = await screen.findByLabelText("پخش صدای تماس");
  expect(audio).toHaveAttribute("src", expect.stringContaining("?player="));
});

it("restores the position and play intent through separate native audio expiries", async () => {
  const pause = vi
    .spyOn(HTMLMediaElement.prototype, "pause")
    .mockImplementation(() => undefined);
  const load = vi
    .spyOn(HTMLMediaElement.prototype, "load")
    .mockImplementation(() => undefined);
  const play = vi
    .spyOn(HTMLMediaElement.prototype, "play")
    .mockResolvedValue(undefined);
  const readyState = vi
    .spyOn(HTMLMediaElement.prototype, "readyState", "get")
    .mockReturnValue(1);
  const position = vi.fn();
  const env = renderWorkspace(
    <RecordingPlayer callId="one" onTime={position} />,
  );
  env.api.mockResolvedValue({ expires_in: 30 });
  const view = env.render();
  fireEvent.click(screen.getByRole("button", { name: "آماده‌سازی پخش" }));
  const audio = (await screen.findByLabelText(
    "پخش صدای تماس",
  )) as HTMLAudioElement;
  fireEvent.play(audio);
  await waitFor(() => expect(env.api).toHaveBeenCalledTimes(2));
  for (const [seconds, attempts] of [
    [2.3, 3],
    [3.4, 4],
  ] as const) {
    audio.currentTime = seconds;
    fireEvent.timeUpdate(audio);
    expect(position).toHaveBeenLastCalledWith(seconds * 1000);
    fireEvent.error(audio);
    await waitFor(() => expect(env.api).toHaveBeenCalledTimes(attempts));
    expect(load).toHaveBeenCalledTimes(attempts - 2);
    audio.currentTime = 0;
    fireEvent.loadedMetadata(audio);
    expect(audio.currentTime).toBe(seconds);
    expect(play).toHaveBeenCalledTimes(attempts - 2);
    fireEvent.canPlay(audio);
  }
  fireEvent.change(screen.getByRole("combobox", { name: "سرعت پخش" }), {
    target: { value: "1.5" },
  });
  expect(audio.playbackRate).toBe(1.5);
  readyState.mockReturnValue(0);
  view.unmount();
  expect(pause).toHaveBeenCalledTimes(1);
  expect(audio).not.toHaveAttribute("src");
  await waitFor(() =>
    expect(env.api.mock.calls.at(-1)?.[1]?.method).toBe("DELETE"),
  );
}, 15_000);

it.each([403, 503])(
  "keeps the transcript fallback available after HTTP %s",
  async (status) => {
    const env = renderWorkspace(
      <RecordingPlayer callId="one" onTime={vi.fn()} />,
    );
    env.api.mockRejectedValue(
      new ApiFailure(status, "media_session_unavailable"),
    );
    env.render();
    fireEvent.click(screen.getByRole("button", { name: "آماده‌سازی پخش" }));
    expect(
      await screen.findByText("متن تماس همچنان قابل بررسی است."),
    ).toBeVisible();
    expect(screen.queryByLabelText("پخش صدای تماس")).not.toBeInTheDocument();
  },
  12_000,
);
