import { Alert, Button, Empty, Skeleton } from "antd";
import { useEffect, useRef } from "react";
import type { ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { ApiFailure, describeFailure } from "../api/client";

export function PageHeader({
  title,
  parent,
  actions,
}: {
  title: string;
  parent?: { to: string; label: string };
  actions?: ReactNode;
}) {
  const { pathname } = useLocation();
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    document.title = `${title} | میز پشتیبانی`;
    heading.current?.focus({ preventScroll: true });
  }, [pathname, title]);
  return (
    <div className="page-heading">
      <div>
        {parent && (
          <nav aria-label="مسیر صفحه">
            <Link to={parent.to}>{parent.label}</Link>
          </nav>
        )}
        <h1 ref={heading} tabIndex={-1}>
          {title}
        </h1>
      </div>
      {actions}
    </div>
  );
}

export function QueryState<T>({
  data,
  error,
  isPending,
  refetch,
  children,
  empty,
}: {
  data: T | undefined;
  error: unknown;
  isPending: boolean;
  refetch: () => unknown;
  children: (data: T) => ReactNode;
  empty?: boolean;
}) {
  if (error) {
    return (
      <Alert
        showIcon
        type="error"
        title={describeFailure(error)}
        description={
          error instanceof ApiFailure && error.reference ? (
            <bdi dir="ltr">{error.reference}</bdi>
          ) : undefined
        }
        action={<Button onClick={() => refetch()}>تلاش دوباره</Button>}
      />
    );
  }
  if (isPending)
    return (
      <div role="status" aria-label="در حال بارگیری">
        <Skeleton active />
      </div>
    );
  if (data === undefined || empty)
    return <Empty description="موردی پیدا نشد" />;
  return children(data);
}
