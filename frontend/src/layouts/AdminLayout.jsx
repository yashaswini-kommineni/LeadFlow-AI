import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  Bell,
  LayoutDashboard,
  LogOut,
  MailCheck,
  ShieldCheck,
  Users,
} from "lucide-react";
import { clearStoredAdminToken } from "../api/leadsApi";

export function AdminLayout() {
  const navigate = useNavigate();

  function handleLogout() {
    clearStoredAdminToken();
    navigate("/admin/login", { replace: true });
  }

  return (
    <div className="admin-shell">
      <aside className="admin-sidebar">
        <div>
          <NavLink to="/admin" className="sidebar-brand">
            <ShieldCheck size={20} color="#818cf8" />
            <span>LeadFlow Admin</span>
          </NavLink>

          <nav className="sidebar-nav" aria-label="Admin Navigation">
            <NavLink to="/admin" end className={({ isActive }) => `sidebar-link ${isActive ? "active" : ""}`}>
              <LayoutDashboard size={16} />
              Overview
            </NavLink>
            <NavLink to="/admin/leads" className={({ isActive }) => `sidebar-link ${isActive ? "active" : ""}`}>
              <Users size={16} />
              Lead Management
            </NavLink>
            <NavLink to="/admin/emails" className={({ isActive }) => `sidebar-link ${isActive ? "active" : ""}`}>
              <MailCheck size={16} />
              Email Approval
            </NavLink>
            <NavLink to="/admin/follow-ups" className={({ isActive }) => `sidebar-link ${isActive ? "active" : ""}`}>
              <Bell size={16} />
              Follow-Ups
            </NavLink>
            <NavLink to="/admin/system" className={({ isActive }) => `sidebar-link ${isActive ? "active" : ""}`}>
              <Activity size={16} />
              System Monitoring
            </NavLink>
          </nav>
        </div>

        <button className="btn btn-dark" onClick={handleLogout} style={{ marginTop: "1rem" }}>
          <LogOut size={15} />
          Logout
        </button>
      </aside>

      <main className="admin-main">
        <Outlet />
      </main>
    </div>
  );
}
