import { App as AntApp, ConfigProvider, Result } from "antd";
import faIR from "antd/locale/fa_IR";
import { lazy, Suspense } from "react";
import { Link, Navigate, Route, Routes } from "react-router-dom";
import { Workspace } from "../components/Workspace";
import { RouteErrorBoundary } from "./RouteErrorBoundary";
import { Require } from "../auth/Require";
import { AccessGate } from "../auth/AccessGate";
import { useAccess } from "../auth/SessionContext";
import { permissions } from "../auth/permissions";

const Dashboard = lazy(() => import("../features/dashboard/Dashboard"));
const Upload = lazy(() => import("../features/calls/Upload"));
const CallDetail = lazy(() => import("../features/calls/CallDetail"));
const Calls = lazy(() => import("../features/calls/Calls"));
const Complaints = lazy(() => import("../features/complaints/Complaints"));
const ComplaintDetail = lazy(
  () => import("../features/complaints/ComplaintDetail"),
);
const Reviews = lazy(() => import("../features/reviews/Reviews"));
const ReviewDetail = lazy(() => import("../features/reviews/ReviewDetail"));
const Tickets = lazy(() => import("../features/tickets/Tickets"));
const TicketDetail = lazy(() => import("../features/tickets/TicketDetail"));
const Admin = lazy(() => import("../features/admin/Admin"));
const Profile = lazy(() => import("../routes/Profile"));

function Landing() {
  const { access } = useAccess();
  const { home } = permissions(access);
  return home === "/" ? <Dashboard /> : <Navigate replace to={home} />;
}

export function App() {
  return (
    <ConfigProvider
      direction="rtl"
      virtual={false}
      locale={faIR}
      theme={{
        token: {
          colorPrimary: "#005c70",
          colorText: "#15263a",
          colorTextPlaceholder: "#586c82",
          colorTextSecondary: "#435873",
          colorLink: "#005c70",
          colorError: "#a71919",
          colorBgLayout: "#f5f7fa",
          colorBorder: "#c5d0dc",
          borderRadius: 8,
          fontFamily:
            "Vazirmatn, 'Noto Sans Arabic', Tahoma, system-ui, sans-serif",
          controlHeight: 40,
        },
        components: { Descriptions: { labelColor: "#435873" } },
      }}
    >
      <AntApp>
        <RouteErrorBoundary>
          <Suspense fallback={<div role="status">در حال بارگیری</div>}>
            <Routes>
              <Route element={<AccessGate />}>
                <Route element={<Workspace />}>
                  <Route index element={<Landing />} />
                  <Route path="profile" element={<Profile />} />
                  <Route
                    path="calls"
                    element={
                      <Require capability="calls">
                        <Calls />
                      </Require>
                    }
                  />
                  <Route
                    path="calls/new"
                    element={
                      <Require capability="manager">
                        <Upload />
                      </Require>
                    }
                  />
                  <Route
                    path="calls/:id"
                    element={
                      <Require capability="manager">
                        <CallDetail />
                      </Require>
                    }
                  />
                  <Route
                    path="complaints"
                    element={
                      <Require capability="complaints">
                        <Complaints />
                      </Require>
                    }
                  />
                  <Route
                    path="complaints/:id"
                    element={
                      <Require capability="complaints">
                        <ComplaintDetail />
                      </Require>
                    }
                  />
                  <Route
                    path="reviews"
                    element={
                      <Require capability="reviews">
                        <Reviews />
                      </Require>
                    }
                  />
                  <Route
                    path="reviews/:id"
                    element={
                      <Require capability="reviews">
                        <ReviewDetail />
                      </Require>
                    }
                  />
                  <Route
                    path="tickets"
                    element={
                      <Require capability="tickets">
                        <Tickets />
                      </Require>
                    }
                  />
                  <Route
                    path="tickets/:id"
                    element={
                      <Require capability="tickets">
                        <TicketDetail />
                      </Require>
                    }
                  />
                  <Route
                    path="admin"
                    element={
                      <Require capability="administration">
                        <Admin />
                      </Require>
                    }
                  />
                  <Route
                    path="department"
                    element={
                      <Require capability="department">
                        <Dashboard mode="department" />
                      </Require>
                    }
                  />
                  <Route
                    path="analytics"
                    element={
                      <Require capability="overview">
                        <Dashboard mode="analysis" />
                      </Require>
                    }
                  />
                  <Route
                    path="*"
                    element={
                      <Result
                        status="404"
                        title="صفحه پیدا نشد"
                        extra={<Link to="/">بازگشت به خانه</Link>}
                      />
                    }
                  />
                </Route>
              </Route>
            </Routes>
          </Suspense>
        </RouteErrorBoundary>
      </AntApp>
    </ConfigProvider>
  );
}
