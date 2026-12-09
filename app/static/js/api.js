/* 7-Module CMMS v2 REST API Client with RBAC Token / Demo Role Headers */

const API = {
  getAuthHeaders() {
    const headers = { "Content-Type": "application/json" };
    const token = localStorage.getItem("cmms_token");
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    return headers;
  },

  async request(path, options = {}) {
    const res = await fetch(path, {
      ...options,
      headers: { ...this.getAuthHeaders(), ...(options.headers || {}) },
    });
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const body = await res.json();
        if (typeof body.detail === "string") detail = body.detail;
        else if (Array.isArray(body.detail)) detail = body.detail.map((d) => d.msg).join("; ");
      } catch {
        // ignore parse failure
      }
      throw new Error(detail);
    }
    return res.json();
  },

  _qs(params) {
    const qs = new URLSearchParams(Object.entries(params || {}).filter(([, v]) => v !== "" && v != null && v !== false));
    return qs.toString() ? "?" + qs.toString() : "";
  },

  downloadExcel(moduleName) {
    window.location.href = `/api/export/${encodeURIComponent(moduleName)}.xlsx`;
  },

  // M6: Dashboard & Andon
  getDashboard: () => API.request("/api/dashboard"),
  getAndon: () => API.request("/api/andon"),

  // M1: Locations & Assets
  getLocations: () => API.request("/api/locations"),
  createLocation: (d) => API.request("/api/locations", { method: "POST", body: JSON.stringify(d) }),
  getAssets: (p) => API.request("/api/assets" + API._qs(p)),
  getAssetHierarchy: () => API.request("/api/assets/hierarchy"),
  getAsset: (id) => API.request(`/api/assets/${id}`),
  getAssetByCode: (code) => API.request(`/api/assets/by-code/${encodeURIComponent(code)}`),
  createAsset: (d) => API.request("/api/assets", { method: "POST", body: JSON.stringify(d) }),
  updateAsset: (id, d) => API.request(`/api/assets/${id}`, { method: "PUT", body: JSON.stringify(d) }),
  deleteAsset: (id) => API.request(`/api/assets/${id}`, { method: "DELETE" }),
  addAssetBOM: (aid, d) => API.request(`/api/assets/${aid}/bom`, { method: "POST", body: JSON.stringify(d) }),
  deleteAssetBOM: (aid, bid) => API.request(`/api/assets/${aid}/bom/${bid}`, { method: "DELETE" }),
  addAssetMeter: (aid, d) => API.request(`/api/assets/${aid}/meters`, { method: "POST", body: JSON.stringify(d) }),
  updateMeterReading: (mid, val) =>
    API.request(`/api/assets/meters/${mid}`, { method: "PATCH", body: JSON.stringify({ current_reading: val }) }),

  // M2: Work Requests & Work Orders
  getWorkRequests: (p) => API.request("/api/work-requests" + API._qs(p)),
  createWorkRequest: (d) => API.request("/api/work-requests", { method: "POST", body: JSON.stringify(d) }),
  convertWorkRequest: (id, d) => API.request(`/api/work-requests/${id}/convert`, { method: "POST", body: JSON.stringify(d) }),
  rejectWorkRequest: (id) => API.request(`/api/work-requests/${id}/reject`, { method: "POST" }),
  getWorkOrders: (p) => API.request("/api/work-orders" + API._qs(p)),
  getWorkOrder: (id) => API.request(`/api/work-orders/${id}`),
  createWorkOrder: (d) => API.request("/api/work-orders", { method: "POST", body: JSON.stringify(d) }),
  updateWorkOrder: (id, d) => API.request(`/api/work-orders/${id}`, { method: "PUT", body: JSON.stringify(d) }),
  deleteWorkOrder: (id) => API.request(`/api/work-orders/${id}`, { method: "DELETE" }),
  addWOTask: (woId, d) => API.request(`/api/work-orders/${woId}/tasks`, { method: "POST", body: JSON.stringify(d) }),
  updateWOTask: (woId, tid, d) => API.request(`/api/work-orders/${woId}/tasks/${tid}`, { method: "PATCH", body: JSON.stringify(d) }),
  addWOLabor: (woId, d) => API.request(`/api/work-orders/${woId}/labor`, { method: "POST", body: JSON.stringify(d) }),
  deleteWOLabor: (woId, lid) => API.request(`/api/work-orders/${woId}/labor/${lid}`, { method: "DELETE" }),
  transactWOPart: (woId, d) => API.request(`/api/work-orders/${woId}/parts`, { method: "POST", body: JSON.stringify(d) }),

  // M3: PM & Scheduling
  getPMTemplates: () => API.request("/api/pm/templates"),
  createPMTemplate: (d) => API.request("/api/pm/templates", { method: "POST", body: JSON.stringify(d) }),
  deletePMTemplate: (id) => API.request(`/api/pm/templates/${id}`, { method: "DELETE" }),
  getPMSchedules: (p) => API.request("/api/pm/schedules" + API._qs(p)),
  createPMSchedule: (d) => API.request("/api/pm/schedules", { method: "POST", body: JSON.stringify(d) }),
  deletePMSchedule: (id) => API.request(`/api/pm/schedules/${id}`, { method: "DELETE" }),
  triggerPM: (id) => API.request(`/api/pm/schedules/${id}/trigger`, { method: "POST" }),
  runPMTriggers: () => API.request("/api/pm/run-triggers", { method: "POST" }),
  getPMCalendar: () => API.request("/api/pm/calendar"),

  // M4: Warehouses, Parts & Inventory
  getWarehouses: () => API.request("/api/warehouses"),
  createWarehouse: (d) => API.request("/api/warehouses", { method: "POST", body: JSON.stringify(d) }),
  getParts: (p) => API.request("/api/parts" + API._qs(p)),
  getPart: (id) => API.request(`/api/parts/${id}`),
  createPart: (d) => API.request("/api/parts", { method: "POST", body: JSON.stringify(d) }),
  updatePart: (id, d) => API.request(`/api/parts/${id}`, { method: "PUT", body: JSON.stringify(d) }),
  deletePart: (id) => API.request(`/api/parts/${id}`, { method: "DELETE" }),
  recordPartTx: (pid, d) => API.request(`/api/parts/${pid}/transactions`, { method: "POST", body: JSON.stringify(d) }),
  getAllTransactions: () => API.request("/api/inventory/transactions?limit=80"),

  // M5: Workforce, Vendors, Permits
  getTechnicians: () => API.request("/api/workforce/technicians"),
  createTechnician: (d) => API.request("/api/workforce/technicians", { method: "POST", body: JSON.stringify(d) }),
  deleteTechnician: (id) => API.request(`/api/workforce/technicians/${id}`, { method: "DELETE" }),
  getVendors: () => API.request("/api/workforce/vendors"),
  createVendor: (d) => API.request("/api/workforce/vendors", { method: "POST", body: JSON.stringify(d) }),
  deleteVendor: (id) => API.request(`/api/workforce/vendors/${id}`, { method: "DELETE" }),
  getPermits: () => API.request("/api/workforce/permits"),
  createPermit: (d) => API.request("/api/workforce/permits", { method: "POST", body: JSON.stringify(d) }),
  updatePermitStatus: (id, status) =>
    API.request(`/api/workforce/permits/${id}`, { method: "PATCH", body: JSON.stringify({ status }) }),

  // M7: Auth, Users & Integrations
  login: (username, password) => API.request("/api/auth/login", { method: "POST", body: JSON.stringify({ username, password }) }),
  checkSession: () => API.request("/api/auth/session"),
  logout: () => API.request("/api/auth/logout", { method: "POST" }),
  changePassword: (current_password, new_password) =>
    API.request("/api/auth/change-password", { method: "POST", body: JSON.stringify({ current_password, new_password }) }),
  getMe: () => API.request("/api/auth/me"),
  getUsers: () => API.request("/api/admin/users"),
  createUser: (d) => API.request("/api/admin/users", { method: "POST", body: JSON.stringify(d) }),
  updateUser: (id, d) => API.request(`/api/admin/users/${id}`, { method: "PUT", body: JSON.stringify(d) }),
  deleteUser: (id) => API.request(`/api/admin/users/${id}`, { method: "DELETE" }),
  getIntegrationConfigs: () => API.request("/api/integrations/configs"),
  updateIntegrationConfig: (key, d) =>
    API.request(`/api/integrations/configs/${key}`, { method: "PUT", body: JSON.stringify(d) }),
  getIntegrationLogs: () => API.request("/api/integrations/logs?limit=50"),
  testLine: (message) => API.request("/api/integrations/line/test", { method: "POST", body: JSON.stringify({ message }) }),
  sendIoTTelemetry: (d) => API.request("/api/integrations/iot/telemetry", { method: "POST", body: JSON.stringify(d) }),
  getWideIoTStatus: () => API.request("/api/integrations/wideiot/status"),
  sendWideIoTWebhook: (d, token = "") =>
    API.request("/api/integrations/wideiot/webhook" + (token ? `?token=${encodeURIComponent(token)}` : ""), {
      method: "POST",
      body: JSON.stringify(d),
    }),
  getERPCostSummary: () => API.request("/api/integrations/erp/cost-summary"),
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
  }, 3800);
}
