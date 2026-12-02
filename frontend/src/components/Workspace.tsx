import {
  AppstoreOutlined,
  CustomerServiceOutlined,
  MenuOutlined,
} from "@ant-design/icons";
import {
  AudioOutlined,
  AuditOutlined,
  FileTextOutlined,
  SettingOutlined,
  TagsOutlined,
  BarChartOutlined,
  InboxOutlined,
  UserOutlined,
} from "@ant-design/icons";
import { Button, Drawer } from "antd";
import { useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";

import { useAccess } from "../auth/SessionContext";
import { permissions } from "../auth/permissions";

function Navigation() {
  const { access } = useAccess();
  const grants = permissions(access);
  return (
    <nav aria-label="ناوبری اصلی">
      {grants.manager && (
        <NavLink className="nav-item" to="/" end>
          <AppstoreOutlined aria-hidden="true" />
          <span>نمای کلی</span>
        </NavLink>
      )}
      {grants.calls && (
        <NavLink className="nav-item" to="/calls">
          <AudioOutlined aria-hidden="true" />
          <span>تماس‌ها</span>
        </NavLink>
      )}
      {grants.department && (
        <NavLink className="nav-item" to="/department">
          <InboxOutlined aria-hidden="true" />
          <span>صف واحد</span>
        </NavLink>
      )}
      {grants.overview && (
        <NavLink className="nav-item" to="/analytics">
          <BarChartOutlined aria-hidden="true" />
          <span>آمار و روندها</span>
        </NavLink>
      )}
      {grants.complaints && (
        <NavLink className="nav-item" to="/complaints">
          <FileTextOutlined aria-hidden="true" />
          <span>شکایت‌ها</span>
        </NavLink>
      )}
      {grants.reviews && (
        <NavLink className="nav-item" to="/reviews">
          <AuditOutlined aria-hidden="true" />
          <span>بازبینی</span>
        </NavLink>
      )}
      {grants.tickets && (
        <NavLink className="nav-item" to="/tickets">
          <TagsOutlined aria-hidden="true" />
          <span>تیکت‌ها</span>
        </NavLink>
      )}
      {grants.administration && (
        <NavLink className="nav-item" to="/admin">
          <SettingOutlined aria-hidden="true" />
          <span>مدیریت</span>
        </NavLink>
      )}
    </nav>
  );
}

export function Workspace() {
  const location = useLocation();
  const [menuLocation, setMenuLocation] = useState<string>();
  const menuOpen = menuLocation === location.key;
  return (
    <div className="workspace">
      <a className="skip-link" href="#main-content">
        رفتن به محتوای اصلی
      </a>
      <aside className="workspace-rail">
        <Link className="workspace-brand" to="/">
          <span className="brand-icon">
            <CustomerServiceOutlined aria-hidden="true" />
          </span>
          <span>میز پشتیبانی</span>
        </Link>
        <Navigation />
      </aside>
      <header className="workspace-header">
        <Button
          className="mobile-nav-trigger"
          aria-label="باز کردن ناوبری اصلی"
          aria-expanded={menuOpen}
          icon={<MenuOutlined aria-hidden="true" />}
          onClick={() => setMenuLocation(location.key)}
        />
        <Link className="header-brand" to="/">
          میز پشتیبانی
        </Link>
        <Link className="header-account" to="/profile">
          <UserOutlined aria-hidden="true" /> حساب کاربری
        </Link>
      </header>
      <Drawer
        title="میز پشتیبانی"
        placement="right"
        size="min(300px, 100vw)"
        open={menuOpen}
        onClose={() => setMenuLocation(undefined)}
      >
        <Navigation />
      </Drawer>
      <main className="workspace-content" id="main-content" tabIndex={-1}>
        <Outlet />
      </main>
    </div>
  );
}
