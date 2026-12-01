const API_BASE = import.meta.env.VITE_API_URL || "/api";

export function getToken() {
  return localStorage.getItem("pharmalead_token");
}

export async function apiRequest(path, options = {}) {
  const token = getToken();
  const headers = { ...(options.headers || {}) };
  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const resp = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (resp.status === 401) {
    localStorage.removeItem("pharmalead_token");
    localStorage.removeItem("pharmalead_user");
    if (!window.location.pathname.includes("/login")) {
      window.location.href = "/login";
    }
    throw new Error("Session expired. Please sign in again.");
  }

  const contentType = resp.headers.get("content-type") || "";
  if (contentType.includes("application/pdf") || contentType.startsWith("image/")) {
    if (!resp.ok) throw new Error("Failed to load the licence document");
    return await resp.blob();
  }
  if (contentType.includes("text/csv")) {
    if (!resp.ok) throw new Error("Failed to export CSV");
    return await resp.blob();
  }

  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const err = new Error(
      typeof data.detail === "string"
        ? data.detail
        : data.detail?.message || "Request failed"
    );
    err.status = resp.status;
    err.detail = data.detail;
    throw err;
  }
  return data;
}

export const api = {
  get: (path) => apiRequest(path, { method: "GET" }),
  post: (path, body) =>
    apiRequest(path, {
      method: "POST",
      body: body instanceof FormData ? body : JSON.stringify(body),
    }),
  patch: (path, body) =>
    apiRequest(path, { method: "PATCH", body: JSON.stringify(body) }),
  put: (path, body) =>
    apiRequest(path, { method: "PUT", body: JSON.stringify(body) }),
  delete: (path) => apiRequest(path, { method: "DELETE" }),
  download: (path) => apiRequest(path, { method: "GET" }),
};

export function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
