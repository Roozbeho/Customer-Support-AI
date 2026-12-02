import { beforeEach, expect, it } from "vitest";
import {
  rememberReturnRoute,
  safeReturnRoute,
  takeReturnRoute,
} from "./returnRoute";

beforeEach(() => sessionStorage.clear());

it.each([
  "//offsite.invalid/profile",
  "/\\offsite.invalid/",
  "https://offsite.invalid/",
  "/api/v1/users/me",
  "/profile/../../auth/callback",
])("rejects %s", (path) => {
  expect(safeReturnRoute(path)).toBe("/");
});

it("restores a permitted deep link once", () => {
  rememberReturnRoute("/calls/8000?view=history#stages");
  expect(takeReturnRoute()).toBe("/calls/8000?view=history#stages");
  expect(takeReturnRoute()).toBe("/");
});
