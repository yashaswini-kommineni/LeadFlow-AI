import { Link } from "react-router-dom";
import { ArrowRight, BrainCircuit, Code2, Globe, Layers, Smartphone, Wrench } from "lucide-react";

const FEATURED_SERVICES = [
  { title: "Web Development", icon: Globe, desc: "Scalable web applications, customer portals, and e-commerce platforms." },
  { title: "Mobile Application Development", icon: Smartphone, desc: "iOS, Android, and cross-platform apps built for speed and reliability." },
  { title: "Software Integration", icon: Layers, desc: "Seamless API, CRM, ERP, and payment system integrations." },
  { title: "Data and AI Solutions", icon: BrainCircuit, desc: "Practical AI automation, document pipelines, and analytics." },
  { title: "IT Consulting", icon: Code2, desc: "Architecture reviews, cloud strategy, and technical due diligence." },
  { title: "Other", icon: Wrench, desc: "Custom engineering engagements tailored to your organisation." },
];

export function HomePage() {
  return (
    <div>
      <section className="hero">
        <h1>Engineering Reliable Software, Cloud &amp; AI Solutions</h1>
        <p>
          NovaTech Services partners with growing businesses to design, integrate, and scale
          modern web, mobile, and AI-powered systems.
        </p>
        <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
          <Link to="/contact" className="btn btn-primary">
            Start a Business Enquiry
            <ArrowRight size={16} />
          </Link>
          <Link to="/services" className="btn">
            Explore Our Services
          </Link>
        </div>
      </section>

      <section className="card" style={{ marginBottom: "2rem" }}>
        <h2 style={{ marginTop: 0 }}>About NovaTech Services</h2>
        <p style={{ color: "var(--muted)", marginBottom: 0 }}>
          We are a technology services partner focused on practical, maintainable delivery.
          Whether you are launching a new digital product, connecting existing business tools,
          or modernising legacy workflows with AI, our engineering team works with you from
          initial discovery through production support.
        </p>
      </section>

      <section>
        <div className="page-header">
          <div>
            <h2 className="page-title">Core Service Capabilities</h2>
            <p className="page-subtitle">Six focused practice areas to support your roadmap.</p>
          </div>
          <Link to="/services" className="btn">View All Details</Link>
        </div>

        <div className="service-grid">
          {FEATURED_SERVICES.map(({ title, icon: Icon, desc }) => (
            <div key={title} className="card">
              <Icon size={22} color="#4f46e5" />
              <h3 style={{ margin: "0.65rem 0 0.35rem", fontSize: "1.05rem" }}>{title}</h3>
              <p style={{ color: "var(--muted)", fontSize: "0.9rem", margin: 0 }}>{desc}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
