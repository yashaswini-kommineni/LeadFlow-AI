import { Navigate } from "react-router-dom";
import { getStoredAdminToken } from "../api/leadsApi";

export function RequireAdmin({ children }) {
  const token = getStoredAdminToken();
  if (!token) {
    return <Navigate to="/admin/login" replace />;
  }
  return children;
}
