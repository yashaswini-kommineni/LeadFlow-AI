import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { RequireAdmin } from "./components/RequireAdmin";
import { AdminLayout } from "./layouts/AdminLayout";
import { PublicLayout } from "./layouts/PublicLayout";
import { AdminEmailsPage } from "./pages/admin/AdminEmailsPage";
import { AdminFollowUpsPage } from "./pages/admin/AdminFollowUpsPage";
import { AdminLeadsPage } from "./pages/admin/AdminLeadsPage";
import { AdminLoginPage } from "./pages/admin/AdminLoginPage";
import { AdminOverviewPage } from "./pages/admin/AdminOverviewPage";
import { AdminSystemPage } from "./pages/admin/AdminSystemPage";
import { ContactPage } from "./pages/public/ContactPage";
import { HomePage } from "./pages/public/HomePage";
import { ServicesPage } from "./pages/public/ServicesPage";

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        {/* Public Customer Website */}
        <Route element={<PublicLayout />}>
          <Route path="/" element={<HomePage />} />
          <Route path="/services" element={<ServicesPage />} />
          <Route path="/contact" element={<ContactPage />} />
        </Route>

        {/* Operator Authentication */}
        <Route path="/admin/login" element={<AdminLoginPage />} />

        {/* Protected Employee Workspace */}
        <Route
          path="/admin"
          element={
            <RequireAdmin>
              <AdminLayout />
            </RequireAdmin>
          }
        >
          <Route index element={<AdminOverviewPage />} />
          <Route path="leads" element={<AdminLeadsPage />} />
          <Route path="emails" element={<AdminEmailsPage />} />
          <Route path="follow-ups" element={<AdminFollowUpsPage />} />
          <Route path="system" element={<AdminSystemPage />} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
