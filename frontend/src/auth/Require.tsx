import { Result } from "antd";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { permissions } from "./permissions";
import { useAccess } from "./SessionContext";

type Capability = Exclude<keyof ReturnType<typeof permissions>, "home">;

export function Require({
  capability,
  children,
}: {
  capability: Capability;
  children: ReactNode;
}) {
  const { access } = useAccess();
  if (permissions(access)[capability]) return children;
  return (
    <Result
      status="403"
      title="دسترسی به این صفحه مجاز نیست"
      extra={<Link to="/">بازگشت به خانه</Link>}
    />
  );
}
