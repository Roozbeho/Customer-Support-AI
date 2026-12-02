import { render } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import Trend from "./Trend";

const chart = vi.hoisted(() => ({
  setOption: vi.fn(),
  resize: vi.fn(),
  dispose: vi.fn(),
}));
vi.mock("echarts/core", () => ({ init: vi.fn(() => chart), use: vi.fn() }));

afterEach(() => {
  vi.clearAllMocks();
  vi.unstubAllGlobals();
});

it("renders persisted counts, respects reduced motion and disposes resources on update", () => {
  let resize!: ResizeObserverCallback;
  const observe = vi.fn();
  const disconnect = vi.fn();
  vi.stubGlobal(
    "ResizeObserver",
    class {
      constructor(callback: ResizeObserverCallback) {
        resize = callback;
      }
      observe = observe;
      disconnect = disconnect;
    },
  );
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  const view = render(<Trend points={[{ day: "2026-12-01", count: 2 }]} />);
  const element = view.container.firstElementChild!;
  expect(element).toHaveAttribute("aria-hidden", "true");
  expect(observe).toHaveBeenCalledWith(element);
  expect(chart.setOption).toHaveBeenCalledWith(
    expect.objectContaining({
      animation: false,
      series: [expect.objectContaining({ data: [2] })],
    }),
  );
  resize([], {} as ResizeObserver);
  expect(chart.resize).toHaveBeenCalledTimes(1);
  view.rerender(<Trend points={[{ day: "2026-12-01", count: 4 }]} />);
  expect(chart.setOption).toHaveBeenLastCalledWith(
    expect.objectContaining({
      series: [expect.objectContaining({ data: [4] })],
    }),
  );
  expect(chart.dispose).toHaveBeenCalledTimes(1);
  view.unmount();
  expect(chart.dispose).toHaveBeenCalledTimes(2);
  expect(disconnect).toHaveBeenCalledTimes(2);
});
