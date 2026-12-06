import { useEffect, useState } from "react";
import { CheckCircle2, RefreshCw, Save, Send } from "lucide-react";
import {
  approveAdminEmail,
  fetchAdminEmailAttempts,
  fetchAdminLeads,
  fetchAdminStats,
} from "../../api/leadsApi";
import { StatusBadge } from "../../components/StatusBadge";

export function AdminEmailsPage() {
  const [leads, setLeads] = useState([]);
  const [smtpConfigured, setSmtpConfigured] = useState(false);
  const [selected, setSelected] = useState(null);
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [attempts, setAttempts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");

  async function loadData() {
    setLoading(true);
    setError("");
    try {
      const [listData, statsData] = await Promise.all([
        fetchAdminLeads({ limit: 50, sort_by: "id", sort_order: "desc" }),
        fetchAdminStats(),
      ]);
      setLeads(listData.items || []);
      setSmtpConfigured(Boolean(statsData.smtp_configured));
    } catch (err) {
      setError(err.message || "Failed to load email approval queue.");
    } finally {
      setLoading(false);
    }
  }

  async function selectLead(lead) {
    setSelected(lead);
    setSubject(lead.email_subject || "");
    setBody(lead.email_body || "");
    setMsg("");
    setError("");
    try {
      setAttempts(await fetchAdminEmailAttempts(lead.id));
    } catch {
      setAttempts([]);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  const contentModified =
    selected &&
    (subject !== (selected.email_subject || "") || body !== (selected.email_body || ""));

  async function handleAction({ approve, sendImmediately }) {
    if (!selected) return;
    setBusy(true);
    setError("");
    setMsg("");
    try {
      const updated = await approveAdminEmail(selected.id, {
        subject,
        body,
        approve,
        send_immediately: sendImmediately,
      });
      await loadData();
      await selectLead(updated);
      if (sendImmediately) {
        setMsg(`SMTP attempt finished with status: ${updated.email_status}`);
      } else if (approve) {
        setMsg("Draft explicitly approved and saved.");
      } else {
        setMsg("Edits saved. Prior approval was invalidated until re-approved.");
      }
    } catch (err) {
      setError(err.message || "Action failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Email Approval Centre</h1>
          <p className="page-subtitle">Review, edit, approve, and optionally send follow-up emails.</p>
        </div>
        <button className="btn" onClick={loadData} disabled={loading}>
          <RefreshCw size={15} /> Refresh
        </button>
      </div>

      {!smtpConfigured && (
        <div className="alert alert-warn">
          <strong>SMTP Not Configured:</strong> Live SMTP credentials are not configured in the backend <code>.env</code>. You can review, edit, and approve drafts safely; SMTP sending will fail unless configured.
        </div>
      )}
      {error && <div className="alert alert-error">{error}</div>}
      {msg && <div className="alert alert-success">{msg}</div>}

      <div className="split-grid">
        <div className="card table-wrap">
          {loading ? (
            <p>Loading emails...</p>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>Lead</th>
                  <th>Status</th>
                  <th>Approved</th>
                  <th>Subject</th>
                </tr>
              </thead>
              <tbody>
                {leads.map((lead) => (
                  <tr
                    key={lead.id}
                    className={`clickable ${selected?.id === lead.id ? "selected-row" : ""}`}
                    onClick={() => selectLead(lead)}
                  >
                    <td>
                      <strong>#{lead.id} {lead.customer_name}</strong>
                      <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{lead.email}</div>
                    </td>
                    <td><StatusBadge value={lead.email_status} /></td>
                    <td>{lead.email_approved ? "Yes" : "No"}</td>
                    <td style={{ maxWidth: "200px" }}>{lead.email_subject || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="card">
          {!selected ? (
            <p style={{ color: "var(--muted)" }}>Select a lead from the list to review its email draft.</p>
          ) : (
            <div>
              <h3 style={{ marginTop: 0 }}>Lead #{selected.id} — {selected.customer_name}</h3>
              <p style={{ fontSize: "0.84rem" }}>
                <strong>Delivery Status:</strong> <StatusBadge value={selected.email_status} />{" "}
                <strong>Approval:</strong>{" "}
                {selected.email_approved && !contentModified ? (
                  <StatusBadge value="APPROVED" />
                ) : (
                  <StatusBadge value="PENDING" />
                )}
              </p>

              {selected.email_status === "SENDING" && (
                <div className="alert alert-warn">
                  This email is in uncertain <strong>SENDING</strong> state and cannot be automatically resent.
                </div>
              )}

              <label className="field-label">Subject</label>
              <input
                className="input"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                disabled={busy || selected.email_status === "SENT" || selected.email_status === "SENDING"}
              />

              <label className="field-label" style={{ marginTop: "0.75rem" }}>Body</label>
              <textarea
                className="textarea"
                rows={8}
                value={body}
                onChange={(e) => setBody(e.target.value)}
                disabled={busy || selected.email_status === "SENT" || selected.email_status === "SENDING"}
              />

              <div className="actions-row">
                <button
                  className="btn"
                  disabled={busy || !contentModified || selected.email_status === "SENT" || selected.email_status === "SENDING"}
                  onClick={() => handleAction({ approve: false, sendImmediately: false })}
                >
                  <Save size={15} /> Save Edits (Invalidate Approval)
                </button>
                <button
                  className="btn btn-primary"
                  disabled={busy || selected.email_status === "SENT" || selected.email_status === "SENDING"}
                  onClick={() => handleAction({ approve: true, sendImmediately: false })}
                >
                  <CheckCircle2 size={15} /> Approve Draft
                </button>
                <button
                  className="btn btn-success"
                  disabled={
                    busy ||
                    !smtpConfigured ||
                    selected.email_status === "SENT" ||
                    selected.email_status === "SENDING"
                  }
                  onClick={() => handleAction({ approve: true, sendImmediately: true })}
                >
                  <Send size={15} /> Approve &amp; Send (SMTP)
                </button>
              </div>

              <div className="detail-section">
                <h4>Attempt History ({attempts.length})</h4>
                <ul style={{ fontSize: "0.82rem", paddingLeft: "1.1rem" }}>
                  {attempts.map((a) => (
                    <li key={a.id}>
                      <StatusBadge value={a.outcome} /> ({a.delivery_mode}) — {new Date(a.attempted_at).toLocaleString()}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
