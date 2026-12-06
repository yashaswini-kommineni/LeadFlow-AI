import { useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, RefreshCw, RotateCcw } from "lucide-react";
import { fetchAdminEmailAttempts, fetchAdminLeads, retryAdminLead } from "../../api/leadsApi";
import { StatusBadge } from "../../components/StatusBadge";

export function AdminLeadsPage() {
  const [leads, setLeads] = useState([]);
  const [total, setTotal] = useState(0);
  const [limit] = useState(10);
  const [offset, setOffset] = useState(0);

  const [search, setSearch] = useState("");
  const [priority, setPriority] = useState("");
  const [emailStatus, setEmailStatus] = useState("");
  const [processingStatus, setProcessingStatus] = useState("");
  const [sortBy, setSortBy] = useState("id");
  const [sortOrder, setSortOrder] = useState("desc");

  const [selected, setSelected] = useState(null);
  const [attempts, setAttempts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionMsg, setActionMsg] = useState("");

  async function loadLeads(newOffset = offset) {
    setLoading(true);
    setError("");
    try {
      const data = await fetchAdminLeads({
        limit,
        offset: newOffset,
        priority,
        email_status: emailStatus,
        processing_status: processingStatus,
        search,
        sort_by: sortBy,
        sort_order: sortOrder,
      });
      setLeads(data.items || []);
      setTotal(data.total || 0);
    } catch (err) {
      setError(err.message || "Failed to load leads.");
    } finally {
      setLoading(false);
    }
  }

  async function selectLead(lead) {
    setSelected(lead);
    setActionMsg("");
    try {
      setAttempts(await fetchAdminEmailAttempts(lead.id));
    } catch {
      setAttempts([]);
    }
  }

  useEffect(() => {
    setOffset(0);
    loadLeads(0);
  }, [priority, emailStatus, processingStatus, sortBy, sortOrder]);

  async function handleRetry() {
    if (!selected) return;
    setError("");
    setActionMsg("");
    try {
      const updated = await retryAdminLead(selected.id);
      await loadLeads(offset);
      await selectLead(updated);
      setActionMsg(`Retry completed (AI: ${updated.processing_status}, Email: ${updated.email_status}).`);
    } catch (err) {
      setError(err.message || "Retry failed.");
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Lead Management</h1>
          <p className="page-subtitle">Search, filter, sort, and inspect complete AI analysis and email history.</p>
        </div>
        <button className="btn" onClick={() => loadLeads(offset)} disabled={loading}>
          <RefreshCw size={15} />
          Refresh
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {actionMsg && <div className="alert alert-success">{actionMsg}</div>}

      <div className="card" style={{ marginBottom: "1rem" }}>
        <div className="filters-bar">
          <input
            className="input"
            placeholder="Search customer, company, email, enquiry..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && loadLeads(0)}
          />
          <select className="select" value={priority} onChange={(e) => setPriority(e.target.value)}>
            <option value="">All Priorities</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
          </select>
          <select className="select" value={processingStatus} onChange={(e) => setProcessingStatus(e.target.value)}>
            <option value="">All AI Statuses</option>
            <option value="ANALYZED">ANALYZED</option>
            <option value="MANUAL_REVIEW">MANUAL_REVIEW</option>
            <option value="PENDING">PENDING</option>
          </select>
          <select className="select" value={emailStatus} onChange={(e) => setEmailStatus(e.target.value)}>
            <option value="">All Email Statuses</option>
            <option value="DRAFT">DRAFT</option>
            <option value="SENT">SENT</option>
            <option value="FAILED">FAILED</option>
            <option value="SENDING">SENDING</option>
          </select>
          <select className="select" value={`${sortBy}:${sortOrder}`} onChange={(e) => {
            const [col, ord] = e.target.value.split(":");
            setSortBy(col);
            setSortOrder(ord);
          }}>
            <option value="id:desc">Newest First</option>
            <option value="id:asc">Oldest First</option>
            <option value="customer_name:asc">Customer A–Z</option>
            <option value="priority:asc">Priority A–Z</option>
          </select>
          <button className="btn btn-primary" onClick={() => { setOffset(0); loadLeads(0); }}>Apply</button>
        </div>
      </div>

      <div className="split-grid">
        <div className="card table-wrap">
          {loading ? (
            <p>Loading leads...</p>
          ) : leads.length === 0 ? (
            <p style={{ color: "var(--muted)" }}>No matching leads found.</p>
          ) : (
            <>
              <table>
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Customer</th>
                    <th>Service</th>
                    <th>Priority</th>
                    <th>AI</th>
                    <th>Email</th>
                  </tr>
                </thead>
                <tbody>
                  {leads.map((lead) => (
                    <tr
                      key={lead.id}
                      className={`clickable ${selected?.id === lead.id ? "selected-row" : ""}`}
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
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="actions-row" style={{ justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                  Showing {offset + 1}–{Math.min(offset + limit, total)} of {total}
                </span>
                <div style={{ display: "flex", gap: "0.4rem" }}>
                  <button className="btn" disabled={offset === 0} onClick={() => { const next = Math.max(0, offset - limit); setOffset(next); loadLeads(next); }}>
                    <ChevronLeft size={15} /> Prev
                  </button>
                  <button className="btn" disabled={offset + limit >= total} onClick={() => { const next = offset + limit; setOffset(next); loadLeads(next); }}>
                    Next <ChevronRight size={15} />
                  </button>
                </div>
              </div>
            </>
          )}
        </div>

        <div className="card">
          {!selected ? (
            <p style={{ color: "var(--muted)" }}>Select a lead to inspect full details.</p>
          ) : (
            <div>
              <h3 style={{ marginTop: 0 }}>Lead #{selected.id} — {selected.customer_name}</h3>
              <p style={{ color: "var(--muted)", fontSize: "0.86rem" }}>
                {selected.company_name} &bull; {selected.email}
              </p>
              <p style={{ fontSize: "0.84rem" }}>
                <strong>Workflow:</strong> <StatusBadge value={selected.processing_status} />{" "}
                <strong>Email:</strong> <StatusBadge value={selected.email_status} />{" "}
                <strong>Retries:</strong> {selected.retry_count}
              </p>

              <div className="detail-section">
                <h4>Original Enquiry</h4>
                <p style={{ fontSize: "0.88rem", whiteSpace: "pre-wrap" }}>{selected.enquiry_description}</p>
              </div>

              <div className="detail-section">
                <h4>AI Analysis</h4>
                <p style={{ fontSize: "0.86rem" }}><strong>Requested Service:</strong> {selected.requested_service || "N/A"}</p>
                <p style={{ fontSize: "0.86rem" }}><strong>Category:</strong> {selected.lead_category || "N/A"}</p>
                <p style={{ fontSize: "0.86rem" }}><strong>Priority Reason:</strong> {selected.priority_reason || "N/A"}</p>
                <p style={{ fontSize: "0.86rem" }}><strong>Summary:</strong> {selected.summary || "N/A"}</p>
                {Array.isArray(selected.primary_requirements) && selected.primary_requirements.length > 0 && (
                  <ul style={{ fontSize: "0.85rem", paddingLeft: "1.1rem" }}>
                    {selected.primary_requirements.map((r, i) => <li key={i}>{r}</li>)}
                  </ul>
                )}
                {(selected.processing_status === "MANUAL_REVIEW" || (selected.email_status === "FAILED" && selected.email_approved)) && (
                  <button className="btn" onClick={handleRetry}>
                    <RotateCcw size={15} /> Retry Processing
                  </button>
                )}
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
