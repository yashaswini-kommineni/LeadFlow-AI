import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Lock } from "lucide-react";
import { setStoredAdminToken, verifyAdminToken } from "../../api/leadsApi";

export function AdminLoginPage() {
  const navigate = useNavigate();
  const [token, setToken] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await verifyAdminToken(token.trim());
      setStoredAdminToken(token.trim());
      navigate("/admin", { replace: true });
    } catch (err) {
      setError(err.message || "Authentication failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", padding: "1.5rem", background: "#0f172a" }}>
      <form className="card form-stack" style={{ width: "100%", maxWidth: "420px" }} onSubmit={handleSubmit}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <Lock size={20} color="#4f46e5" />
          <h2 style={{ margin: 0 }}>LeadFlow AI — Operator Login</h2>
        </div>
        <p style={{ margin: 0, color: "var(--muted)", fontSize: "0.88rem" }}>
          Enter the local operator token configured in the backend <code>.env</code> file (<code>ADMIN_TOKEN</code>).
        </p>

        {error && <div className="alert alert-error" style={{ marginBottom: 0 }}>{error}</div>}

        <div>
          <label className="field-label" htmlFor="admin_token">Operator Token</label>
          <input
            id="admin_token"
            type="password"
            className="input"
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="Enter operator token"
            required
          />
        </div>

        <button type="submit" className="btn btn-primary" disabled={loading}>
          {loading ? "Verifying..." : "Sign In to Admin Workspace"}
        </button>
      </form>
    </div>
  );
}
