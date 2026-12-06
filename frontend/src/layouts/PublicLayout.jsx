import { NavLink, Outlet } from "react-router-dom";
import { Sparkles } from "lucide-react";

export function PublicLayout() {
  return (
    <div className="public-shell">
      <header className="public-nav">
        <NavLink to="/" className="brand">
          <Sparkles size={20} className="brand-accent" />
          <span>NovaTech Services</span>
        </NavLink>

        <nav className="public-links" aria-label="Public Navigation">
          <NavLink to="/" end className={({ isActive }) => `pub-link ${isActive ? "active" : ""}`}>
            Home
          </NavLink>
          <NavLink to="/services" className={({ isActive }) => `pub-link ${isActive ? "active" : ""}`}>
            Services
          </NavLink>
          <NavLink to="/contact" className={({ isActive }) => `pub-link ${isActive ? "active" : ""}`}>
            Contact Us
          </NavLink>
        </nav>
      </header>

      <main className="public-main">
        <Outlet />
      </main>

      <footer className="public-footer">
        <div>
          <strong>NovaTech Services</strong> — Custom Software, Cloud, Data & AI Engineering
        </div>
        <div>sales@novatech.example.com &bull; Business Enquiries Welcome</div>
      </footer>
    </div>
  );
}
