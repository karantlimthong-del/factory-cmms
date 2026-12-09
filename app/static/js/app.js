/* FactoryCore CMMS v2.0 — 7-Module SPA Controller (RBAC, QR Deep-Link, Andon Timer, Modals) */

const App = {
  view: "dashboard",
  subtabs: {
    "work-orders": "orders",
    assets: "list",
    "pm-plans": "schedules",
    "spare-parts": "parts",
    workforce: "techs",
    admin: "users",
  },
  filters: {
    "work-orders": { search: "", status: "", wo_type: "", priority: "" },
    assets: { search: "", status: "", criticality: "" },
    "spare-parts": { search: "", stock_status: "" },
  },
  currentUser: null,
  andonTimer: null,
  searchTimer: null,

  async init() {
    this.initTheme();
    applyStaticI18n();
    this.bindGlobalEvents();
    this.bindLoginEvents();

    const params = new URLSearchParams(window.location.search);
    const qrCode = params.get("qr");
    const viewParam = params.get("view");

    // Check strict Bearer session first
    const authenticated = await this.verifySession();

    if (authenticated) {
      this.showAppShell();
      if (viewParam && ["dashboard", "andon", "work-orders", "assets", "pm-plans", "spare-parts", "workforce", "admin"].includes(viewParam)) {
        await this.navigate(viewParam);
      } else {
        await this.navigate("dashboard");
      }
      if (qrCode) await this.openWorkRequestModal(qrCode);
      return;
    }

    // Allow Andon TV Board directly for wall monitors (/?view=andon)
    if (viewParam === "andon") {
      this.showAppShell();
      document.getElementById("currentUserName").textContent = "TV Display";
      document.getElementById("currentUserRole").textContent = "Guest";
      await this.navigate("andon");
      return;
    }

    // Otherwise display full-screen Login Page (with optional QR Quick Report overlay if ?qr= scanned!)
    this.showLoginScreen();
    if (qrCode) {
      await this.openWorkRequestModal(qrCode);
    }
  },

  /* ── Session, Login Screen & Logout ────────────────────────────────────── */
  async verifySession() {
    const token = localStorage.getItem("cmms_token");
    if (!token) return false;
    try {
      this.currentUser = await API.checkSession();
      document.getElementById("currentUserName").textContent = this.currentUser.username;
      document.getElementById("currentUserRole").textContent = this.currentUser.role;
      return true;
    } catch {
      localStorage.removeItem("cmms_token");
      this.currentUser = null;
      return false;
    }
  },

  showLoginScreen() {
    clearInterval(this.andonTimer);
    this.andonTimer = null;
    document.getElementById("appShell").hidden = true;
    document.getElementById("loginScreen").hidden = false;
    document.getElementById("loginError").hidden = true;
    setTimeout(() => document.getElementById("loginUsername")?.focus(), 50);
  },

  showAppShell() {
    document.getElementById("loginScreen").hidden = true;
    document.getElementById("appShell").hidden = false;
  },

  async signOut() {
    try { await API.logout(); } catch { /* ignore */ }
    localStorage.removeItem("cmms_token");
    localStorage.removeItem("cmms_demo_role");
    this.currentUser = null;
    this.closeModal();
    this.showLoginScreen();
    showToast(t("login.loggedOut"), "info");
  },

  bindLoginEvents() {
    const form = document.getElementById("mainLoginForm");
    const errBox = document.getElementById("loginError");
    const pwInput = document.getElementById("loginPassword");
    const pwToggle = document.getElementById("pwToggleBtn");

    pwToggle.onclick = () => {
      pwInput.type = pwInput.type === "password" ? "text" : "password";
    };

    document.getElementById("loginLangToggle").addEventListener("click", (e) => {
      const btn = e.target.closest(".lang-btn");
      if (btn?.dataset.lang) this.setLanguage(btn.dataset.lang);
    });

    document.getElementById("loginQuickReqBtn").onclick = () => this.openWorkRequestModal(null);
    document.getElementById("loginOpenAndonBtn").onclick = async () => {
      this.showAppShell();
      document.getElementById("currentUserName").textContent = "TV Display";
      document.getElementById("currentUserRole").textContent = "Guest";
      await this.navigate("andon");
    };

    form.onsubmit = async (e) => {
      e.preventDefault();
      errBox.hidden = true;
      const submitBtn = document.getElementById("loginSubmitBtn");
      submitBtn.disabled = true;
      try {
        const u = document.getElementById("loginUsername").value.trim();
        const p = document.getElementById("loginPassword").value;
        const r = await API.login(u, p);
        localStorage.setItem("cmms_token", r.access_token);
        this.currentUser = r.user;
        document.getElementById("currentUserName").textContent = r.user.username;
        document.getElementById("currentUserRole").textContent = r.user.role;
        this.showAppShell();
        showToast(`Welcome, ${r.user.full_name} (${r.user.role})`, "success");
        await this.navigate("dashboard");
      } catch (err) {
        errBox.textContent = err.message;
        errBox.hidden = false;
      } finally {
        submitBtn.disabled = false;
      }
    };
  },

  async loadCurrentUser() {
    await this.verifySession();
  },

  initTheme() {
    this.applyTheme(localStorage.getItem("cmms_theme") || "light");
  },

  applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("cmms_theme", theme);
    const sun = document.getElementById("themeIconSun");
    const moon = document.getElementById("themeIconMoon");
    if (sun && moon) {
      sun.hidden = theme !== "dark";
      moon.hidden = theme === "dark";
    }
  },

  setLanguage(lang) {
    currentLang = lang;
    localStorage.setItem("cmms_lang", lang);
    applyStaticI18n();
    this.updateHeaderTitle();
    if (!document.getElementById("appShell").hidden) {
      this.renderCurrentView(true);
    }
  },

  updateHeaderTitle() {
    const map = {
      dashboard: ["page.dashboard.title", "page.dashboard.sub"],
      andon: ["page.andon.title", "page.andon.sub"],
      "work-orders": ["page.workOrders.title", "page.workOrders.sub"],
      assets: ["page.assets.title", "page.assets.sub"],
      "pm-plans": ["page.pmPlans.title", "page.pmPlans.sub"],
      "spare-parts": ["page.spareParts.title", "page.spareParts.sub"],
      workforce: ["page.workforce.title", "page.workforce.sub"],
      admin: ["page.admin.title", "page.admin.sub"],
    };
    const [tk, sk] = map[this.view] || map.dashboard;
    document.getElementById("pageTitle").textContent = t(tk);
    document.getElementById("pageSubtitle").textContent = t(sk);
  },

  async navigate(view) {
    clearInterval(this.andonTimer);
    this.andonTimer = null;
    this.view = view;
    document.querySelectorAll(".nav-item").forEach((el) => el.classList.toggle("active", el.dataset.view === view));
    document.getElementById("sidebar").classList.remove("open");
    document.getElementById("sidebarBackdrop").classList.remove("open");
    this.updateHeaderTitle();
    await this.renderCurrentView(true);
    if (view === "andon") {
      this.andonTimer = setInterval(() => {
        if (this.view === "andon") this.renderCurrentView(false);
      }, 15000);
    }
  },

  async refreshBadges() {
    try {
      const d = await API.getDashboard();
      this._setBadge("badgeWO", d.work_orders.active_total + d.work_orders.pending_requests);
      this._setBadge("badgeAssets", d.assets.breakdown + d.assets.warning);
      this._setBadge("badgePM", d.reliability.pm_overdue_count);
      this._setBadge("badgeParts", d.inventory.low_stock_count + d.inventory.out_of_stock_count);
      this._setBadge("badgePermits", d.work_orders.pending_permits);
      return d;
    } catch {
      return null;
    }
  },

  _setBadge(id, count) {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = String(count || 0);
    el.hidden = !(count > 0);
  },

  async renderCurrentView(showSpinner = true) {
    const main = document.getElementById("mainContent");
    if (showSpinner) main.innerHTML = `<div class="loading-state"><div class="spinner"></div></div>`;
    try {
      if (this.view === "dashboard") {
        const d = await this.refreshBadges();
        if (d) main.innerHTML = Views.dashboard(d);
      } else if (this.view === "andon") {
        const [a] = await Promise.all([API.getAndon(), this.refreshBadges()]);
        main.innerHTML = Views.andon(a);
      } else if (this.view === "work-orders") {
        const f = this.filters["work-orders"];
        const [wos, reqs] = await Promise.all([API.getWorkOrders(f), API.getWorkRequests(), this.refreshBadges()]);
        main.innerHTML = Views.workOrdersView(this.subtabs["work-orders"], wos, reqs, f);
      } else if (this.view === "assets") {
        const f = this.filters.assets;
        const [list, tree] = await Promise.all([
          API.getAssets(f),
          this.subtabs.assets === "tree" ? API.getAssetHierarchy() : Promise.resolve([]),
          this.refreshBadges(),
        ]);
        main.innerHTML = Views.assetsView(this.subtabs.assets, list, tree, f);
      } else if (this.view === "pm-plans") {
        const [scheds, tpls, cal] = await Promise.all([
          API.getPMSchedules(),
          API.getPMTemplates(),
          this.subtabs["pm-plans"] === "calendar" ? API.getPMCalendar() : Promise.resolve({}),
          this.refreshBadges(),
        ]);
        main.innerHTML = Views.pmView(this.subtabs["pm-plans"], scheds, tpls, cal);
      } else if (this.view === "spare-parts") {
        const f = this.filters["spare-parts"];
        const [parts, whs, txs] = await Promise.all([
          API.getParts(f),
          API.getWarehouses(),
          this.subtabs["spare-parts"] === "ledger" ? API.getAllTransactions() : Promise.resolve([]),
          this.refreshBadges(),
        ]);
        main.innerHTML = Views.inventoryView(this.subtabs["spare-parts"], parts, whs, txs, f);
      } else if (this.view === "workforce") {
        const [techs, vendors, permits] = await Promise.all([
          API.getTechnicians(), API.getVendors(), API.getPermits(), this.refreshBadges(),
        ]);
        main.innerHTML = ViewsExt.workforceView(this.subtabs.workforce, techs, vendors, permits);
      } else if (this.view === "admin") {
        const [users, configs, logs, erp, assets] = await Promise.all([
          API.getUsers(), API.getIntegrationConfigs(), API.getIntegrationLogs(),
          API.getERPCostSummary(), API.getAssets(), this.refreshBadges(),
        ]);
        main.innerHTML = ViewsExt.adminView(this.subtabs.admin, users, configs, logs, erp, assets);
      }
      this.bindViewInputs();
    } catch (err) {
      main.innerHTML = `<div class="empty-state" style="color:var(--danger)">${esc(err.message)}</div>`;
      showToast(err.message, "error");
    }
  },

  /* ── Global Events ─────────────────────────────────────────────────────── */
  bindGlobalEvents() {
    document.getElementById("sidebarNav").addEventListener("click", (e) => {
      const btn = e.target.closest(".nav-item");
      if (btn?.dataset.view) this.navigate(btn.dataset.view);
    });
    document.getElementById("menuToggleBtn").onclick = () => {
      document.getElementById("sidebar").classList.add("open");
      document.getElementById("sidebarBackdrop").classList.add("open");
    };
    const closeMenu = () => {
      document.getElementById("sidebar").classList.remove("open");
      document.getElementById("sidebarBackdrop").classList.remove("open");
    };
    document.getElementById("sidebarCloseBtn").onclick = closeMenu;
    document.getElementById("sidebarBackdrop").onclick = closeMenu;

    document.getElementById("langToggle").addEventListener("click", (e) => {
      const btn = e.target.closest(".lang-btn");
      if (btn?.dataset.lang) this.setLanguage(btn.dataset.lang);
    });
    document.getElementById("themeToggleBtn").onclick = () => {
      const cur = document.documentElement.getAttribute("data-theme") || "light";
      this.applyTheme(cur === "dark" ? "light" : "dark");
    };
    document.getElementById("refreshBtn").onclick = () => this.renderCurrentView(true);
    document.getElementById("quickRequestBtn").onclick = () => this.openWorkRequestModal(null);
    document.getElementById("userSessionBtn").onclick = () => this.openAuthModal();
    document.getElementById("logoutBtn").onclick = () => this.signOut();

    document.getElementById("modalCloseBtn").onclick = () => this.closeModal();
    document.getElementById("modalOverlay").addEventListener("click", (e) => {
      if (e.target.id === "modalOverlay") this.closeModal();
    });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") this.closeModal(); });

    document.getElementById("mainContent").addEventListener("click", (e) => {
      const subBtn = e.target.closest(".subtab-btn");
      if (subBtn?.dataset.subtab) {
        this.subtabs[this.view] = subBtn.dataset.subtab;
        this.renderCurrentView(false);
        return;
      }
      const fTab = e.target.closest(".filter-tab");
      if (fTab) {
        if (fTab.dataset.filterGroup === "wo-status") {
          this.filters["work-orders"].status = fTab.dataset.val;
          this.renderCurrentView(false);
        }
        return;
      }
      const act = e.target.closest("[data-action]");
      if (act) this.handleAction(act.dataset.action, act.dataset.id ? Number(act.dataset.id) : null, act.dataset);
    });
  },

  bindViewInputs() {
    const deb = (fn) => { clearTimeout(this.searchTimer); this.searchTimer = setTimeout(fn, 240); };
    const bSearch = (id, key) => {
      const el = document.getElementById(id);
      if (el) el.oninput = () => { this.filters[key].search = el.value; deb(() => this.renderCurrentView(false)); };
    };
    const bSel = (id, key, field) => {
      const el = document.getElementById(id);
      if (el) el.onchange = () => { this.filters[key][field] = el.value; this.renderCurrentView(false); };
    };
    bSearch("woSearch", "work-orders"); bSel("woTypeFilter", "work-orders", "wo_type"); bSel("woPrioFilter", "work-orders", "priority");
    bSearch("assetSearch", "assets"); bSel("assetCritFilter", "assets", "criticality"); bSel("assetStatusFilter", "assets", "status");
    bSearch("partSearch", "spare-parts"); bSel("partStatusFilter", "spare-parts", "stock_status");
  },

  async handleAction(action, id, ds = {}) {
    try {
      switch (action) {
        case "nav": await this.navigate(ds.view); break;
        case "open-requests-tab": this.subtabs["work-orders"] = "requests"; await this.navigate("work-orders"); break;
        case "export-xlsx": API.downloadExcel(ds.module); break;
        case "toggle-fullscreen":
          if (!document.fullscreenElement) document.documentElement.requestFullscreen?.();
          else document.exitFullscreen?.();
          break;

        // M1 Assets & Locations
        case "new-location": await this.openLocationForm(); break;
        case "new-asset": await this.openAssetForm(null); break;
        case "edit-asset": await this.openAssetForm(await API.getAsset(id)); break;
        case "view-asset": await this.openAssetDetail(id); break;
        case "qr-asset": await this.openQRModal(id); break;
        case "delete-asset":
          if (confirm(t("action.confirmDelete"))) { await API.deleteAsset(id); showToast(t("msg.deleted"), "success"); await this.renderCurrentView(true); }
          break;

        // M2 Work Requests & Orders
        case "new-req": await this.openWorkRequestModal(null); break;
        case "convert-req": await this.openConvertRequestModal(id); break;
        case "reject-req": await API.rejectWorkRequest(id); showToast("Request rejected", "info"); await this.renderCurrentView(true); break;
        case "new-wo": await this.openWorkOrderForm(); break;
        case "open-wo": await this.openWorkOrderDetail(id); break;
        case "print-wo": await this.printWorkOrder(id); break;
        case "delete-wo":
          if (confirm(t("action.confirmDelete"))) { await API.deleteWorkOrder(id); showToast(t("msg.deleted"), "success"); await this.renderCurrentView(true); }
          break;

        // M3 PM & Scheduling
        case "new-pm-tpl": this.openPMTemplateForm(); break;
        case "new-pm-sched": await this.openPMScheduleForm(); break;
        case "trigger-pm": {
          const r = await API.triggerPM(id);
          showToast(`Triggered ${r.wo_type} Work Order: ${r.wo_number}`, "success");
          await this.renderCurrentView(true);
          break;
        }
        case "run-pm-triggers": {
          const r = await API.runPMTriggers();
          showToast(`Auto-trigger engine created ${r.generated_count} Work Order(s)`, r.generated_count > 0 ? "success" : "info");
          await this.renderCurrentView(true);
          break;
        }
        case "delete-pm-tpl":
          if (confirm(t("action.confirmDelete"))) { await API.deletePMTemplate(id); showToast(t("msg.deleted"), "success"); await this.renderCurrentView(true); }
          break;
        case "delete-pm-sched":
          if (confirm(t("action.confirmDelete"))) { await API.deletePMSchedule(id); showToast(t("msg.deleted"), "success"); await this.renderCurrentView(true); }
          break;

        // M4 Inventory
        case "new-part": await this.openPartForm(); break;
        case "new-wh": this.openWarehouseForm(); break;
        case "part-tx": await this.openPartTxModal(id); break;
        case "view-part": await this.openPartDetail(id); break;
        case "delete-part":
          if (confirm(t("action.confirmDelete"))) { await API.deletePart(id); showToast(t("msg.deleted"), "success"); await this.renderCurrentView(true); }
          break;

        // M5 Workforce
        case "new-tech": this.openTechForm(); break;
        case "delete-tech":
          if (confirm(t("action.confirmDelete"))) { await API.deleteTechnician(id); showToast(t("msg.deleted"), "success"); await this.renderCurrentView(true); }
          break;
        case "new-vendor": this.openVendorForm(); break;
        case "delete-vendor":
          if (confirm(t("action.confirmDelete"))) { await API.deleteVendor(id); showToast(t("msg.deleted"), "success"); await this.renderCurrentView(true); }
          break;
        case "new-permit": await this.openPermitForm(); break;
        case "permit-status":
          await API.updatePermitStatus(id, ds.status);
          showToast(`Permit moved to ${ds.status}`, "success");
          await this.renderCurrentView(true);
          break;

        // M7 Admin & Integrations
        case "new-user": this.openUserForm(); break;
        case "edit-user": {
          const users = await API.getUsers();
          const u = users.find((x) => x.user_id === id);
          if (u) this.openEditUserModal(u);
          break;
        }
        case "delete-user":
          if (confirm(t("action.confirmDelete"))) { await API.deleteUser(id); showToast(t("msg.deleted"), "success"); await this.renderCurrentView(true); }
          break;
        case "save-line-cfg": {
          const f = document.getElementById("lineCfgForm");
          await API.updateIntegrationConfig("line_messaging", {
            is_enabled: f.querySelector('[name="is_enabled"]').checked,
            config_value: {
              channel_access_token: f.querySelector('[name="channel_access_token"]').value.trim(),
              target_id: f.querySelector('[name="target_id"]').value.trim(),
            },
          });
          showToast(t("msg.saved"), "success");
          break;
        }
        case "send-line-test": {
          const msg = document.getElementById("lineTestMsg").value;
          const r = await API.testLine(msg);
          showToast(`LINE Test [${r.status}]: ${r.detail}`, r.status === "Failed" ? "error" : "success");
          await this.renderCurrentView(false);
          break;
        }
        case "send-iot-sim": {
          const f = document.getElementById("iotSimForm");
          const fd = new FormData(f);
          const payload = {
            asset_code: fd.get("asset_code"),
            meter_type: fd.get("meter_type"),
            value: Number(fd.get("value")),
            unit: fd.get("unit"),
            source: "Web-IoT-Simulator",
          };
          const r = await API.sendIoTTelemetry(payload);
          const trigMsg = r.triggered_work_orders.length
            ? ` → AUTO-TRIGGERED: ${r.triggered_work_orders.map((w) => w.wo_number).join(", ")}`
            : " (within threshold)";
          showToast(`Telemetry OK: ${r.asset_code} ${r.meter_type}=${r.current_reading} ${r.unit}${trigMsg}`, r.triggered_work_orders.length ? "warning" : "success");
          await this.renderCurrentView(false);
          break;
        }
        case "save-erp-cfg": {
          const f = document.getElementById("erpCfgForm");
          await API.updateIntegrationConfig("erp_webhook", {
            is_enabled: f.querySelector('[name="is_enabled"]').checked,
            config_value: {
              webhook_url: f.querySelector('[name="webhook_url"]').value.trim(),
              api_key: f.querySelector('[name="api_key"]').value.trim(),
            },
          });
          showToast(t("msg.saved"), "success");
          break;
        }
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  },

  /* ── Modal Helpers ─────────────────────────────────────────────────────── */
  openModal({ title, subtitle = "", body = "", footer = "", size = "" }) {
    document.getElementById("modalDialog").className = `modal-dialog ${size}`;
    document.getElementById("modalTitle").textContent = title;
    document.getElementById("modalSubtitle").textContent = subtitle;
    document.getElementById("modalBody").innerHTML = body;
    document.getElementById("modalFooter").innerHTML = footer;
    document.getElementById("modalOverlay").hidden = false;
  },
  closeModal() { document.getElementById("modalOverlay").hidden = true; },

  /* ── MODULE 7: ACCOUNT PROFILE & CHANGE PASSWORD MODAL ─────────────────── */
  openAuthModal() {
    const u = this.currentUser;
    const perms = (u?.permissions || []).map((p) => `<span class="pill pill-info" style="font-size:11px">${esc(p)}</span>`).join(" ");
    this.openModal({
      title: "🛡 บัญชีผู้ใช้งานและเปลี่ยนรหัสผ่าน (Account & Password)",
      subtitle: u ? `${u.full_name} (${u.username}) — Role: ${u.role}` : "Guest Display Mode (Not Signed In)",
      size: "modal-sm",
      body: `
        <div class="detail-section">
          <div class="detail-section-title">Granted RBAC Permissions</div>
          <div style="display:flex;gap:5px;flex-wrap:wrap">${perms || `<span style="color:var(--text-muted)">Read-only Guest / Public QR Access</span>`}</div>
        </div>
        ${
          u
            ? `<form id="changePwForm" class="detail-section" style="margin-bottom:0">
                 <div class="detail-section-title">เปลี่ยนรหัสผ่าน (Change Password)</div>
                 <div class="form-grid">
                   <div class="form-field full">
                     <label class="form-label">รหัสผ่านปัจจุบัน (Current Password) *</label>
                     <input type="password" name="current_password" class="input" required />
                   </div>
                   <div class="form-field full">
                     <label class="form-label">รหัสผ่านใหม่ (New Password, อย่างน้อย 6 ตัวอักษร) *</label>
                     <input type="password" name="new_password" class="input" minlength="6" required />
                   </div>
                   <div class="form-field full">
                     <button type="submit" class="btn btn-primary btn-sm">🔑 บันทึกรหัสผ่านใหม่</button>
                   </div>
                 </div>
               </form>`
            : ""
        }
      `,
      footer: `
        <button class="btn btn-secondary" id="authCancel">Close</button>
        <button class="btn btn-danger" id="authSignOutBtn">⎋ ${esc(t("action.logout"))}</button>
      `,
    });
    document.getElementById("authCancel").onclick = () => this.closeModal();
    document.getElementById("authSignOutBtn").onclick = () => this.signOut();
    const pwForm = document.getElementById("changePwForm");
    if (pwForm) {
      pwForm.onsubmit = async (e) => {
        e.preventDefault();
        if (!pwForm.reportValidity()) return;
        const fd = new FormData(pwForm);
        try {
          await API.changePassword(fd.get("current_password"), fd.get("new_password"));
          showToast("เปลี่ยนรหัสผ่านเรียบร้อยแล้ว (Password updated)", "success");
          pwForm.reset();
        } catch (err) {
          showToast(err.message, "error");
        }
      };
    }
  },

  /* ── MODULE 1 MODALS: LOCATION, ASSET, QR TAG, DETAIL (BOM & METERS) ───── */
  async openLocationForm() {
    const locs = await API.getLocations();
    this.openModal({
      title: t("action.newLocation"),
      size: "modal-sm",
      body: `
        <form id="locForm" class="form-grid">
          <div class="form-field"><label class="form-label">Code *</label><input name="location_code" class="input" required placeholder="LINE-D" /></div>
          <div class="form-field"><label class="form-label">Type</label><select name="location_type" class="select"><option>Site</option><option>Area</option><option selected>Line</option></select></div>
          <div class="form-field full"><label class="form-label">Parent Location</label>
            <select name="parent_location_id" class="select"><option value="">(Top-Level Site)</option>${locs.map((l) => `<option value="${l.location_id}">${esc(l.location_code)} — ${esc(l.name)}</option>`).join("")}</select>
          </div>
          <div class="form-field full"><label class="form-label">Name (EN) *</label><input name="name" class="input" required /></div>
          <div class="form-field full"><label class="form-label">Name (TH)</label><input name="name_th" class="input" /></div>
          <div class="form-field full"><label class="form-label">Cost Center (ERP)</label><input name="cost_center" class="input" placeholder="CC-1400" /></div>
        </form>`,
      footer: `<button class="btn btn-secondary" id="lcC">Cancel</button><button class="btn btn-primary" id="lcS">Save</button>`,
    });
    document.getElementById("lcC").onclick = () => this.closeModal();
    document.getElementById("lcS").onclick = async () => {
      const f = document.getElementById("locForm");
      if (!f.reportValidity()) return;
      const d = Object.fromEntries(new FormData(f).entries());
      d.parent_location_id = d.parent_location_id ? Number(d.parent_location_id) : null;
      await API.createLocation(d);
      showToast(t("msg.saved"), "success");
      this.closeModal();
      await this.renderCurrentView(true);
    };
  },

  async openAssetForm(asset) {
    const isEdit = Boolean(asset);
    const [locs, allAssets] = await Promise.all([API.getLocations(), API.getAssets()]);
    if (!locs.length) {
      showToast("กรุณาเพิ่มสถานที่/สายการผลิต (Location) อย่างน้อย 1 รายการก่อนเพิ่มเครื่องจักร", "warning");
      return this.openLocationForm();
    }
    this.openModal({
      title: isEdit ? `Edit Asset: ${asset.asset_code}` : t("action.newAsset"),
      body: `
        <form id="assetForm" class="form-grid">
          <div class="form-field"><label class="form-label">Asset Code *</label><input name="asset_code" class="input" required value="${esc(asset?.asset_code || "")}" placeholder="PRESS-001" /></div>
          <div class="form-field"><label class="form-label">Level (ISO 14224)</label>
            <select name="asset_level" class="select">${["Machine", "Sub-assembly", "Component"].map((l) => `<option ${asset?.asset_level === l ? "selected" : ""}>${l}</option>`).join("")}</select>
          </div>
          <div class="form-field"><label class="form-label">Name (EN) *</label><input name="name" class="input" required value="${esc(asset?.name || "")}" /></div>
          <div class="form-field"><label class="form-label">Name (TH)</label><input name="name_th" class="input" value="${esc(asset?.name_th || "")}" /></div>
          <div class="form-field"><label class="form-label">Location *</label>
            <select name="location_id" class="select">${locs.map((l) => `<option value="${l.location_id}" ${asset?.location_id === l.location_id ? "selected" : ""}>${esc(l.location_code)} — ${esc(l.name)}</option>`).join("")}</select>
          </div>
          <div class="form-field"><label class="form-label">Parent Asset (for Sub-assembly)</label>
            <select name="parent_asset_id" class="select"><option value="">(None - Top Machine)</option>${allAssets.filter((x) => !asset || x.asset_id !== asset.asset_id).map((x) => `<option value="${x.asset_id}" ${asset?.parent_asset_id === x.asset_id ? "selected" : ""}>${esc(x.asset_code)} — ${esc(x.name)}</option>`).join("")}</select>
          </div>
          <div class="form-field"><label class="form-label">Criticality Matrix (A/B/C)</label>
            <select name="criticality" class="select">${["A", "B", "C"].map((c) => `<option value="${c}" ${(asset?.criticality || "B") === c ? "selected" : ""}>Class ${c}</option>`).join("")}</select>
          </div>
          <div class="form-field"><label class="form-label">Status</label>
            <select name="status" class="select">${["Running", "Warning", "Under Maintenance", "Breakdown", "Decommissioned"].map((s) => `<option ${asset?.status === s ? "selected" : ""}>${s}</option>`).join("")}</select>
          </div>
          <div class="form-field"><label class="form-label">Category</label><input name="category" class="input" value="${esc(asset?.category || "Machinery")}" /></div>
          <div class="form-field"><label class="form-label">Manufacturer / Model</label><input name="manufacturer" class="input" value="${esc(asset?.manufacturer || "")}" /></div>
          <div class="form-field"><label class="form-label">Serial #</label><input name="serial_number" class="input" value="${esc(asset?.serial_number || "")}" /></div>
          <div class="form-field"><label class="form-label">Manual / Drawing URL</label><input name="manual_url" class="input" value="${esc(asset?.manual_url || "")}" placeholder="https://..." /></div>
          <div class="form-field"><label class="form-label">Install Date</label><input name="install_date" type="date" class="input" value="${esc(asset?.install_date || "")}" /></div>
          <div class="form-field"><label class="form-label">Warranty Expiry</label><input name="warranty_expiry" type="date" class="input" value="${esc(asset?.warranty_expiry || "")}" /></div>
        </form>`,
      footer: `<button class="btn btn-secondary" id="asC">Cancel</button><button class="btn btn-primary" id="asS">Save</button>`,
    });
    document.getElementById("asC").onclick = () => this.closeModal();
    document.getElementById("asS").onclick = async () => {
      const f = document.getElementById("assetForm");
      if (!f.reportValidity()) return;
      const d = Object.fromEntries(new FormData(f).entries());
      d.location_id = Number(d.location_id);
      d.parent_asset_id = d.parent_asset_id ? Number(d.parent_asset_id) : null;
      if (isEdit) await API.updateAsset(asset.asset_id, d);
      else await API.createAsset(d);
      showToast(t("msg.saved"), "success");
      this.closeModal();
      await this.renderCurrentView(true);
    };
  },

  async openQRModal(assetId) {
    const a = await API.getAsset(assetId);
    const qrUrl = `/api/assets/${assetId}/qr.svg`;
    const scanTarget = `${window.location.origin}/?qr=${a.asset_code}`;
    this.openModal({
      title: `QR Asset Tag: ${a.asset_code}`,
      subtitle: localizedName(a.name, a.name_th),
      size: "modal-sm",
      body: `
        <div class="qr-preview-box">
          <div style="font-weight:800;font-size:16px">${esc(a.asset_code)} · Class ${esc(a.criticality)}</div>
          <img src="${qrUrl}" alt="QR Code ${esc(a.asset_code)}" style="width:190px;height:190px" />
          <div style="font-size:13px;font-weight:600">${esc(localizedName(a.name, a.name_th))}</div>
          <div style="font-size:11px;color:#475569">${esc(a.location_name)} (CC: ${esc(a.cost_center)})</div>
          <div style="font-size:10.5px;color:#64748b;word-break:break-all">${esc(scanTarget)}</div>
        </div>`,
      footer: `
        <button class="btn btn-warning" id="qrTestScanBtn">⚡ เปิดฟอร์มแจ้งซ่อม (Open WR)</button>
        <button class="btn btn-secondary" id="qrPrintBtn">🖨 Print Tag</button>
        <button class="btn btn-primary" id="qrCloseBtn">Close</button>
      `,
    });
    document.getElementById("qrCloseBtn").onclick = () => this.closeModal();
    document.getElementById("qrTestScanBtn").onclick = () => this.openWorkRequestModal(a.asset_code);
    document.getElementById("qrPrintBtn").onclick = () => {
      document.getElementById("printSheet").innerHTML = `
        <div style="border:2px solid #0f172a;padding:18px;width:320px;text-align:center">
          <h3 style="margin:0 0 6px">FACTORYCORE CMMS ASSET TAG</h3>
          <div style="font-size:18pt;font-weight:800">${esc(a.asset_code)} (Class ${esc(a.criticality)})</div>
          <img src="${qrUrl}" style="width:200px;height:200px;margin:8px 0" />
          <div style="font-weight:700">${esc(a.name)}</div>
          <div>${esc(a.name_th)}</div>
          <div style="font-size:9pt;margin-top:6px">Scan QR to Report Breakdown / สแกนแจ้งซ่อม</div>
        </div>`;
      window.print();
    };
  },

  async openAssetDetail(assetId) {
    const [a, parts] = await Promise.all([API.getAsset(assetId), API.getParts()]);
    const meterRows = (a.meters || [])
      .map(
        (m) => `
      <tr>
        <td><strong>${esc(m.meter_type)}</strong></td>
        <td><input type="number" step="0.1" class="input" style="width:110px" id="mVal_${m.meter_id}" value="${m.current_reading}" /> ${esc(m.unit)}</td>
        <td>${esc(m.updated_at.replace("T", " "))}</td>
        <td style="text-align:right"><button class="btn btn-primary btn-xs" data-save-meter="${m.meter_id}">Update</button></td>
      </tr>`
      )
      .join("");
    const bomRows = (a.bom || [])
      .map(
        (b) => `
      <tr>
        <td><span class="mono-code">${esc(b.part_number)}</span></td>
        <td>${esc(localizedName(b.part_name, b.part_name_th))}</td>
        <td>${b.quantity_required} ${esc(b.uom)}</td>
        <td>Avail: ${fmtNum(b.qty_available, 1)}</td>
        <td style="text-align:right"><button class="btn btn-ghost btn-xs" data-del-bom="${b.bom_id}">✕</button></td>
      </tr>`
      )
      .join("");

    this.openModal({
      title: `${a.asset_code} — ${localizedName(a.name, a.name_th)}`,
      subtitle: `${a.location_name} · CC: ${a.cost_center} · Level: ${a.asset_level}`,
      size: "modal-lg",
      body: `
        <div style="display:flex;gap:8px;align-items:center;margin-bottom:12px;flex-wrap:wrap">
          ${Views.badgeCrit(a.criticality)} ${Views.badgeAssetStatus(a.status)}
          ${a.manual_url ? `<a href="${esc(a.manual_url)}" target="_blank" class="btn btn-secondary btn-xs">📄 Manual / Drawing</a>` : ""}
        </div>
        <div class="detail-section">
          <div class="detail-section-title"><span>Asset Meters & Sensors (Updating evaluates Meter/PdM Triggers)</span></div>
          <table class="data-table">
            <thead><tr><th>Meter Type</th><th>Current Reading</th><th>Updated</th><th></th></tr></thead>
            <tbody>${meterRows || `<tr><td colspan="4">-</td></tr>`}</tbody>
          </table>
        </div>
        <div class="detail-section">
          <div class="detail-section-title"><span>Asset BOM (Bill of Materials)</span></div>
          <div style="display:flex;gap:8px;margin-bottom:10px">
            <select id="bomPartSel" class="select" style="flex:1">${parts.map((p) => `<option value="${p.part_id}">${esc(p.part_number)} — ${esc(p.name)}</option>`).join("")}</select>
            <input id="bomQty" type="number" min="1" value="1" class="input" style="width:75px" />
            <button class="btn btn-success btn-sm" id="addBomBtn">+ Add to BOM</button>
          </div>
          <table class="data-table">
            <thead><tr><th>Part #</th><th>Name</th><th>Req Qty</th><th>Warehouse</th><th></th></tr></thead>
            <tbody>${bomRows || `<tr><td colspan="5">-</td></tr>`}</tbody>
          </table>
        </div>
        <div class="detail-section" style="margin-bottom:0">
          <div class="detail-section-title">Maintenance History (${(a.work_orders || []).length} WOs)</div>
          <table class="data-table">
            <thead><tr><th>WO #</th><th>Title</th><th>Type</th><th>Status</th><th style="text-align:right">Cost</th></tr></thead>
            <tbody>${(a.work_orders || []).map((w) => `<tr><td><span class="mono-code">${esc(w.wo_number)}</span></td><td>${esc(w.title)}</td><td>${Views.badgeWOType(w.wo_type)}</td><td>${Views.badgeWOStatus(w.status)}</td><td style="text-align:right">${fmtMoney(w.total_cost)}</td></tr>`).join("") || `<tr><td colspan="5">-</td></tr>`}</tbody>
          </table>
        </div>`,
      footer: `<button class="btn btn-secondary" id="adQR">📱 QR Tag</button><button class="btn btn-primary" id="adClose">Close</button>`,
    });
    document.getElementById("adClose").onclick = () => this.closeModal();
    document.getElementById("adQR").onclick = () => this.openQRModal(assetId);
    document.querySelectorAll("[data-save-meter]").forEach((btn) => {
      btn.onclick = async () => {
        const mid = Number(btn.dataset.saveMeter);
        const val = Number(document.getElementById(`mVal_${mid}`).value);
        const r = await API.updateMeterReading(mid, val);
        const msg = r.triggered_work_orders?.length ? `Meter updated + Auto-triggered: ${r.triggered_work_orders.map((w) => w.wo_number).join(", ")}` : "Meter updated";
        showToast(msg, r.triggered_work_orders?.length ? "warning" : "success");
        await this.openAssetDetail(assetId);
      };
    });
    document.getElementById("addBomBtn").onclick = async () => {
      await API.addAssetBOM(assetId, { part_id: Number(document.getElementById("bomPartSel").value), quantity_required: Number(document.getElementById("bomQty").value) });
      showToast("Added to Asset BOM", "success");
      await this.openAssetDetail(assetId);
    };
    document.querySelectorAll("[data-del-bom]").forEach((btn) => {
      btn.onclick = async () => {
        await API.deleteAssetBOM(assetId, Number(btn.dataset.delBom));
        await this.openAssetDetail(assetId);
      };
    });
  },

  /* ── MODULE 2 MODALS: WORK REQUEST (QR), CONVERT, CREATE WO, DETAIL WO ─── */
  async openWorkRequestModal(qrAssetCode = null) {
    const assets = await API.getAssets();
    if (!assets.length) {
      showToast("ยังไม่มีข้อมูลเครื่องจักรในระบบ กรุณาเพิ่มเครื่องจักรในเมนู M1 ก่อน", "warning");
      return;
    }
    let matched = qrAssetCode ? assets.find((a) => a.asset_code.toUpperCase() === qrAssetCode.toUpperCase()) : null;
    this.openModal({
      title: qrAssetCode ? `📱 QR Quick Breakdown Report: ${qrAssetCode}` : `⚡ ${t("action.quickReq")}`,
      subtitle: "Simple shop-floor form — no complex login required",
      size: "modal-sm",
      body: `
        <form id="wrForm" class="form-grid">
          <div class="form-field full"><label class="form-label">Machine / Asset *</label>
            <select name="asset_id" class="select" required>
              ${assets.map((a) => `<option value="${a.asset_id}" ${matched?.asset_id === a.asset_id ? "selected" : ""}>${esc(a.asset_code)} [Class ${a.criticality}] — ${esc(localizedName(a.name, a.name_th))}</option>`).join("")}
            </select>
          </div>
          <div class="form-field"><label class="form-label">Requester Name</label><input name="requester_name" class="input" value="${esc(this.currentUser?.full_name || "Operator")}" /></div>
          <div class="form-field"><label class="form-label">Priority</label>
            <select name="priority" class="select">${["Critical", "High", "Medium", "Low"].map((p) => `<option ${p === "High" ? "selected" : ""}>${p}</option>`).join("")}</select>
          </div>
          <div class="form-field full"><label class="form-label">Symptom / Problem Observed *</label><textarea name="symptom" class="textarea" required placeholder="Describe abnormal sound, leak, alarm code..."></textarea></div>
        </form>`,
      footer: `<button class="btn btn-secondary" id="wrC">Cancel</button><button class="btn btn-warning" id="wrS">Submit Request</button>`,
    });
    document.getElementById("wrC").onclick = () => this.closeModal();
    document.getElementById("wrS").onclick = async () => {
      const f = document.getElementById("wrForm");
      if (!f.reportValidity()) return;
      const d = Object.fromEntries(new FormData(f).entries());
      d.asset_id = Number(d.asset_id);
      const r = await API.createWorkRequest(d);
      showToast(`Work Request submitted: ${r.request_number}`, "success");
      this.closeModal();
      if (!document.getElementById("appShell").hidden) {
        await this.renderCurrentView(true);
      }
    };
  },

  async openConvertRequestModal(reqId) {
    const techs = await API.getTechnicians();
    this.openModal({
      title: "Approve Request & Convert to Work Order",
      size: "modal-sm",
      body: `
        <form id="convForm" class="form-grid">
          <div class="form-field full"><label class="form-label">Assign Technician</label>
            <select name="assigned_tech_id" class="select"><option value="">(Approve Only — Unassigned)</option>${techs.map((tc) => `<option value="${tc.tech_id}">${esc(tc.full_name)} (${esc((tc.skills || []).join(", "))})</option>`).join("")}</select>
          </div>
          <div class="form-field"><label class="form-label">WO Type</label><select name="wo_type" class="select"><option>CM</option><option>PM</option><option>PdM</option></select></div>
          <div class="form-field"><label class="form-label">Due Date</label><input name="due_date" type="date" class="input" value="${new Date().toISOString().slice(0, 10)}" /></div>
        </form>`,
      footer: `<button class="btn btn-secondary" id="cvC">Cancel</button><button class="btn btn-success" id="cvS">Approve & Create WO</button>`,
    });
    document.getElementById("cvC").onclick = () => this.closeModal();
    document.getElementById("cvS").onclick = async () => {
      const d = Object.fromEntries(new FormData(document.getElementById("convForm")).entries());
      d.assigned_tech_id = d.assigned_tech_id ? Number(d.assigned_tech_id) : null;
      const r = await API.convertWorkRequest(reqId, d);
      showToast(`Created Work Order ${r.wo_number}`, "success");
      this.closeModal();
      await this.renderCurrentView(true);
    };
  },

  async openWorkOrderForm() {
    const [assets, techs, vendors] = await Promise.all([API.getAssets(), API.getTechnicians(), API.getVendors()]);
    if (!assets.length) {
      showToast("กรุณาเพิ่มเครื่องจักรในเมนู M1: Assets ก่อนสร้างใบสั่งงาน", "warning");
      return;
    }
    this.openModal({
      title: t("action.newWO"),
      body: `
        <form id="woNewForm" class="form-grid">
          <div class="form-field full"><label class="form-label">Title *</label><input name="title" class="input" required /></div>
          <div class="form-field"><label class="form-label">Asset *</label><select name="asset_id" class="select">${assets.map((a) => `<option value="${a.asset_id}">${esc(a.asset_code)} — ${esc(localizedName(a.name, a.name_th))}</option>`).join("")}</select></div>
          <div class="form-field"><label class="form-label">Type</label><select name="wo_type" class="select"><option>CM</option><option>PM</option><option>PdM</option></select></div>
          <div class="form-field"><label class="form-label">Priority</label><select name="priority" class="select"><option>Critical</option><option selected>High</option><option>Medium</option><option>Low</option></select></div>
          <div class="form-field"><label class="form-label">Due Date</label><input name="due_date" type="date" class="input" value="${new Date().toISOString().slice(0, 10)}" /></div>
          <div class="form-field"><label class="form-label">Assign Technician</label><select name="assigned_tech_id" class="select"><option value="">(Unassigned)</option>${techs.map((tc) => `<option value="${tc.tech_id}">${esc(tc.full_name)}</option>`).join("")}</select></div>
          <div class="form-field"><label class="form-label">External Vendor</label><select name="vendor_id" class="select"><option value="">(In-House)</option>${vendors.map((v) => `<option value="${v.vendor_id}">${esc(v.company_name)}</option>`).join("")}</select></div>
          <div class="form-field full"><label class="form-label">Description</label><textarea name="description" class="textarea"></textarea></div>
        </form>`,
      footer: `<button class="btn btn-secondary" id="wnC">Cancel</button><button class="btn btn-primary" id="wnS">Create WO</button>`,
    });
    document.getElementById("wnC").onclick = () => this.closeModal();
    document.getElementById("wnS").onclick = async () => {
      const f = document.getElementById("woNewForm");
      if (!f.reportValidity()) return;
      const d = Object.fromEntries(new FormData(f).entries());
      d.asset_id = Number(d.asset_id);
      d.assigned_tech_id = d.assigned_tech_id ? Number(d.assigned_tech_id) : null;
      d.vendor_id = d.vendor_id ? Number(d.vendor_id) : null;
      await API.createWorkOrder(d);
      showToast(t("msg.saved"), "success");
      this.closeModal();
      await this.renderCurrentView(true);
    };
  },

  async openWorkOrderDetail(woId) {
    const [wo, techs, parts, whs] = await Promise.all([
      API.getWorkOrder(woId), API.getTechnicians(), API.getParts(), API.getWarehouses(),
    ]);
    const states = ["Requested", "Approved", "Assigned", "In Progress", "On Hold", "Completed", "Closed"];
    let selStatus = wo.status;
    const locked = wo.status === "Closed";

    const taskRows = (wo.tasks || [])
      .map(
        (tk) => `
      <tr>
        <td>${tk.step_no}</td>
        <td>
          <strong>${esc(tk.description)}</strong>
          ${tk.min_standard != null || tk.max_standard != null ? `<div class="cell-sub">Std: ${tk.min_standard ?? "-"} to ${tk.max_standard ?? "-"}</div>` : ""}
          ${tk.auto_cm_wo_number ? `<span class="pill pill-red" style="margin-top:3px">Auto-CM: ${esc(tk.auto_cm_wo_number)}</span>` : ""}
        </td>
        <td><input class="input" style="width:110px" id="tkVal_${tk.task_id}" value="${esc(tk.input_value)}" placeholder="${esc(tk.input_type)}" /></td>
        <td><label class="checkbox-row"><input type="checkbox" id="tkAbn_${tk.task_id}" ${tk.is_abnormal ? "checked" : ""} /> Fail</label></td>
        <td><label class="checkbox-row"><input type="checkbox" id="tkDone_${tk.task_id}" ${tk.is_completed ? "checked" : ""} /> Done</label></td>
        <td><button type="button" class="btn btn-primary btn-xs" data-save-task="${tk.task_id}">Save</button></td>
      </tr>`
      )
      .join("");

    const laborRows = (wo.labor_logs || [])
      .map(
        (l) => `
      <tr>
        <td>${esc(l.tech_name)}</td>
        <td>${l.hours_worked}h @ ${fmtMoney(l.hourly_rate_snapshot)}/h</td>
        <td style="font-weight:700">${fmtMoneyExact(l.cost)}</td>
        <td>${esc(l.notes || "-")}</td>
        <td>${!locked ? `<button type="button" class="btn btn-ghost btn-xs" data-del-labor="${l.log_id}">✕</button>` : ""}</td>
      </tr>`
      )
      .join("");

    const partTxRows = (wo.part_transactions || [])
      .map(
        (p) => `
      <tr>
        <td><span class="pill ${p.tx_type === "Issue" ? "pill-red" : p.tx_type === "Return" ? "pill-green" : "pill-blue"}">${esc(p.tx_type)}</span></td>
        <td><span class="mono-code">${esc(p.part_number)}</span> ${esc(p.part_name)}</td>
        <td>${p.qty} ${esc(p.uom)}</td>
        <td style="text-align:right">${fmtMoneyExact(p.total_cost)}</td>
      </tr>`
      )
      .join("");

    this.openModal({
      title: `${wo.wo_number} — ${wo.title}`,
      subtitle: `${wo.asset_code} (${wo.location_name} · CC: ${wo.cost_center}) | Total Cost: ${fmtMoneyExact(wo.total_cost)}`,
      size: "modal-lg",
      body: `
        <div class="stepper" id="woStepper">
          ${states.map((s) => `<button type="button" class="step-btn ${selStatus === s ? "active" : ""}" data-step="${s}">${esc(t(`woStatus.${s}`))}</button>`).join("")}
        </div>
        <form id="woDetailForm" class="form-grid-3" style="margin-bottom:14px">
          <div class="form-field"><label class="form-label">Assigned Technician</label>
            <select name="assigned_tech_id" class="select"><option value="">(Unassigned)</option>${techs.map((tc) => `<option value="${tc.tech_id}" ${wo.assigned_tech_id === tc.tech_id ? "selected" : ""}>${esc(tc.full_name)}</option>`).join("")}</select>
          </div>
          <div class="form-field"><label class="form-label">Downtime Start</label><input name="downtime_start" class="input" value="${esc(wo.downtime_start)}" placeholder="YYYY-MM-DDTHH:MM:SS" /></div>
          <div class="form-field"><label class="form-label">Downtime End</label><input name="downtime_end" class="input" value="${esc(wo.downtime_end)}" placeholder="YYYY-MM-DDTHH:MM:SS" /></div>
          <div class="form-field"><label class="form-label">RCA: Problem Code</label><input name="problem_code" class="input" value="${esc(wo.problem_code)}" placeholder="HYD-PRESS-LOW" /></div>
          <div class="form-field"><label class="form-label">RCA: Cause Code</label><input name="cause_code" class="input" value="${esc(wo.cause_code)}" placeholder="VALVE-CONTAM" /></div>
          <div class="form-field"><label class="form-label">RCA: Action Code</label><input name="action_code" class="input" value="${esc(wo.action_code)}" placeholder="REPLACE-VALVE" /></div>
          <div class="form-field full"><label class="form-label">Resolution Summary</label><textarea name="resolution" class="textarea" style="min-height:50px">${esc(wo.resolution)}</textarea></div>
          <div class="form-field full"><label class="checkbox-row"><input type="checkbox" name="sync_asset_status" checked /> Sync Asset Operational Status automatically</label></div>
        </form>

        <div class="detail-section">
          <div class="detail-section-title"><span>Checklist Tasks (Fail on PM/PdM triggers Auto-CM Work Order!)</span></div>
          <table class="data-table">
            <thead><tr><th>#</th><th>Task</th><th>Value</th><th>Abnormal</th><th>Done</th><th></th></tr></thead>
            <tbody>${taskRows || `<tr><td colspan="6" style="color:var(--text-muted)">No checklist steps</td></tr>`}</tbody>
          </table>
        </div>

        <div class="grid-2-equal" style="margin-bottom:0">
          <div class="detail-section" style="margin-bottom:0">
            <div class="detail-section-title"><span>Wrench Time Labor Logs</span><strong>${fmtMoneyExact(wo.labor_cost)}</strong></div>
            ${!locked ? `<div style="display:flex;gap:6px;margin-bottom:8px;flex-wrap:wrap">
              <select id="lbTech" class="select" style="flex:1">${techs.map((tc) => `<option value="${tc.tech_id}">${esc(tc.full_name)} (฿${tc.hourly_rate}/h)</option>`).join("")}</select>
              <input id="lbHrs" type="number" step="0.25" min="0.25" value="1.5" class="input" style="width:72px" />
              <button type="button" class="btn btn-success btn-xs" id="addLaborBtn">+ Log</button>
            </div>` : ""}
            <table class="data-table"><tbody>${laborRows || `<tr><td style="color:var(--text-muted)">-</td></tr>`}</tbody></table>
          </div>
          <div class="detail-section" style="margin-bottom:0">
            <div class="detail-section-title"><span>Spare Parts Issue / Return / Reserve</span><strong>${fmtMoneyExact(wo.parts_cost)}</strong></div>
            ${!locked ? `<div style="display:flex;gap:5px;margin-bottom:8px;flex-wrap:wrap">
              <select id="wpPart" class="select" style="flex:1;min-width:120px">${parts.map((p) => `<option value="${p.part_id}">${esc(p.part_number)} (${fmtNum(p.qty_available, 0)} avail)</option>`).join("")}</select>
              <select id="wpWh" class="select" style="width:120px">${whs.map((w) => `<option value="${w.warehouse_id}">${esc(w.bin_location)}</option>`).join("")}</select>
              <select id="wpType" class="select" style="width:85px"><option>Issue</option><option>Return</option><option>Reserve</option></select>
              <input id="wpQty" type="number" step="1" min="0.5" value="1" class="input" style="width:62px" />
              <button type="button" class="btn btn-success btn-xs" id="addWOPartBtn">Go</button>
            </div>` : ""}
            <table class="data-table"><tbody>${partTxRows || `<tr><td style="color:var(--text-muted)">-</td></tr>`}</tbody></table>
          </div>
        </div>`,
      footer: `
        <button class="btn btn-secondary" id="wdPrint">🖨 Print</button>
        <button class="btn btn-secondary" id="wdClose">Cancel</button>
        <button class="btn btn-primary" id="wdSave">Save Work Order</button>
      `,
    });

    document.getElementById("woStepper").onclick = (e) => {
      const b = e.target.closest("[data-step]");
      if (!b) return;
      selStatus = b.dataset.step;
      document.querySelectorAll("#woStepper .step-btn").forEach((x) => x.classList.toggle("active", x.dataset.step === selStatus));
    };
    document.querySelectorAll("[data-save-task]").forEach((btn) => {
      btn.onclick = async () => {
        const tid = Number(btn.dataset.saveTask);
        const r = await API.updateWOTask(woId, tid, {
          input_value: document.getElementById(`tkVal_${tid}`).value,
          is_abnormal: document.getElementById(`tkAbn_${tid}`).checked,
          is_completed: document.getElementById(`tkDone_${tid}`).checked,
          auto_create_cm_on_fail: true,
        });
        if (r.auto_created_cm) showToast(`Fail → Auto-CM Created: ${r.auto_created_cm.wo_number}`, "warning");
        else showToast("Task updated", "success");
        await this.openWorkOrderDetail(woId);
      };
    });
    const addL = document.getElementById("addLaborBtn");
    if (addL) addL.onclick = async () => {
      await API.addWOLabor(woId, { tech_id: Number(document.getElementById("lbTech").value), hours_worked: Number(document.getElementById("lbHrs").value) });
      showToast("Labor logged", "success");
      await this.openWorkOrderDetail(woId);
    };
    document.querySelectorAll("[data-del-labor]").forEach((b) => {
      b.onclick = async () => { await API.deleteWOLabor(woId, Number(b.dataset.delLabor)); await this.openWorkOrderDetail(woId); };
    });
    const addP = document.getElementById("addWOPartBtn");
    if (addP) addP.onclick = async () => {
      try {
        await API.transactWOPart(woId, {
          part_id: Number(document.getElementById("wpPart").value),
          warehouse_id: Number(document.getElementById("wpWh").value),
          tx_type: document.getElementById("wpType").value,
          qty: Number(document.getElementById("wpQty").value),
        });
        showToast("Part transaction recorded", "success");
        await this.openWorkOrderDetail(woId);
      } catch (err) { showToast(err.message, "error"); }
    };
    document.getElementById("wdPrint").onclick = () => this.printWorkOrder(woId);
    document.getElementById("wdClose").onclick = () => this.closeModal();
    document.getElementById("wdSave").onclick = async () => {
      const f = document.getElementById("woDetailForm");
      const d = Object.fromEntries(new FormData(f).entries());
      d.status = selStatus;
      d.assigned_tech_id = d.assigned_tech_id ? Number(d.assigned_tech_id) : null;
      d.sync_asset_status = f.querySelector('[name="sync_asset_status"]').checked;
      try {
        await API.updateWorkOrder(woId, d);
        showToast(t("msg.saved"), "success");
        this.closeModal();
        await this.renderCurrentView(true);
      } catch (err) { showToast(err.message, "error"); }
    };
  },

  /* ── MODULE 3, 4, 5, 7 CREATE MODALS ───────────────────────────────────── */
  openPMTemplateForm() {
    this.openModal({
      title: t("action.newPMTpl"),
      body: `
        <form id="pmtForm" class="form-grid">
          <div class="form-field"><label class="form-label">Title (EN) *</label><input name="title" class="input" required /></div>
          <div class="form-field"><label class="form-label">Title (TH)</label><input name="title_th" class="input" /></div>
          <div class="form-field"><label class="form-label">Estimated Hours</label><input name="estimated_hours" type="number" step="0.5" value="2" class="input" /></div>
          <div class="form-field"><label class="form-label">Safety / LOTO Note</label><input name="safety_loto_note" class="input" placeholder="Lockout breaker before start" /></div>
          <div class="form-field full"><label class="form-label">Checklist Tasks (one per line, format: Instruction | Checkbox/Number/Text/Photo | Min | Max)</label>
            <textarea name="tasks_raw" class="textarea" style="min-height:90px">Check belt tension & alignment | Checkbox | |
Measure bearing temperature (°C) | Number | 25 | 65
Attach inspection photo | Photo | |</textarea>
          </div>
        </form>`,
      footer: `<button class="btn btn-secondary" id="ptC">Cancel</button><button class="btn btn-primary" id="ptS">Save Template</button>`,
    });
    document.getElementById("ptC").onclick = () => this.closeModal();
    document.getElementById("ptS").onclick = async () => {
      const f = document.getElementById("pmtForm");
      if (!f.reportValidity()) return;
      const d = Object.fromEntries(new FormData(f).entries());
      const tasks = (d.tasks_raw || "").split(/\r?\n/).filter((l) => l.trim()).map((line, i) => {
        const [instr, itype, mn, mx] = line.split("|").map((s) => s.trim());
        return {
          step_no: i + 1,
          instruction: instr,
          input_type: ["Checkbox", "Number", "Text", "Photo"].includes(itype) ? itype : "Checkbox",
          min_standard: mn ? Number(mn) : null,
          max_standard: mx ? Number(mx) : null,
        };
      });
      await API.createPMTemplate({ title: d.title, title_th: d.title_th, estimated_hours: Number(d.estimated_hours), safety_loto_note: d.safety_loto_note, tasks });
      showToast(t("msg.saved"), "success");
      this.closeModal();
      await this.renderCurrentView(true);
    };
  },

  async openPMScheduleForm() {
    const [tpls, assets, techs] = await Promise.all([API.getPMTemplates(), API.getAssets(), API.getTechnicians()]);
    if (!tpls.length) {
      showToast("กรุณาสร้างแม่แบบรายการตรวจเช็ค (PM Template) ก่อนตั้งแผน PM", "warning");
      return this.openPMTemplateForm();
    }
    if (!assets.length) {
      showToast("กรุณาเพิ่มเครื่องจักรในเมนู M1: Assets ก่อนตั้งแผน PM", "warning");
      return;
    }
    this.openModal({
      title: t("action.newPMSched"),
      body: `
        <form id="pmsForm" class="form-grid">
          <div class="form-field full"><label class="form-label">PM Template *</label><select name="pm_id" class="select">${tpls.map((x) => `<option value="${x.pm_id}">${esc(x.pm_code)} — ${esc(x.title)}</option>`).join("")}</select></div>
          <div class="form-field"><label class="form-label">Asset *</label><select name="asset_id" class="select">${assets.map((a) => `<option value="${a.asset_id}">${esc(a.asset_code)} — ${esc(a.name)}</option>`).join("")}</select></div>
          <div class="form-field"><label class="form-label">Technician</label><select name="assigned_tech_id" class="select"><option value="">(Unassigned)</option>${techs.map((tc) => `<option value="${tc.tech_id}">${esc(tc.full_name)}</option>`).join("")}</select></div>
          <div class="form-field"><label class="form-label">Trigger Type</label><select name="trigger_type" class="select"><option>Time</option><option>Meter</option><option>Condition</option></select></div>
          <div class="form-field"><label class="form-label">Schedule Mode</label><select name="schedule_mode" class="select"><option>Fixed</option><option>Floating</option></select></div>
          <div class="form-field"><label class="form-label">Interval Value</label><input name="interval_value" type="number" value="30" class="input" /></div>
          <div class="form-field"><label class="form-label">Interval Unit</label><select name="interval_unit" class="select"><option>Days</option><option>Weeks</option><option>Months</option><option>Hours</option></select></div>
          <div class="form-field"><label class="form-label">Next Due Date (Time)</label><input name="next_due_date" type="date" class="input" value="${new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10)}" /></div>
          <div class="form-field"><label class="form-label">Lead Time (Days)</label><input name="lead_time_days" type="number" value="3" class="input" /></div>
        </form>`,
      footer: `<button class="btn btn-secondary" id="psC">Cancel</button><button class="btn btn-primary" id="psS">Save Schedule</button>`,
    });
    document.getElementById("psC").onclick = () => this.closeModal();
    document.getElementById("psS").onclick = async () => {
      const d = Object.fromEntries(new FormData(document.getElementById("pmsForm")).entries());
      await API.createPMSchedule({
        pm_id: Number(d.pm_id), asset_id: Number(d.asset_id),
        assigned_tech_id: d.assigned_tech_id ? Number(d.assigned_tech_id) : null,
        trigger_type: d.trigger_type, schedule_mode: d.schedule_mode,
        interval_value: Number(d.interval_value), interval_unit: d.interval_unit,
        lead_time_days: Number(d.lead_time_days), next_due_date: d.next_due_date,
      });
      showToast(t("msg.saved"), "success");
      this.closeModal();
      await this.renderCurrentView(true);
    };
  },

  async openPartForm() {
    const whs = await API.getWarehouses();
    this.openModal({
      title: t("action.newPart"),
      body: `
        <form id="ptNewForm" class="form-grid">
          <div class="form-field"><label class="form-label">Part / Tool # *</label><input name="part_number" class="input" required placeholder="SP-BRG-6305" /></div>
          <div class="form-field"><label class="form-label">Category</label><input name="category" class="input" value="Bearings" /></div>
          <div class="form-field"><label class="form-label">Name (EN) *</label><input name="name" class="input" required /></div>
          <div class="form-field"><label class="form-label">Name (TH)</label><input name="name_th" class="input" /></div>
          <div class="form-field"><label class="form-label">Warehouse / Bin</label><select name="warehouse_id" class="select">${whs.length ? whs.map((w) => `<option value="${w.warehouse_id}">${esc(w.name)} (${esc(w.bin_location)})</option>`).join("") : `<option value="">(ยังไม่มีคลัง — สร้างในแท็บ Warehouses ภายหลัง)</option>`}</select></div>
          <div class="form-field"><label class="form-label">Opening Qty</label><input name="initial_qty" type="number" min="0" value="0" class="input" /></div>
          <div class="form-field"><label class="form-label">Min Stock</label><input name="min_stock" type="number" min="0" value="3" class="input" /></div>
          <div class="form-field"><label class="form-label">Reorder Point</label><input name="reorder_point" type="number" min="0" value="5" class="input" /></div>
          <div class="form-field"><label class="form-label">UOM</label><input name="uom" class="input" value="pcs" /></div>
          <div class="form-field"><label class="form-label">Unit Cost (THB)</label><input name="unit_cost" type="number" step="0.01" min="0" value="0" class="input" /></div>
          <div class="form-field full"><label class="checkbox-row"><input type="checkbox" name="is_tool" /> Special Tool Crib item (Borrow / Return tracking)</label></div>
        </form>`,
      footer: `<button class="btn btn-secondary" id="pnC">Cancel</button><button class="btn btn-primary" id="pnS">Save</button>`,
    });
    document.getElementById("pnC").onclick = () => this.closeModal();
    document.getElementById("pnS").onclick = async () => {
      const f = document.getElementById("ptNewForm");
      if (!f.reportValidity()) return;
      const d = Object.fromEntries(new FormData(f).entries());
      await API.createPart({
        part_number: d.part_number, name: d.name, name_th: d.name_th, category: d.category,
        uom: d.uom, unit_cost: Number(d.unit_cost), min_stock: Number(d.min_stock),
        reorder_point: Number(d.reorder_point), warehouse_id: d.warehouse_id ? Number(d.warehouse_id) : null,
        initial_qty: Number(d.initial_qty), is_tool: f.querySelector('[name="is_tool"]').checked,
      });
      showToast(t("msg.saved"), "success");
      this.closeModal();
      await this.renderCurrentView(true);
    };
  },

  openWarehouseForm() {
    this.openModal({
      title: t("action.newWarehouse"),
      size: "modal-sm",
      body: `
        <form id="whForm" class="form-grid">
          <div class="form-field full"><label class="form-label">Warehouse Name *</label><input name="name" class="input" required placeholder="Main Spare Store" /></div>
          <div class="form-field full"><label class="form-label">Bin Location *</label><input name="bin_location" class="input" required placeholder="Rack B-03" /></div>
          <div class="form-field full"><label class="form-label">Description</label><input name="description" class="input" /></div>
        </form>`,
      footer: `<button class="btn btn-secondary" id="whC">Cancel</button><button class="btn btn-primary" id="whS">Save</button>`,
    });
    document.getElementById("whC").onclick = () => this.closeModal();
    document.getElementById("whS").onclick = async () => {
      const f = document.getElementById("whForm");
      if (!f.reportValidity()) return;
      await API.createWarehouse(Object.fromEntries(new FormData(f).entries()));
      showToast(t("msg.saved"), "success");
      this.closeModal();
      await this.renderCurrentView(true);
    };
  },

  async openPartTxModal(partId) {
    const [p, whs] = await Promise.all([API.getPart(partId), API.getWarehouses()]);
    if (!whs.length) {
      showToast("กรุณาเพิ่มคลังจัดเก็บ (Warehouse & Bin) ในแท็บ Warehouses ก่อนทำรายการสต็อก", "warning");
      return this.openWarehouseForm();
    }
    const txOpts = p.is_tool ? ["ToolBorrow", "ToolReturn", "Receive", "Adjust"] : ["Receive", "Issue", "Return", "Reserve", "Release", "Adjust"];
    this.openModal({
      title: `Stock Transaction: ${p.part_number}`,
      subtitle: localizedName(p.name, p.name_th),
      size: "modal-sm",
      body: `
        <form id="ptxForm" class="form-grid">
          <div class="form-field full"><label class="form-label">Warehouse / Bin</label>
            <select name="warehouse_id" class="select">${whs.map((w) => `<option value="${w.warehouse_id}" ${p.balances?.[0]?.warehouse_id === w.warehouse_id ? "selected" : ""}>${esc(w.name)} (${esc(w.bin_location)})</option>`).join("")}</select>
          </div>
          <div class="form-field"><label class="form-label">Type</label><select name="tx_type" class="select">${txOpts.map((o) => `<option>${o}</option>`).join("")}</select></div>
          <div class="form-field"><label class="form-label">Qty (${esc(p.uom)})</label><input name="qty" type="number" step="0.5" min="0" value="1" class="input" required /></div>
          <div class="form-field full"><label class="form-label">Reference (PO / GRN / Tech)</label><input name="reference" class="input" placeholder="PO-2026-009" /></div>
          <div class="form-field full"><label class="form-label">Notes</label><input name="notes" class="input" /></div>
        </form>`,
      footer: `<button class="btn btn-secondary" id="txC">Cancel</button><button class="btn btn-success" id="txS">Record Transaction</button>`,
    });
    document.getElementById("txC").onclick = () => this.closeModal();
    document.getElementById("txS").onclick = async () => {
      const d = Object.fromEntries(new FormData(document.getElementById("ptxForm")).entries());
      await API.recordPartTx(partId, { warehouse_id: Number(d.warehouse_id), tx_type: d.tx_type, qty: Number(d.qty), reference: d.reference, notes: d.notes });
      showToast("Inventory updated", "success");
      this.closeModal();
      await this.renderCurrentView(true);
    };
  },

  async openPartDetail(partId) {
    const p = await API.getPart(partId);
    this.openModal({
      title: `${p.part_number} — ${localizedName(p.name, p.name_th)}`,
      size: "modal-lg",
      body: `
        <div class="detail-section">
          <div class="detail-section-title">Warehouse Balances</div>
          <table class="data-table">
            <thead><tr><th>Warehouse</th><th>Bin</th><th>On Hand</th><th>Reserved</th><th>Available</th></tr></thead>
            <tbody>${(p.balances || []).map((b) => `<tr><td>${esc(b.warehouse_name)}</td><td><span class="mono-code">${esc(b.bin_location)}</span></td><td>${b.qty_on_hand}</td><td>${b.qty_reserved}</td><td><strong>${b.qty_available}</strong></td></tr>`).join("")}</tbody>
          </table>
        </div>
        <div class="detail-section" style="margin-bottom:0">
          <div class="detail-section-title">Transaction History (${(p.transactions || []).length})</div>
          <table class="data-table">
            <thead><tr><th>Time</th><th>Type</th><th>Qty</th><th>Cost</th><th>Ref</th><th>By</th></tr></thead>
            <tbody>${(p.transactions || []).map((x) => `<tr><td>${esc(x.created_at.replace("T", " "))}</td><td>${esc(x.tx_type)}</td><td>${x.qty}</td><td>${fmtMoneyExact(x.unit_cost_snapshot)}</td><td>${esc(x.wo_number || x.reference || "-")}</td><td>${esc(x.performed_by)}</td></tr>`).join("")}</tbody>
          </table>
        </div>`,
      footer: `<button class="btn btn-primary" id="pdClose">Close</button>`,
    });
    document.getElementById("pdClose").onclick = () => this.closeModal();
  },

  openTechForm() {
    this.openModal({
      title: t("action.newTech"),
      size: "modal-sm",
      body: `
        <form id="tcForm" class="form-grid">
          <div class="form-field"><label class="form-label">Emp Code *</label><input name="employee_code" class="input" required placeholder="TECH-005" /></div>
          <div class="form-field"><label class="form-label">Hourly Rate (THB)</label><input name="hourly_rate" type="number" value="380" class="input" /></div>
          <div class="form-field full"><label class="form-label">Full Name *</label><input name="full_name" class="input" required /></div>
          <div class="form-field full"><label class="form-label">Skills (comma-separated)</label><input name="skills" class="input" placeholder="Electrical, PLC/Automation, Hydraulics" /></div>
          <div class="form-field"><label class="form-label">Shift</label><input name="shift_schedule" class="input" value="Day (08:00-17:00)" /></div>
          <div class="form-field"><label class="form-label">Phone</label><input name="phone" class="input" /></div>
        </form>`,
      footer: `<button class="btn btn-secondary" id="tcC">Cancel</button><button class="btn btn-primary" id="tcS">Save</button>`,
    });
    document.getElementById("tcC").onclick = () => this.closeModal();
    document.getElementById("tcS").onclick = async () => {
      const f = document.getElementById("tcForm");
      if (!f.reportValidity()) return;
      const d = Object.fromEntries(new FormData(f).entries());
      await API.createTechnician({
        employee_code: d.employee_code, full_name: d.full_name, hourly_rate: Number(d.hourly_rate),
        shift_schedule: d.shift_schedule, phone: d.phone,
        skills: d.skills.split(",").map((s) => s.trim()).filter(Boolean),
      });
      showToast(t("msg.saved"), "success");
      this.closeModal();
      await this.renderCurrentView(true);
    };
  },

  openVendorForm() {
    this.openModal({
      title: t("action.newVendor"),
      size: "modal-sm",
      body: `
        <form id="vnForm" class="form-grid">
          <div class="form-field full"><label class="form-label">Company Name *</label><input name="company_name" class="input" required /></div>
          <div class="form-field full"><label class="form-label">Specialty</label><input name="specialty" class="input" /></div>
          <div class="form-field"><label class="form-label">Contact Person</label><input name="contact_name" class="input" /></div>
          <div class="form-field"><label class="form-label">Phone</label><input name="phone" class="input" /></div>
          <div class="form-field"><label class="form-label">SLA (Hours)</label><input name="sla_hours" type="number" value="24" class="input" /></div>
          <div class="form-field"><label class="form-label">AMC Expiry</label><input name="amc_expiry" type="date" class="input" /></div>
        </form>`,
      footer: `<button class="btn btn-secondary" id="vnC">Cancel</button><button class="btn btn-primary" id="vnS">Save</button>`,
    });
    document.getElementById("vnC").onclick = () => this.closeModal();
    document.getElementById("vnS").onclick = async () => {
      const f = document.getElementById("vnForm");
      if (!f.reportValidity()) return;
      const d = Object.fromEntries(new FormData(f).entries());
      d.sla_hours = Number(d.sla_hours || 24);
      await API.createVendor(d);
      showToast(t("msg.saved"), "success");
      this.closeModal();
      await this.renderCurrentView(true);
    };
  },

  async openPermitForm() {
    const wos = await API.getWorkOrders({ status: "active" });
    if (!wos.length) {
      showToast("ยังไม่มีใบสั่งงาน (Work Order) ที่เปิดดำเนินการอยู่สำหรับผูกใบอนุญาต PTW/LOTO", "warning");
      return;
    }
    this.openModal({
      title: t("action.newPermit"),
      size: "modal-sm",
      body: `
        <form id="ptwForm" class="form-grid">
          <div class="form-field full"><label class="form-label">Work Order *</label><select name="wo_id" class="select">${wos.map((w) => `<option value="${w.wo_id}">${esc(w.wo_number)} — ${esc(w.asset_code)}</option>`).join("")}</select></div>
          <div class="form-field full"><label class="form-label">Permit Type</label><select name="permit_type" class="select"><option>LOTO</option><option>Electrical</option><option>Hot Work</option><option>Confined Space</option><option>Working at Height</option></select></div>
          <div class="form-field full"><label class="form-label">Hazards Identified</label><textarea name="hazards" class="textarea"></textarea></div>
          <div class="form-field full"><label class="form-label">LOTO / Safety Precautions</label><textarea name="precautions" class="textarea"></textarea></div>
        </form>`,
      footer: `<button class="btn btn-secondary" id="pwC">Cancel</button><button class="btn btn-primary" id="pwS">Submit PTW</button>`,
    });
    document.getElementById("pwC").onclick = () => this.closeModal();
    document.getElementById("pwS").onclick = async () => {
      const d = Object.fromEntries(new FormData(document.getElementById("ptwForm")).entries());
      d.wo_id = Number(d.wo_id);
      await API.createPermit(d);
      showToast(t("msg.saved"), "success");
      this.closeModal();
      await this.renderCurrentView(true);
    };
  },

  openUserForm() {
    this.openModal({
      title: t("action.newUser"),
      size: "modal-sm",
      body: `
        <form id="uForm" class="form-grid">
          <div class="form-field"><label class="form-label">Username *</label><input name="username" class="input" required /></div>
          <div class="form-field"><label class="form-label">Role (RBAC)</label><select name="role" class="select"><option>Admin</option><option>Supervisor</option><option>Technician</option><option>Storekeeper</option><option selected>Requester</option></select></div>
          <div class="form-field full"><label class="form-label">Full Name *</label><input name="full_name" class="input" required /></div>
          <div class="form-field full"><label class="form-label">Email</label><input name="email" type="email" class="input" /></div>
          <div class="form-field full"><label class="form-label">Password *</label><input name="password" type="password" class="input" required minlength="4" /></div>
        </form>`,
      footer: `<button class="btn btn-secondary" id="uC">Cancel</button><button class="btn btn-primary" id="uS">Create User</button>`,
    });
    document.getElementById("uC").onclick = () => this.closeModal();
    document.getElementById("uS").onclick = async () => {
      const f = document.getElementById("uForm");
      if (!f.reportValidity()) return;
      await API.createUser(Object.fromEntries(new FormData(f).entries()));
      showToast(t("msg.saved"), "success");
      this.closeModal();
      await this.renderCurrentView(true);
    };
  },

  openEditUserModal(u) {
    this.openModal({
      title: `Edit User: ${u.username}`,
      size: "modal-sm",
      body: `
        <form id="uEditForm" class="form-grid">
          <div class="form-field full"><label class="form-label">Full Name *</label><input name="full_name" class="input" required value="${esc(u.full_name)}" /></div>
          <div class="form-field"><label class="form-label">Email</label><input name="email" type="email" class="input" value="${esc(u.email || "")}" /></div>
          <div class="form-field"><label class="form-label">Role (RBAC)</label>
            <select name="role" class="select">${["Admin", "Supervisor", "Technician", "Storekeeper", "Requester"].map((r) => `<option ${u.role === r ? "selected" : ""}>${r}</option>`).join("")}</select>
          </div>
          <div class="form-field full"><label class="form-label">Reset Password (เว้นว่างหากไม่ต้องการเปลี่ยน)</label><input name="password" type="password" class="input" minlength="6" placeholder="Leave blank to keep current password" /></div>
          <div class="form-field full"><label class="checkbox-row"><input type="checkbox" name="is_active" ${u.is_active ? "checked" : ""} /> Active Account</label></div>
        </form>`,
      footer: `<button class="btn btn-secondary" id="ueC">Cancel</button><button class="btn btn-primary" id="ueS">Save Changes</button>`,
    });
    document.getElementById("ueC").onclick = () => this.closeModal();
    document.getElementById("ueS").onclick = async () => {
      const f = document.getElementById("uEditForm");
      if (!f.reportValidity()) return;
      const fd = new FormData(f);
      const payload = {
        full_name: fd.get("full_name"),
        email: fd.get("email"),
        role: fd.get("role"),
        is_active: f.querySelector('[name="is_active"]').checked,
      };
      const pw = (fd.get("password") || "").trim();
      if (pw) payload.password = pw;
      await API.updateUser(u.user_id, payload);
      showToast(t("msg.saved"), "success");
      this.closeModal();
      await this.renderCurrentView(true);
    };
  },

  async printWorkOrder(woId) {
    const wo = await API.getWorkOrder(woId);
    document.getElementById("printSheet").innerHTML = `
      <div class="print-header">
        <div><h2 style="margin:0">MAINTENANCE WORK ORDER / ใบสั่งงานซ่อมบำรุง</h2><div>FactoryCore CMMS v2.0 (7-Module Architecture)</div></div>
        <div style="text-align:right"><div style="font-size:15pt;font-weight:800">${esc(wo.wo_number)}</div><div>${esc(wo.wo_type)} · ${esc(wo.status)} · ${esc(wo.priority)}</div></div>
      </div>
      <div class="print-grid">
        <div><strong>Asset:</strong> ${esc(wo.asset_code)} — ${esc(localizedName(wo.asset_name, wo.asset_name_th))}</div>
        <div><strong>Location / CC:</strong> ${esc(wo.location_name)} (${esc(wo.cost_center)})</div>
        <div><strong>Technician:</strong> ${esc(wo.tech_name || "-")}</div>
        <div><strong>Downtime / Wrench:</strong> ${wo.downtime_hours}h / ${wo.wrench_hours}h</div>
        <div><strong>RCA Codes:</strong> ${esc(wo.problem_code || "-")} → ${esc(wo.cause_code || "-")} → ${esc(wo.action_code || "-")}</div>
        <div><strong>Total Cost:</strong> ${fmtMoneyExact(wo.total_cost)} (Labor ${fmtMoneyExact(wo.labor_cost)} + Parts ${fmtMoneyExact(wo.parts_cost)})</div>
      </div>
      <div class="print-box"><strong>Checklist Tasks:</strong>
        <table class="print-table"><tbody>${(wo.tasks || []).map((tk) => `<tr><td style="width:36px">${tk.is_completed ? "☑" : "☐"}</td><td>${tk.step_no}. ${esc(tk.description)}</td><td>${esc(tk.input_value || "-")}</td><td>${tk.is_abnormal ? "FAIL" : "OK"}</td></tr>`).join("") || "<tr><td colspan='4'>-</td></tr>"}</tbody></table>
      </div>
      <div class="print-box"><strong>Resolution:</strong> ${esc(wo.resolution || "-")}</div>
      <div class="print-sigs">
        <div class="print-sig-line">Requester / ผู้แจ้งซ่อม</div>
        <div class="print-sig-line">Technician / ช่างซ่อม</div>
        <div class="print-sig-line">Supervisor / ผู้อนุมัติปิดงาน</div>
      </div>`;
    window.print();
  },
};

document.addEventListener("DOMContentLoaded", () => App.init());
