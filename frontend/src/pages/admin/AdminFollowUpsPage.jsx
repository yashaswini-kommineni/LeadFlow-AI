import { useEffect, useState } from "react";
import { CheckCircle2, RefreshCw } from "lucide-react";
import { fetchAdminFollowUps, updateAdminFollowUp } from "../../api/leadsApi";
import { StatusBadge } from "../../components/StatusBadge";

export function AdminFollowUpsPage() {
  const [leads, setLeads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try {
      setLeads(await fetchAdminFollowUps());
    } catch (err) {
      setError(err.message || "Failed to load follow-up reminders.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleResolve(leadId) {
    setError("");
    try {
      await updateAdminFollowUp(leadId, false);
      await load();
    } catch (err) {
      setError(err.message || "Unable to resolve reminder.");
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Follow-Up Reminders</h1>
          <p className="page-subtitle">
            Non-spam leads awaiting review, draft approval, or retry. (Note: Does not automatically detect external customer email replies.)
          </p>
        </div>
        <button className="btn" onClick={load} disabled={loading}>
          <RefreshCw size={15} /> Refresh
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="card table-wrap">
        {loading ? (
          <p>Loading follow-up reminders...</p>
        ) : leads.length === 0 ? (
          <p style={{ color: "var(--muted)" }}>No pending follow-up reminders.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Customer</th>
                <th>Priority</th>
                <th>Email Status</th>
                <th>Reminder State</th>
                <th>Reminder Due (UTC/Local)</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {leads.map((lead) => {
                const isOverdue = !lead.follow_up_due_at || new Date(lead.follow_up_due_at) <= new Date();
                return (
                <tr key={lead.id}>
                  <td>#{lead.id}</td>
                  <td>
                    <strong>{lead.customer_name}</strong>
                    <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{lead.company_name}</div>
                  </td>
                  <td><StatusBadge value={lead.priority} /></td>
                  <td><StatusBadge value={lead.email_status} /></td>
                  <td>
                    <span className={`badge ${isOverdue ? "badge-danger" : "badge-info"}`}>
                      {isOverdue ? "Overdue" : "Upcoming"}
                    </span>
                  </td>
                  <td>
                    {lead.follow_up_due_at
                      ? new Date(lead.follow_up_due_at).toLocaleString()
                      : "Due immediately"}
                  </td>
                  <td>
                    <button className="btn btn-success" onClick={() => handleResolve(lead.id)}>
                      <CheckCircle2 size={15} /> Mark Resolved
                    </button>
                  </td>
                </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
