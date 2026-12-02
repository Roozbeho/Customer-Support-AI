import { CustomerServiceOutlined } from "@ant-design/icons";
import { Button, Result, Spin } from "antd";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useIdentity, useSession } from "./SessionContext";

export function AccessGate() {
  const identity = useIdentity();
  const session = useSession();
  const { pathname, search, hash } = useLocation();

  if (identity.kind === "active") {
    return pathname === "/auth/callback" || pathname === "/signed-out" ? (
      <Navigate replace to={identity.returnTo} />
    ) : (
      <Outlet key={identity.scope} />
    );
  }

  return (
    <main className="session-screen">
      <section className="session-card" aria-label="فضای کار پشتیبانی">
        <div className="session-brand">
          <span className="brand-icon">
            <CustomerServiceOutlined aria-hidden="true" />
          </span>
          <span>میز پشتیبانی</span>
        </div>
        {identity.kind === "loading" && (
          <div className="session-status" role="status">
            <Spin /> بررسی نشست کاربری
          </div>
        )}
        {identity.kind === "anonymous" && (
          <>
            <h1>
              {pathname === "/signed-out"
                ? "از حساب خارج شدید"
                : "ورود به فضای کار"}
            </h1>
            <p>با حساب سازمانی خود وارد شوید.</p>
            <Button
              type="primary"
              size="large"
              block
              onClick={() =>
                void session.login(
                  pathname === "/auth/callback"
                    ? identity.returnTo
                    : pathname + search + hash,
                )
              }
            >
              ورود با حساب سازمانی
            </Button>
          </>
        )}
        {identity.kind === "denied" && (
          <Result
            status="403"
            title="دسترسی به فضای کار مجاز نیست"
            extra={
              <Button onClick={() => void session.logout()}>
                خروج از حساب
              </Button>
            }
          />
        )}
        {identity.kind === "unavailable" && (
          <Result
            status="error"
            title="ورود موقتاً در دسترس نیست"
            extra={
              <Button onClick={() => location.reload()}>تلاش دوباره</Button>
            }
          />
        )}
      </section>
    </main>
  );
}
