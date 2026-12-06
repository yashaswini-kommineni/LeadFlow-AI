import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import {
  fetchAdminInterrupted,
  fetchAdminLeads,
  fetchAdminStats,
  fetchHealth,
} from "../../api/leadsApi";
import { StatusBadge } from "../../components/StatusBadge";

export function AdminSystemPage() {
  const [healthy, setHealthy] = useState(null);
  const [stats, setStats] = useState(null);
  const [interrupted, setInterrupted] = useState([]);
  const [errorLeads, setErrorLeads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadSystem() {
    setLoading(true);
    setError("");
    try {
      const [h, s, intr, allLeads] = await Promise.all([
        fetchHealth().then(() => true).catch(() => false),
        fetchAdminStats(),
        fetchAdminInterrupted(10),
        fetchAdminLeads({ limit: 50 }),
      ]);
      setHealthy(h);
      setStats(s);
      setInterrupted(intr);
      setErrorLeads(
        (allLeads.items || []).filter(
          (l) => l.processing_error || l.email_error || l.retry_count > 0
        )
      );
    } catch (err) {
      setError(err.message || "Failed to load system status.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadSystem();
  }, []);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">System Monitoring &amp; Recovery</h1>
          <p className="page-subtitle">Backend health, SMTP readiness, interrupted workflows, and sanitized errors.</p>
        </div>
        <button className="btn" onClick={loadSystem} disabled={loading}>
          <RefreshCw size={15} /> Refresh
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="kpi-grid">
        <div className="card">
          <div className="kpi-label">Backend API</div>
          <div className="kpi-value" style={{ fontSize: "1.2rem" }}>
            {healthy === null ? "Checking..." : healthy ? "Healthy (Online)" : "Offline"}
          </div>
        </div>
        <div className="card">
          <div className="kpi-label">Email Mode</div>
          <div className="kpi-value" style={{ fontSize: "1.2rem" }}>{stats?.email_mode || "—"}</div>
        </div>
        <div className="card">
          <div className="kpi-label">SMTP Configured</div>
          <div className="kpi-value" style={{ fontSize: "1.2rem" }}>
            {stats ? (stats.smtp_configured ? "Yes" : "No (Draft Safe)") : "—"}
          </div>
        </div>
        <div className="card">
          <div className="kpi-label">Interrupted Leads (&gt;10m)</div>
          <div className="kpi-value">{interrupted.length}</div>
        </div>
      </div>

      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <h3 style={{ marginTop: 0, fontSize: "1rem" }}>Manual Reconciliation Instructions</h3>
        <ul style={{ fontSize: "0.88rem", marginBottom: 0 }}>
          <li>Leads stuck in <code>PENDING</code> or <code>ANALYZING</code> after a crash can be inspected below and retried safely from Lead Management.</li>
          <li>Leads stuck in <code>SENDING</code> have an <strong>uncertain</strong> SMTP outcome. Verify your mail relay sent-items log before taking manual action; never auto-resend blindly.</li>
        </ul>
      </div>

      <div className="card table-wrap" style={{ marginBottom: "1.25rem" }}>
        <h3 style={{ marginTop: 0, fontSize: "1rem" }}>Interrupted / Stale Leads ({interrupted.length})</h3>
        {interrupted.length === 0 ? (
          <p style={{ color: "var(--muted)" }}>No stale interrupted leads detected.</p>
        ) : (
          <table>
            <thead>
              <tr><th>ID</th><th>Customer</th><th>AI Status</th><th>Email Status</th><th>Last Updated</th></tr>
            </thead>
            <tbody>
              {interrupted.map((l) => (
                <tr key={l.id}>
                  <td>#{l.id}</td>
                  <td>{l.customer_name}</td>
                  <td><StatusBadge value={l.processing_status} /></td>
                  <td><StatusBadge value={l.email_status} /></td>
                  <td>{new Date(l.updated_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card table-wrap">
        <h3 style={{ marginTop: 0, fontSize: "1rem" }}>Sanitized Processing Errors &amp; Retries ({errorLeads.length})</h3>
        {errorLeads.length === 0 ? (
          <p style={{ color: "var(--muted)" }}>No processing errors or retries recorded.</p>
        ) : (
          <table>
            <thead>
              <tr><th>ID</th><th>Customer</th><th>Retries</th><th>AI Error</th><th>Email Error</th></tr>
            </thead>
            <tbody>
              {errorLeads.map((l) => (
                <tr key={l.id}>
                  <td>#{l.id}</td>
                  <td>{l.customer_name}</td>
                  <td>{l.retry_count}</td>
                  <td>{l.processing_error || "—"}</td>
                  <td>{l.email_error || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
