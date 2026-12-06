import { useState } from "react";
import { Send } from "lucide-react";
import { submitLead } from "../api/leadsApi";
import { StatusBadge } from "../components/StatusBadge";

const SERVICE_CATEGORIES = [
  "Web Development",
  "Mobile Application Development",
  "Software Integration",
  "Data and AI Solutions",
  "IT Consulting",
  "Other",
];

const INITIAL_FORM = {
  customer_name: "",
  email: "",
  company_name: "",
  service_required: "Web Development",
  enquiry_description: "",
};

export function SubmitLeadPage() {
  const [form, setForm] = useState(INITIAL_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  function handleChange(e) {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setResult(null);
    setSubmitting(true);

    try {
      const created = await submitLead(form);
      setResult(created);
      setForm(INITIAL_FORM);
    } catch (err) {
      setError(err.message || "Failed to submit enquiry.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Submit Business Enquiry</h1>
          <p className="page-subtitle">
            Submits a customer enquiry through validation, duplicate check, Gemini AI analysis, and automated email draft/delivery.
          </p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {result && (
        <div className="alert alert-success">
          Lead <strong>#{result.id}</strong> processed — AI Status:{" "}
          <StatusBadge value={result.processing_status} /> | Email Status:{" "}
          <StatusBadge value={result.email_status} />
        </div>
      )}

      <div className="dashboard-split">
        <form className="card form-grid" onSubmit={handleSubmit}>
          <div>
            <label className="field-label" htmlFor="customer_name">Customer Name *</label>
            <input
              id="customer_name"
              name="customer_name"
              className="input"
              value={form.customer_name}
              onChange={handleChange}
              placeholder="e.g., Aarav Sharma"
              required
              maxLength={100}
            />
          </div>

          <div>
            <label className="field-label" htmlFor="email">Email Address *</label>
            <input
              id="email"
              name="email"
              type="email"
              className="input"
              value={form.email}
              onChange={handleChange}
              placeholder="e.g., aarav@example.com"
              required
              maxLength={254}
            />
          </div>

          <div>
            <label className="field-label" htmlFor="company_name">Company Name *</label>
            <input
              id="company_name"
              name="company_name"
              className="input"
              value={form.company_name}
              onChange={handleChange}
              placeholder="e.g., Horizon Logistics Pvt Ltd"
              required
              maxLength={150}
            />
          </div>

          <div>
            <label className="field-label" htmlFor="service_required">Service Required *</label>
            <select
              id="service_required"
              name="service_required"
              className="select"
              value={form.service_required}
              onChange={handleChange}
            >
              {SERVICE_CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>{cat}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="field-label" htmlFor="enquiry_description">Enquiry Description *</label>
            <textarea
              id="enquiry_description"
              name="enquiry_description"
              className="textarea"
              rows={5}
              value={form.enquiry_description}
              onChange={handleChange}
              placeholder="Describe your project goals, timeline, and requirements..."
              required
              maxLength={5000}
            />
          </div>

          <div>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              <Send size={16} />
              {submitting ? "Processing Workflow..." : "Submit Enquiry"}
            </button>
          </div>
        </form>

        <div className="card">
          <h3 style={{ marginTop: 0 }}>Latest Processing Result</h3>
          {!result ? (
            <p style={{ color: "var(--muted)", fontSize: "0.9rem" }}>
              Submit an enquiry on the left to view the validated Gemini AI classification and generated acknowledgement email.
            </p>
          ) : (
            <div>
              <p>
                <strong>Priority:</strong> <StatusBadge value={result.priority} />{" "}
                <strong>Category:</strong> {result.lead_category || "Manual Review"}
              </p>
              <p><strong>Requested Service:</strong> {result.requested_service || result.service_required}</p>
              {result.summary && <p><strong>AI Summary:</strong> {result.summary}</p>}
              {result.priority_reason && <p><strong>Priority Reason:</strong> {result.priority_reason}</p>}
              {result.processing_error && (
                <div className="alert alert-error">{result.processing_error}</div>
              )}
              {result.email_subject && (
                <div className="detail-section">
                  <h4>Generated Email ({result.email_status})</h4>
                  <p><strong>Subject:</strong> {result.email_subject}</p>
                  <pre style={{ whiteSpace: "pre-wrap", fontFamily: "inherit", fontSize: "0.85rem", background: "#f8fafc", padding: "0.75rem", borderRadius: "8px", border: "1px solid var(--border)" }}>
                    {result.email_body}
                  </pre>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
