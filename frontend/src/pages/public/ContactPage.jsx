import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { CheckCircle2, Send } from "lucide-react";
import { submitPublicEnquiry } from "../../api/leadsApi";

const SERVICE_CATEGORIES = [
  "Web Development",
  "Mobile Application Development",
  "Software Integration",
  "Data and AI Solutions",
  "IT Consulting",
  "Other",
];

export function ContactPage() {
  const [searchParams] = useSearchParams();
  const initialService = SERVICE_CATEGORIES.includes(searchParams.get("service"))
    ? searchParams.get("service")
    : "Web Development";

  const [form, setForm] = useState({
    customer_name: "",
    email: "",
    company_name: "",
    service_required: initialService,
    enquiry_description: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [ack, setAck] = useState(null);

  function handleChange(e) {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setAck(null);
    setSubmitting(true);

    try {
      const response = await submitPublicEnquiry(form);
      setAck(response);
      setForm({
        customer_name: "",
        email: "",
        company_name: "",
        service_required: initialService,
        enquiry_description: "",
      });
    } catch (err) {
      if (err.status === 409) {
        setError(err.message || "A matching enquiry has already been submitted.");
      } else if (err.status === 422) {
        setError(err.message || "Please check your form inputs and try again.");
      } else {
        setError(
          err.message ||
            "We could not confirm whether your enquiry was saved due to a network or server issue. Please try again."
        );
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div style={{ maxWidth: "720px", margin: "0 auto" }}>
      <div className="page-header">
        <div>
          <h1 className="page-title">Contact NovaTech Services</h1>
          <p className="page-subtitle">
            Tell us about your project or technical requirements and our team will review your enquiry.
          </p>
        </div>
      </div>

      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {ack && (
        <div className="alert alert-success" style={{ display: "flex", alignItems: "flex-start", gap: "0.6rem" }}>
          <CheckCircle2 size={20} style={{ flexShrink: 0, marginTop: "2px" }} />
          <div>
            <strong>Enquiry Received (Reference #{ack.id})</strong>
            <div>{ack.message}</div>
          </div>
        </div>
      )}

      <form className="card form-stack" onSubmit={handleSubmit}>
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
            placeholder="Describe your goals, timeline, and key requirements..."
            required
            maxLength={5000}
          />
        </div>

        <div>
          <button type="submit" className="btn btn-primary" disabled={submitting}>
            <Send size={16} />
            {submitting ? "Submitting Enquiry..." : "Submit Enquiry"}
          </button>
        </div>
      </form>
    </div>
  );
}
