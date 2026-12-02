import { expect, it } from "vitest";
import { permissions } from "./permissions";

it.each([
  ["super_admin", "/", true, true],
  ["support_manager", "/", true, true],
  ["ai_reviewer", "/reviews", false, false],
  ["auditor", "/calls", true, true],
  ["department_manager", "/department", false, false],
  ["department_employee", "/department", false, false],
  ["ml_engineer", "/profile", false, false],
  ["unknown", "/profile", false, false],
] as const)(
  "maps %s grants to the expected landing and restricted views",
  (role, home, calls, administration) => {
    expect(
      permissions({
        id: "synthetic",
        roles: [role],
        departments: [],
        sources: [],
      }),
    ).toMatchObject({ home, calls, administration });
  },
);

it("retains both assigned-review and department routes for a combined account", () => {
  expect(
    permissions({
      id: "synthetic",
      roles: ["ai_reviewer", "department_employee"],
      departments: ["sales"],
      sources: [],
    }),
  ).toEqual({
    admin: false,
    manager: false,
    department: true,
    auditor: false,
    reviewer: true,
    calls: false,
    complaints: true,
    reviews: true,
    tickets: true,
    overview: true,
    administration: false,
    home: "/reviews",
  });
});

it("limits integration-service or unassigned accounts to the profile", () => {
  for (const roles of [[], ["integration_service"]]) {
    expect(
      permissions({ id: "synthetic", roles, departments: [], sources: [] }),
    ).toMatchObject({
      home: "/profile",
      calls: false,
      complaints: false,
      reviews: false,
      tickets: false,
      overview: false,
      administration: false,
    });
  }
});
