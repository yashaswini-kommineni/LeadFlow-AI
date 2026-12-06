import { useEffect, useState } from "react";
import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import { Bell, LayoutDashboard, PlusCircle, Sparkles } from "lucide-react";
import { fetchHealth } from "./api/leadsApi";
import { DashboardPage } from "./pages/DashboardPage";
import { FollowUpsPage } from "./pages/FollowUpsPage";
import { SubmitLeadPage } from "./pages/SubmitLeadPage";

export function App() {
  const [healthy, setHealthy] = useState(null);

  useEffect(() => {
    fetchHealth()
      .then(() => setHealthy(true))
      .catch(() => setHealthy(false));
  }, []);

  return (
    <BrowserRouter>
      <div className="app-shell">
        <header className="topbar">
          <NavLink to="/" className="brand">
            <Sparkles size={20} className="brand-icon" />
            <span>LeadFlow AI</span>
          </NavLink>

          <nav className="nav-links">
            <NavLink to="/" end className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
              <LayoutDashboard size={16} />
              Dashboard
            </NavLink>
            <NavLink to="/submit" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
              <PlusCircle size={16} />
              Submit Lead
            </NavLink>
            <NavLink to="/follow-ups" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
              <Bell size={16} />
              Follow-Ups
            </NavLink>
          </nav>

          <span className={`health-pill ${healthy === false ? "offline" : "online"}`}>
            {healthy === null ? "Checking API..." : healthy ? "API Online" : "API Offline"}
          </span>
        </header>

        <main className="main-content">
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/submit" element={<SubmitLeadPage />} />
            <Route path="/follow-ups" element={<FollowUpsPage />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}

export default App;
