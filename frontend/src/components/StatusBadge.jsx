export function StatusBadge({ value }) {
  if (!value) {
    return <span className="badge badge-neutral">N/A</span>;
  }

  const normalized = String(value).toUpperCase();
  let cls = "badge-neutral";

  if (normalized === "HIGH") cls = "badge-high";
  else if (normalized === "MEDIUM") cls = "badge-medium";
  else if (normalized === "LOW") cls = "badge-low";
  else if (normalized === "ANALYZED" || normalized === "SENT" || normalized === "APPROVED") {
    cls = "badge-success";
  } else if (normalized === "DRAFT" || normalized === "ANALYZING" || normalized === "SENDING") {
    cls = "badge-info";
  } else if (normalized === "MANUAL_REVIEW" || normalized === "PENDING") {
    cls = "badge-warn";
  } else if (normalized === "FAILED") {
    cls = "badge-danger";
  }

  return <span className={`badge ${cls}`}>{value}</span>;
}
