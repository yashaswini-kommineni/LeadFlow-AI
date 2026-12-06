import { useEffect, useState } from "react";
import { CheckCircle2, RefreshCw } from "lucide-react";
import { fetchFollowUps, updateFollowUp } from "../api/leadsApi";
import { StatusBadge } from "../components/StatusBadge";

export function FollowUpsPage() {
  const [leads, setLeads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try {
      const items = await fetchFollowUps();
      setLeads(items);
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
    try {
      await updateFollowUp(leadId, false);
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
            Leads awaiting human review, draft approval, or retry after a failed delivery.
          </p>
        </div>
        <button className="btn" onClick={load} disabled={loading}>
          <RefreshCw size={15} />
          Refresh
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="card table-wrap">
        {loading ? (
          <p>Loading follow-up reminders...</p>
        ) : leads.length === 0 ? (
          <p style={{ color: "var(--muted)" }}>All caught up — no pending follow-up reminders.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Customer</th>
                <th>Priority</th>
                <th>AI Status</th>
                <th>Email Status</th>
                <th>Summary</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {leads.map((lead) => (
                <tr key={lead.id}>
                  <td>#{lead.id}</td>
                  <td>
                    <strong>{lead.customer_name}</strong>
                    <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{lead.company_name}</div>
                  </td>
                  <td><StatusBadge value={lead.priority} /></td>
                  <td><StatusBadge value={lead.processing_status} /></td>
                  <td><StatusBadge value={lead.email_status} /></td>
                  <td style={{ maxWidth: "320px" }}>{lead.summary || lead.enquiry_description}</td>
                  <td>
                    <button className="btn btn-success" onClick={() => handleResolve(lead.id)}>
                      <CheckCircle2 size={15} />
                      Mark Resolved
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
