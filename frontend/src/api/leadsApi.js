const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8010").replace(/\/$/, "");
const TOKEN_STORAGE_KEY = "leadflow_admin_token";

export function getStoredAdminToken() {
  return sessionStorage.getItem(TOKEN_STORAGE_KEY) || "";
}

export function setStoredAdminToken(token) {
  sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
}

export function clearStoredAdminToken() {
  sessionStorage.removeItem(TOKEN_STORAGE_KEY);
}

async function request(path, { method = "GET", body, token } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error(
      "Unable to reach the LeadFlow AI backend server. Please verify it is running and try again."
    );
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    if (response.status === 401 && token) {
      clearStoredAdminToken();
    }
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
    throw error;
  }

  return data;
}

// Public endpoints
export function fetchHealth() {
  return request("/health");
}

export function submitPublicEnquiry(payload) {
  return request("/api/leads", { method: "POST", body: payload });
}

// Admin authentication
export function verifyAdminToken(token) {
  return request("/api/admin/auth/verify", { method: "POST", token });
}

// Protected admin endpoints
export function fetchAdminStats() {
  return request("/api/admin/stats", { token: getStoredAdminToken() });
}

export function fetchAdminLeads({
  limit = 10,
  offset = 0,
  priority = "",
  email_status = "",
  processing_status = "",
  follow_up_needed = "",
  search = "",
  sort_by = "id",
  sort_order = "desc",
} = {}) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
    sort_by,
    sort_order,
  });
  if (priority) params.set("priority", priority);
  if (email_status) params.set("email_status", email_status);
  if (processing_status) params.set("processing_status", processing_status);
  if (follow_up_needed !== "") params.set("follow_up_needed", String(follow_up_needed));
  if (search.trim()) params.set("search", search.trim());
  return request(`/api/admin/leads?${params.toString()}`, { token: getStoredAdminToken() });
}

export function fetchAdminLead(leadId) {
  return request(`/api/admin/leads/${leadId}`, { token: getStoredAdminToken() });
}

export function fetchAdminEmailAttempts(leadId) {
  return request(`/api/admin/leads/${leadId}/email-attempts`, { token: getStoredAdminToken() });
}

export function approveAdminEmail(leadId, payload) {
  return request(`/api/admin/leads/${leadId}/approve-email`, {
    method: "POST",
    body: payload,
    token: getStoredAdminToken(),
  });
}

export function fetchAdminFollowUps() {
  return request("/api/admin/follow-ups", { token: getStoredAdminToken() });
}

export function updateAdminFollowUp(leadId, followUpNeeded) {
  return request(`/api/admin/leads/${leadId}/follow-up`, {
    method: "POST",
    body: { follow_up_needed: followUpNeeded },
    token: getStoredAdminToken(),
  });
}

export function fetchAdminInterrupted(staleAfterMinutes = 10) {
  return request(`/api/admin/interrupted?stale_after_minutes=${staleAfterMinutes}`, {
    token: getStoredAdminToken(),
  });
}

export function retryAdminLead(leadId) {
  return request(`/api/admin/leads/${leadId}/retry`, {
    method: "POST",
    token: getStoredAdminToken(),
  });
}
