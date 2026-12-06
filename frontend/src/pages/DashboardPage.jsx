import { useEffect, useState } from "react";
import { Bell, CheckCircle2, RefreshCw, RotateCcw, Send } from "lucide-react";
import {
  approveEmail,
  fetchEmailAttempts,
  fetchLeads,
  retryLead,
  updateFollowUp,
} from "../api/leadsApi";
import { StatusBadge } from "../components/StatusBadge";

export function DashboardPage() {
  const [leads, setLeads] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionMsg, setActionMsg] = useState("");

  const [search, setSearch] = useState("");
  const [priority, setPriority] = useState("");
  const [emailStatus, setEmailStatus] = useState("");
  const [followUpFilter, setFollowUpFilter] = useState("");

  const [selectedLead, setSelectedLead] = useState(null);
  const [attempts, setAttempts] = useState([]);
  const [draftSubject, setDraftSubject] = useState("");
  const [draftBody, setDraftBody] = useState("");
  const [busyAction, setBusyAction] = useState(false);

  async function loadLeads() {
    setLoading(true);
    setError("");
    try {
      const data = await fetchLeads({
        limit: 50,
        priority,
        email_status: emailStatus,
        follow_up_needed: followUpFilter,
        search,
      });
      setLeads(data.items || []);
      setTotal(data.total || 0);
      if (selectedLead) {
        const refreshed = (data.items || []).find((item) => item.id === selectedLead.id);
        if (refreshed) {
          selectLead(refreshed);
        }
      }
    } catch (err) {
      setError(err.message || "Failed to load leads.");
    } finally {
      setLoading(false);
    }
  }

  async function selectLead(lead) {
    setSelectedLead(lead);
    setDraftSubject(lead.email_subject || "");
    setDraftBody(lead.email_body || "");
    setActionMsg("");
    try {
      const list = await fetchEmailAttempts(lead.id);
      setAttempts(list);
    } catch {
      setAttempts([]);
    }
  }

  useEffect(() => {
    loadLeads();
  }, [priority, emailStatus, followUpFilter]);

  async function handleApprove(sendImmediately) {
    if (!selectedLead) return;
    setBusyAction(true);
    setActionMsg("");
    setError("");
    try {
      const updated = await approveEmail(selectedLead.id, {
        subject: draftSubject,
        body: draftBody,
        send_immediately: sendImmediately,
      });
      await loadLeads();
      await selectLead(updated);
      setActionMsg(
        sendImmediately
          ? `Email action completed (status: ${updated.email_status}).`
          : "Draft edits approved and saved."
      );
    } catch (err) {
      setError(err.message || "Approval action failed.");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleToggleFollowUp() {
    if (!selectedLead) return;
    setBusyAction(true);
    setError("");
    try {
      const updated = await updateFollowUp(selectedLead.id, !selectedLead.follow_up_needed);
      await loadLeads();
      await selectLead(updated);
      setActionMsg(
        updated.follow_up_needed ? "Flagged for follow-up." : "Follow-up reminder resolved."
      );
    } catch (err) {
      setError(err.message || "Failed to update follow-up status.");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleRetry() {
    if (!selectedLead) return;
    setBusyAction(true);
    setError("");
    try {
      const updated = await retryLead(selectedLead.id);
      await loadLeads();
      await selectLead(updated);
      setActionMsg("Manual retry completed.");
    } catch (err) {
      setError(err.message || "Retry failed.");
    } finally {
      setBusyAction(false);
    }
  }

  const highCount = leads.filter((l) => l.priority === "High").length;
  const followUpCount = leads.filter((l) => l.follow_up_needed).length;
  const manualReviewCount = leads.filter((l) => l.processing_status === "MANUAL_REVIEW").length;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Lead Management Dashboard</h1>
          <p className="page-subtitle">
            Local development workspace to inspect AI analysis, approve email drafts, and manage follow-ups.
          </p>
        </div>
        <button className="btn" onClick={loadLeads} disabled={loading}>
          <RefreshCw size={15} />
          Refresh
        </button>
      </div>

      <div className="kpi-grid">
        <div className="card">
          <div className="kpi-label">Total Matching Leads</div>
          <div className="kpi-value">{total}</div>
        </div>
        <div className="card">
          <div className="kpi-label">High Priority</div>
          <div className="kpi-value">{highCount}</div>
        </div>
        <div className="card">
          <div className="kpi-label">Follow-Ups Needed</div>
          <div className="kpi-value">{followUpCount}</div>
        </div>
        <div className="card">
          <div className="kpi-label">Manual Review</div>
          <div className="kpi-value">{manualReviewCount}</div>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {actionMsg && <div className="alert alert-success">{actionMsg}</div>}

      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <div className="filters-bar">
          <input
            className="input"
            placeholder="Search by customer, company, email, or enquiry..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && loadLeads()}
          />
          <select className="select" value={priority} onChange={(e) => setPriority(e.target.value)}>
            <option value="">All Priorities</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
          </select>
          <select className="select" value={emailStatus} onChange={(e) => setEmailStatus(e.target.value)}>
            <option value="">All Email Statuses</option>
            <option value="DRAFT">DRAFT</option>
            <option value="SENT">SENT</option>
            <option value="FAILED">FAILED</option>
            <option value="PENDING">PENDING</option>
            <option value="SENDING">SENDING</option>
          </select>
          <select className="select" value={followUpFilter} onChange={(e) => setFollowUpFilter(e.target.value)}>
            <option value="">All Follow-Up States</option>
            <option value="true">Follow-Up Needed</option>
            <option value="false">Resolved</option>
          </select>
          <button className="btn btn-primary" onClick={loadLeads}>Search</button>
        </div>
      </div>

      <div className="dashboard-split">
        <div className="card table-wrap">
          {loading ? (
            <p>Loading leads...</p>
          ) : leads.length === 0 ? (
            <p style={{ color: "var(--muted)" }}>No leads found matching the current filters.</p>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Customer</th>
                  <th>Service</th>
                  <th>Priority</th>
                  <th>AI Status</th>
                  <th>Email</th>
                  <th>Follow-Up</th>
                </tr>
              </thead>
              <tbody>
                {leads.map((lead) => (
                  <tr
                    key={lead.id}
                    className={`clickable ${selectedLead?.id === lead.id ? "selected-row" : ""}`}
                    onClick={() => selectLead(lead)}
                  >
                    <td>#{lead.id}</td>
                    <td>
                      <strong>{lead.customer_name}</strong>
                      <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{lead.company_name}</div>
                    </td>
                    <td>{lead.requested_service || lead.service_required}</td>
                    <td><StatusBadge value={lead.priority} /></td>
                    <td><StatusBadge value={lead.processing_status} /></td>
                    <td><StatusBadge value={lead.email_status} /></td>
                    <td>{lead.follow_up_needed ? "Yes" : "No"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="card">
          {!selectedLead ? (
            <p style={{ color: "var(--muted)" }}>
              Select a lead from the table to inspect AI insights, edit/approve its email draft, or view attempt history.
            </p>
          ) : (
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
                <h3 style={{ margin: 0 }}>Lead #{selectedLead.id} — {selectedLead.customer_name}</h3>
                <StatusBadge value={selectedLead.priority} />
              </div>
              <p style={{ color: "var(--muted)", fontSize: "0.85rem", marginTop: "0.25rem" }}>
                {selectedLead.company_name} &bull; {selectedLead.email}
              </p>

              <div className="detail-section">
                <h4>Original Enquiry</h4>
                <p style={{ fontSize: "0.88rem", whiteSpace: "pre-wrap" }}>{selectedLead.enquiry_description}</p>
              </div>

              <div className="detail-section">
                <h4>AI Analysis (<StatusBadge value={selectedLead.processing_status} />)</h4>
                {selectedLead.processing_error && (
                  <div className="alert alert-error">{selectedLead.processing_error}</div>
                )}
                <p style={{ fontSize: "0.88rem" }}><strong>Category:</strong> {selectedLead.lead_category || "N/A"}</p>
                <p style={{ fontSize: "0.88rem" }}><strong>Summary:</strong> {selectedLead.summary || "Not available"}</p>
                {selectedLead.priority_reason && (
                  <p style={{ fontSize: "0.88rem" }}><strong>Priority Reason:</strong> {selectedLead.priority_reason}</p>
                )}
                {Array.isArray(selectedLead.primary_requirements) && selectedLead.primary_requirements.length > 0 && (
                  <ul style={{ fontSize: "0.86rem", paddingLeft: "1.2rem" }}>
                    {selectedLead.primary_requirements.map((req, idx) => (
                      <li key={idx}>{req}</li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="detail-section">
                <h4>Human Email Approval (<StatusBadge value={selectedLead.email_status} />)</h4>
                {selectedLead.email_error && (
                  <div className="alert alert-error">{selectedLead.email_error}</div>
                )}
                <label className="field-label">Subject</label>
                <input
                  className="input"
                  value={draftSubject}
                  onChange={(e) => setDraftSubject(e.target.value)}
                  disabled={selectedLead.email_status === "SENT" || busyAction}
                />
                <label className="field-label" style={{ marginTop: "0.6rem" }}>Body</label>
                <textarea
                  className="textarea"
                  rows={6}
                  value={draftBody}
                  onChange={(e) => setDraftBody(e.target.value)}
                  disabled={selectedLead.email_status === "SENT" || busyAction}
                />

                <div className="actions-row">
                  <button
                    className="btn btn-primary"
                    disabled={selectedLead.email_status === "SENT" || selectedLead.email_status === "SENDING" || busyAction}
                    onClick={() => handleApprove(false)}
                  >
                    <CheckCircle2 size={15} />
                    Approve Draft
                  </button>
                  <button
                    className="btn btn-success"
                    disabled={selectedLead.email_status === "SENT" || selectedLead.email_status === "SENDING" || busyAction}
                    onClick={() => handleApprove(true)}
                  >
                    <Send size={15} />
                    Approve & Send (SMTP)
                  </button>
                  <button className="btn" disabled={busyAction} onClick={handleToggleFollowUp}>
                    <Bell size={15} />
                    {selectedLead.follow_up_needed ? "Resolve Follow-Up" : "Flag Follow-Up"}
                  </button>
                  {(selectedLead.processing_status === "MANUAL_REVIEW" || selectedLead.email_status === "FAILED") && (
                    <button className="btn" disabled={busyAction} onClick={handleRetry}>
                      <RotateCcw size={15} />
                      Retry
                    </button>
                  )}
                </div>
              </div>

              <div className="detail-section">
                <h4>Email Attempt History ({attempts.length})</h4>
                {attempts.length === 0 ? (
                  <p style={{ fontSize: "0.85rem", color: "var(--muted)" }}>No attempts recorded.</p>
                ) : (
                  <ul style={{ fontSize: "0.83rem", paddingLeft: "1.1rem" }}>
                    {attempts.map((a) => (
                      <li key={a.id}>
                        <StatusBadge value={a.outcome} /> ({a.delivery_mode}) — {new Date(a.attempted_at).toLocaleString()}
                        {a.error_message ? ` — ${a.error_message}` : ""}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
