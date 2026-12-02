import { expect, it } from "vitest";
import {
  defaultDateRange,
  nextDay,
  statusLabel,
  tehranInstant,
} from "./display";

it("uses the current date in Tehran for the inclusive 30-day window", () => {
  expect(defaultDateRange(new Date("2026-03-09T20:30:00Z"))).toEqual({
    date_from: "2026-02-09",
    date_to: "2026-03-10",
  });
});

it("converts inclusive Gregorian dates into a half-open Tehran window", () => {
  expect(tehranInstant("2026-03-10")).toBe("2026-03-09T20:30:00.000Z");
  expect(tehranInstant(nextDay("2026-03-10"))).toBe("2026-03-10T20:30:00.000Z");
  expect(() => nextDay("2026-02-30")).toThrow();
  expect(() => tehranInstant("2026-03-10", "25:00")).toThrow();
});

it("handles an unrecognized job state", () => {
  expect(statusLabel("future-state")).toBe("وضعیت نامشخص");
});
