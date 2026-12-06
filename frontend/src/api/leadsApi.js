const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8010").replace(/\/$/, "");

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    let message = `Request failed with status ${response.status}.`;
    if (data && typeof data.detail === "string") {
      message = data.detail;
    } else if (data && Array.isArray(data.detail)) {
      message = data.detail
        .map((err) => {
          const field = Array.isArray(err.loc) ? err.loc[err.loc.length - 1] : "field";
          return `${field}: ${err.msg}`;
        })
        .join(" | ");
    }
    const error = new Error(message);
    error.status = response.status;
    error.payload = data;
    throw error;
  }

  return data;
}

export function fetchHealth() {
  return request("/health");
}

export function submitLead(payload) {
  return request("/api/leads", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchLeads({
  limit = 50,
  offset = 0,
  priority = "",
  email_status = "",
  processing_status = "",
  follow_up_needed = "",
  search = "",
} = {}) {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  if (priority) params.set("priority", priority);
  if (email_status) params.set("email_status", email_status);
  if (processing_status) params.set("processing_status", processing_status);
  if (follow_up_needed !== "") params.set("follow_up_needed", String(follow_up_needed));
  if (search.trim()) params.set("search", search.trim());
  return request(`/api/leads?${params.toString()}`);
}

export function fetchLeadById(leadId) {
  return request(`/api/leads/${leadId}`);
}

export function fetchEmailAttempts(leadId) {
  return request(`/api/leads/${leadId}/email-attempts`);
}

export function approveEmail(leadId, payload) {
  return request(`/api/leads/${leadId}/approve-email`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateFollowUp(leadId, followUpNeeded) {
  return request(`/api/leads/${leadId}/follow-up`, {
    method: "POST",
    body: JSON.stringify({ follow_up_needed: followUpNeeded }),
  });
}

export function retryLead(leadId) {
  return request(`/api/leads/${leadId}/retry`, {
    method: "POST",
  });
}

export function fetchFollowUps() {
  return request("/api/leads/follow-ups");
}
