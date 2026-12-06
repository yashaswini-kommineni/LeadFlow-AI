import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";

const SERVICES = [
  {
    name: "Web Development",
    summary: "Custom B2B portals, SaaS dashboards, corporate websites, and e-commerce platforms.",
    deliverables: ["Responsive React & API architectures", "Secure authentication & role access", "Performance & SEO optimisation"],
  },
  {
    name: "Mobile Application Development",
    summary: "Customer and operations mobile apps for iOS and Android.",
    deliverables: ["Real-time tracking & notifications", "Offline-friendly workflows", "Store-ready release pipelines"],
  },
  {
    name: "Software Integration",
    summary: "Connect CRMs, ERPs, billing webhooks, and third-party APIs reliably.",
    deliverables: ["Automated order & invoice sync", "Resilient webhook handlers", "Legacy-to-cloud data bridges"],
  },
  {
    name: "Data and AI Solutions",
    summary: "Applied LLM workflows, document triage, and business analytics pipelines.",
    deliverables: ["Structured data extraction", "Human-in-the-loop AI automation", "Search & reporting pipelines"],
  },
  {
    name: "IT Consulting",
    summary: "Architecture reviews, cloud migration planning, and security assessments.",
    deliverables: ["System reliability audits", "Build vs. buy advisory", "Technical roadmap workshops"],
  },
  {
    name: "Other",
    summary: "Have a unique technical challenge or ongoing support need?",
    deliverables: ["Dedicated maintenance retainers", "Custom proof-of-concept builds", "Tailored engineering support"],
  },
];

export function ServicesPage() {
  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Our Services</h1>
          <p className="page-subtitle">Select a service category to share your project requirements with our team.</p>
        </div>
      </div>

      <div className="service-grid">
        {SERVICES.map((svc) => (
          <div key={svc.name} className="card" style={{ display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
            <div>
              <h3 style={{ marginTop: 0 }}>{svc.name}</h3>
              <p style={{ color: "var(--muted)", fontSize: "0.9rem" }}>{svc.summary}</p>
              <ul style={{ paddingLeft: "1.15rem", fontSize: "0.86rem", color: "var(--text)" }}>
                {svc.deliverables.map((d) => (
                  <li key={d}>{d}</li>
                ))}
              </ul>
            </div>
            <div style={{ marginTop: "1rem" }}>
              <Link to={`/contact?service=${encodeURIComponent(svc.name)}`} className="btn btn-primary">
                Enquire About This Service
                <ArrowRight size={15} />
              </Link>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
