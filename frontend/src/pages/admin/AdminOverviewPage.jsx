import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { fetchAdminStats } from "../../api/leadsApi";
import { StatusBadge } from "../../components/StatusBadge";

function DistributionBars({ title, counts }) {
  const entries = Object.entries(counts || {});
  const maxVal = Math.max(1, ...entries.map(([, v]) => v));
  return (
    <div className="card">
      <h3 style={{ marginTop: 0, fontSize: "1rem" }}>{title}</h3>
      {entries.length === 0 ? (
        <p style={{ color: "var(--muted)", fontSize: "0.88rem" }}>No records yet.</p>
      ) : (
        entries.map(([label, value]) => (
          <div key={label} className="bar-row">
            <div className="bar-meta">
              <span>{label}</span>
              <strong>{value}</strong>
            </div>
            <div className="bar-track">
              <div className="bar-fill" style={{ width: `${(value / maxVal) * 100}%` }} />
            </div>
          </div>
        ))
      )}
    </div>
  );
}

export function AdminOverviewPage() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadStats() {
    setLoading(true);
    setError("");
    try {
      const data = await fetchAdminStats();
      setStats(data);
    } catch (err) {
      setError(err.message || "Unable to load overview statistics.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadStats();
  }, []);

  if (loading && !stats) return <p>Loading business overview...</p>;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Business Overview</h1>
          <p className="page-subtitle">Real-time database metrics across all submitted leads.</p>
        </div>
        <button className="btn" onClick={loadStats} disabled={loading}>
          <RefreshCw size={15} />
          Refresh
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {stats && (
        <>
          <div className="kpi-grid">
            <div className="card"><div className="kpi-label">Total Leads</div><div className="kpi-value">{stats.total_leads}</div></div>
            <div className="card"><div className="kpi-label">High / Med / Low</div><div className="kpi-value">{stats.priority_counts.High} / {stats.priority_counts.Medium} / {stats.priority_counts.Low}</div></div>
            <div className="card"><div className="kpi-label">Email Drafts</div><div className="kpi-value">{stats.email_status_counts.DRAFT || 0}</div></div>
            <div className="card"><div className="kpi-label">SMTP Accepted</div><div className="kpi-value">{stats.email_status_counts.SENT || 0}</div></div>
            <div className="card"><div className="kpi-label">Failed Emails</div><div className="kpi-value">{stats.email_status_counts.FAILED || 0}</div></div>
            <div className="card"><div className="kpi-label">Manual Review</div><div className="kpi-value">{stats.processing_status_counts.MANUAL_REVIEW || 0}</div></div>
            <div className="card">
              <div className="kpi-label">Follow-Ups Due</div>
              <div className="kpi-value">{stats.follow_ups_due}</div>
              <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>
                {stats.follow_ups_upcoming || 0} upcoming
              </div>
            </div>
          </div>

          <div className="charts-grid">
            <DistributionBars title="Priority Distribution" counts={stats.priority_counts} />
            <DistributionBars title="Service Distribution" counts={stats.service_counts} />
          </div>

          <div className="card table-wrap">
            <h3 style={{ marginTop: 0, fontSize: "1rem" }}>Recent Enquiries</h3>
            {stats.recent_leads.length === 0 ? (
              <p style={{ color: "var(--muted)" }}>No leads submitted yet.</p>
            ) : (
              <table>
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Customer</th>
                    <th>Service</th>
                    <th>Priority</th>
                    <th>AI Status</th>
                    <th>Email Status</th>
                  </tr>
                </thead>
                <tbody>
                  {stats.recent_leads.map((lead) => (
                    <tr key={lead.id}>
                      <td>#{lead.id}</td>
                      <td>
                        <strong>{lead.customer_name}</strong>
                        <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{lead.company_name}</div>
                      </td>
                      <td>{lead.requested_service || lead.service_required}</td>
                      <td><StatusBadge value={lead.priority} /></td>
                      <td><StatusBadge value={lead.processing_status} /></td>
                      <td><StatusBadge value={lead.email_status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </>
      )}
    </div>
  );
}
