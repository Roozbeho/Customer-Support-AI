import type { UserAccess } from "./session";

export function permissions(access: UserAccess) {
  const roles = new Set(access.roles);
  const admin = roles.has("super_admin");
  const manager = admin || roles.has("support_manager");
  const department =
    roles.has("department_manager") || roles.has("department_employee");
  const auditor = roles.has("auditor");
  const reviewer = roles.has("ai_reviewer");
  return {
    admin,
    manager,
    department,
    auditor,
    reviewer,
    calls: manager || auditor,
    complaints: manager || reviewer || department,
    reviews: manager || reviewer,
    tickets: manager || department,
    overview: manager || department,
    administration: manager || auditor,
    home: manager
      ? "/"
      : reviewer
        ? "/reviews"
        : department
          ? "/department"
          : auditor
            ? "/calls"
            : "/profile",
  };
}
