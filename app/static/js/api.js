/* REST API client wrapper and toast notification helper */

const API = {
  async request(path, options = {}) {
    const config = {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    };
    const res = await fetch(path, config);
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const body = await res.json();
        if (typeof body.detail === "string") {
          detail = body.detail;
        } else if (Array.isArray(body.detail)) {
          detail = body.detail.map((d) => `${d.loc?.slice(-1)[0] || ""}: ${d.msg}`).join("; ");
        }
      } catch {
        // fallback to status
      }
      throw new Error(detail);
    }
    return res.json();
  },

  getDashboard: () => API.request("/api/dashboard"),

  getAssets: (params = {}) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v != null));
    return API.request(`/api/assets${qs.toString() ? "?" + qs : ""}`);
  },
  getAsset: (id) => API.request(`/api/assets/${id}`),
  createAsset: (data) => API.request("/api/assets", { method: "POST", body: JSON.stringify(data) }),
  updateAsset: (id, data) => API.request(`/api/assets/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  updateAssetMeter: (id, runtime_hours) =>
    API.request(`/api/assets/${id}/meter`, { method: "PATCH", body: JSON.stringify({ runtime_hours }) }),
  deleteAsset: (id) => API.request(`/api/assets/${id}`, { method: "DELETE" }),

  getWorkOrders: (params = {}) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v != null && v !== false));
    return API.request(`/api/work-orders${qs.toString() ? "?" + qs : ""}`);
  },
  getWorkOrder: (id) => API.request(`/api/work-orders/${id}`),
  createWorkOrder: (data) => API.request("/api/work-orders", { method: "POST", body: JSON.stringify(data) }),
  updateWorkOrder: (id, data) => API.request(`/api/work-orders/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  deleteWorkOrder: (id) => API.request(`/api/work-orders/${id}`, { method: "DELETE" }),
  addWorkOrderPart: (woId, data) =>
    API.request(`/api/work-orders/${woId}/parts`, { method: "POST", body: JSON.stringify(data) }),
  removeWorkOrderPart: (woId, itemId) =>
    API.request(`/api/work-orders/${woId}/parts/${itemId}`, { method: "DELETE" }),

  getPMPlans: (params = {}) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v != null));
    return API.request(`/api/pm-plans${qs.toString() ? "?" + qs : ""}`);
  },
  getPMPlan: (id) => API.request(`/api/pm-plans/${id}`),
  createPMPlan: (data) => API.request("/api/pm-plans", { method: "POST", body: JSON.stringify(data) }),
  updatePMPlan: (id, data) => API.request(`/api/pm-plans/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  deletePMPlan: (id) => API.request(`/api/pm-plans/${id}`, { method: "DELETE" }),
  generatePMWO: (pmId) => API.request(`/api/pm-plans/${pmId}/generate-wo`, { method: "POST" }),
  generateDuePMs: (daysAhead = 7) =>
    API.request(`/api/pm-plans/generate-due?days_ahead=${daysAhead}`, { method: "POST" }),

  getSpareParts: (params = {}) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v != null));
    return API.request(`/api/spare-parts${qs.toString() ? "?" + qs : ""}`);
  },
  getSparePart: (id) => API.request(`/api/spare-parts/${id}`),
  createSparePart: (data) => API.request("/api/spare-parts", { method: "POST", body: JSON.stringify(data) }),
  updateSparePart: (id, data) => API.request(`/api/spare-parts/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  adjustStock: (id, data) => API.request(`/api/spare-parts/${id}/stock`, { method: "POST", body: JSON.stringify(data) }),
  deleteSparePart: (id) => API.request(`/api/spare-parts/${id}`, { method: "DELETE" }),
};

function showToast(message, type = "info") {
  const stack = document.getElementById("toastStack");
  if (!stack) return;
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  stack.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transition = "opacity 0.25s";
    setTimeout(() => el.remove(), 260);
  }, 3400);
}
