/* Main SPA Controller: routing, modals, CRUD forms, CSV export, printing, theme & i18n */

const App = {
  view: "dashboard",
  cache: {
    assets: [],
    spareParts: [],
    workOrders: [],
    pmPlans: [],
    dashboard: null,
  },
  filters: {
    "work-orders": { search: "", status: "", wo_type: "", priority: "", overdue_only: false },
    assets: { search: "", status: "", category: "", criticality: "" },
    "pm-plans": { search: "", status_filter: "", frequency: "" },
    "spare-parts": { search: "", stock_status: "", category: "" },
  },
  searchTimer: null,

  init() {
    this.initTheme();
    applyStaticI18n();
    this.bindGlobalEvents();
    this.navigate("dashboard");
  },

  /* ── Theme & Language ──────────────────────────────────────────────────── */
  initTheme() {
    const saved = localStorage.getItem("cmms_theme") || "light";
    this.applyTheme(saved);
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
    this.renderCurrentView(false);
  },

  /* ── Navigation & Header ───────────────────────────────────────────────── */
  updateHeaderTitle() {
    const map = {
      dashboard: ["page.dashboard.title", "page.dashboard.sub"],
      "work-orders": ["page.workOrders.title", "page.workOrders.sub"],
      assets: ["page.assets.title", "page.assets.sub"],
      "pm-plans": ["page.pmPlans.title", "page.pmPlans.sub"],
      "spare-parts": ["page.spareParts.title", "page.spareParts.sub"],
    };
    const [tk, sk] = map[this.view] || map.dashboard;
    document.getElementById("pageTitle").textContent = t(tk);
    document.getElementById("pageSubtitle").textContent = t(sk);
  },

  async navigate(view) {
    this.view = view;
    document.querySelectorAll(".nav-item").forEach((el) => {
      el.classList.toggle("active", el.dataset.view === view);
    });
    this.closeMobileSidebar();
    this.updateHeaderTitle();
    await this.renderCurrentView(true);
  },

  async refreshSidebarBadges() {
    try {
      const d = await API.getDashboard();
      this.cache.dashboard = d;
      this._setBadge("badgeWO", d.work_orders.active_total);
      this._setBadge("badgeAssets", d.assets.breakdown + d.assets.warning);
      this._setBadge("badgePM", d.reliability.pm_overdue_count);
      this._setBadge("badgeParts", d.inventory.low_stock_count + d.inventory.out_of_stock_count);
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

  async renderCurrentView(fetchFresh = true) {
    const main = document.getElementById("mainContent");
    if (fetchFresh) {
      main.innerHTML = `<div class="loading-state"><div class="spinner"></div></div>`;
    }
    try {
      if (this.view === "dashboard") {
        const data = fetchFresh || !this.cache.dashboard ? await this.refreshSidebarBadges() : this.cache.dashboard;
        if (data) main.innerHTML = Views.dashboard(data);
      } else if (this.view === "work-orders") {
        const f = this.filters["work-orders"];
        const [list] = await Promise.all([
          API.getWorkOrders(f),
          fetchFresh ? this.refreshSidebarBadges() : Promise.resolve(),
        ]);
        this.cache.workOrders = list;
        main.innerHTML = Views.workOrders(list, f);
      } else if (this.view === "assets") {
        const f = this.filters.assets;
        const [list] = await Promise.all([
          API.getAssets(f),
          fetchFresh ? this.refreshSidebarBadges() : Promise.resolve(),
        ]);
        this.cache.assets = list;
        main.innerHTML = Views.assets(list, f);
      } else if (this.view === "pm-plans") {
        const f = this.filters["pm-plans"];
        const [list] = await Promise.all([
          API.getPMPlans(f),
          fetchFresh ? this.refreshSidebarBadges() : Promise.resolve(),
        ]);
        this.cache.pmPlans = list;
        main.innerHTML = Views.pmPlans(list, f);
      } else if (this.view === "spare-parts") {
        const f = this.filters["spare-parts"];
        const [list] = await Promise.all([
          API.getSpareParts(f),
          fetchFresh ? this.refreshSidebarBadges() : Promise.resolve(),
        ]);
        this.cache.spareParts = list;
        main.innerHTML = Views.spareParts(list, f);
      }
      this.bindViewInputs();
    } catch (err) {
      main.innerHTML = `<div class="empty-state" style="color:var(--danger)">${esc(err.message)}</div>`;
      showToast(err.message, "error");
    }
  },

  /* ── Global Event Delegation ───────────────────────────────────────────── */
  bindGlobalEvents() {
    // Sidebar nav
    document.getElementById("sidebarNav").addEventListener("click", (e) => {
      const btn = e.target.closest(".nav-item");
      if (btn && btn.dataset.view) this.navigate(btn.dataset.view);
    });

    // Mobile drawer
    const openMenu = () => {
      document.getElementById("sidebar").classList.add("open");
      document.getElementById("sidebarBackdrop").classList.add("open");
    };
    document.getElementById("menuToggleBtn").addEventListener("click", openMenu);
    document.getElementById("sidebarCloseBtn").addEventListener("click", () => this.closeMobileSidebar());
    document.getElementById("sidebarBackdrop").addEventListener("click", () => this.closeMobileSidebar());

    // Language toggle
    document.getElementById("langToggle").addEventListener("click", (e) => {
      const btn = e.target.closest(".lang-btn");
      if (btn && btn.dataset.lang) this.setLanguage(btn.dataset.lang);
    });

    // Theme toggle
    document.getElementById("themeToggleBtn").addEventListener("click", () => {
      const curr = document.documentElement.getAttribute("data-theme") || "light";
      this.applyTheme(curr === "dark" ? "light" : "dark");
    });

    // Refresh
    document.getElementById("refreshBtn").addEventListener("click", () => this.renderCurrentView(true));

    // Topbar Quick WO button
    document.getElementById("quickCreateWOBtn").addEventListener("click", () => this.openWorkOrderForm());

    // Modal close handlers
    document.getElementById("modalCloseBtn").addEventListener("click", () => this.closeModal());
    document.getElementById("modalOverlay").addEventListener("click", (e) => {
      if (e.target.id === "modalOverlay") this.closeModal();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") this.closeModal();
    });

    // Main content delegated clicks
    document.getElementById("mainContent").addEventListener("click", (e) => {
      const filterTab = e.target.closest(".filter-tab");
      if (filterTab) {
        this.handleFilterTab(filterTab.dataset.filterGroup, filterTab.dataset.val);
        return;
      }
      const actionEl = e.target.closest("[data-action]");
      if (!actionEl) return;
      const action = actionEl.dataset.action;
      const id = actionEl.dataset.id ? Number(actionEl.dataset.id) : null;
      this.handleAction(action, id, actionEl.dataset);
    });
  },

  closeMobileSidebar() {
    document.getElementById("sidebar").classList.remove("open");
    document.getElementById("sidebarBackdrop").classList.remove("open");
  },

  bindViewInputs() {
    const debounce = (fn) => {
      clearTimeout(this.searchTimer);
      this.searchTimer = setTimeout(fn, 240);
    };

    const bindSearch = (id, viewKey) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.addEventListener("input", () => {
        this.filters[viewKey].search = el.value;
        debounce(() => this.renderCurrentView(false));
      });
    };

    const bindSelect = (id, viewKey, field) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.addEventListener("change", () => {
        this.filters[viewKey][field] = el.value;
        this.renderCurrentView(false);
      });
    };

    bindSearch("woSearch", "work-orders");
    bindSelect("woTypeFilter", "work-orders", "wo_type");
    bindSelect("woPrioFilter", "work-orders", "priority");

    bindSearch("assetSearch", "assets");
    bindSelect("assetCatFilter", "assets", "category");
    bindSelect("assetCritFilter", "assets", "criticality");

    bindSearch("pmSearch", "pm-plans");
    bindSelect("pmFreqFilter", "pm-plans", "frequency");

    bindSearch("partSearch", "spare-parts");
    bindSelect("partCatFilter", "spare-parts", "category");
  },

  handleFilterTab(group, val) {
    if (group === "wo-status") {
      if (val === "__overdue") {
        this.filters["work-orders"].status = "";
        this.filters["work-orders"].overdue_only = true;
      } else {
        this.filters["work-orders"].status = val;
        this.filters["work-orders"].overdue_only = false;
      }
    } else if (group === "asset-status") {
      this.filters.assets.status = val;
    } else if (group === "pm-status") {
      this.filters["pm-plans"].status_filter = val;
    } else if (group === "part-status") {
      this.filters["spare-parts"].stock_status = val;
    }
    this.renderCurrentView(false);
  },

  async handleAction(action, id, dataset = {}) {
    try {
      switch (action) {
        case "nav":
          await this.navigate(dataset.view);
          break;
        // Work Orders
        case "new-wo":
          await this.openWorkOrderForm();
          break;
        case "open-wo":
          await this.openWorkOrderDetail(id);
          break;
        case "print-wo":
          await this.printWorkOrder(id);
          break;
        case "delete-wo":
          if (confirm(t("action.confirmDelete"))) {
            await API.deleteWorkOrder(id);
            showToast(t("msg.deleted"), "success");
            await this.renderCurrentView(true);
          }
          break;
        case "export-wo":
          this.exportCSV("work_orders.csv", this.cache.workOrders, [
            "wo_number", "title", "asset_code", "asset_name", "wo_type",
            "priority", "status", "assigned_to", "due_date", "downtime_hours",
            "labor_cost", "parts_cost", "total_cost", "failure_code",
          ]);
          break;

        // Assets
        case "new-asset":
          this.openAssetForm(null);
          break;
        case "view-asset":
          await this.openAssetDetail(id);
          break;
        case "edit-asset": {
          const asset = await API.getAsset(id);
          this.openAssetForm(asset);
          break;
        }
        case "meter-asset": {
          const asset = await API.getAsset(id);
          this.openMeterModal(asset);
          break;
        }
        case "quick-wo-asset":
          await this.openWorkOrderForm(id);
          break;
        case "delete-asset":
          if (confirm(t("action.confirmDelete"))) {
            await API.deleteAsset(id);
            showToast(t("msg.deleted"), "success");
            await this.renderCurrentView(true);
          }
          break;
        case "export-assets":
          this.exportCSV("assets.csv", this.cache.assets, [
            "asset_code", "name", "name_th", "category", "location", "department",
            "manufacturer", "model", "serial_number", "criticality", "status",
            "runtime_hours", "total_maintenance_cost", "next_pm_due",
          ]);
          break;

        // PM Plans
        case "new-pm":
          await this.openPMForm(null);
          break;
        case "edit-pm": {
          const pm = await API.getPMPlan(id);
          await this.openPMForm(pm);
          break;
        }
        case "generate-pm-wo": {
          const res = await API.generatePMWO(id);
          showToast(t("msg.woGenerated", { wo: res.wo_number }), "success");
          await this.renderCurrentView(true);
          break;
        }
        case "generate-due-pms": {
          const res = await API.generateDuePMs(7);
          if (res.generated_count > 0) {
            showToast(t("msg.bulkGenerated", { n: res.generated_count }), "success");
          } else {
            showToast(t("msg.noDuePM"), "info");
          }
          await this.renderCurrentView(true);
          break;
        }
        case "delete-pm":
          if (confirm(t("action.confirmDelete"))) {
            await API.deletePMPlan(id);
            showToast(t("msg.deleted"), "success");
            await this.renderCurrentView(true);
          }
          break;

        // Spare Parts
        case "new-part":
          this.openPartForm(null);
          break;
        case "edit-part": {
          const part = await API.getSparePart(id);
          this.openPartForm(part);
          break;
        }
        case "view-part":
          await this.openPartLedger(id);
          break;
        case "stock-move": {
          const part = await API.getSparePart(id);
          this.openStockMoveModal(part, dataset.defaultType || "IN");
          break;
        }
        case "delete-part":
          if (confirm(t("action.confirmDelete"))) {
            await API.deleteSparePart(id);
            showToast(t("msg.deleted"), "success");
            await this.renderCurrentView(true);
          }
          break;
        case "export-parts":
          this.exportCSV("spare_parts.csv", this.cache.spareParts, [
            "part_number", "name", "name_th", "category", "warehouse_location",
            "quantity", "min_stock", "unit", "unit_cost", "inventory_value", "supplier",
          ]);
          break;
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  },

  /* ── Modal Helpers ─────────────────────────────────────────────────────── */
  openModal({ title, subtitle = "", body = "", footer = "", size = "" }) {
    const dialog = document.getElementById("modalDialog");
    dialog.className = `modal-dialog ${size}`;
    document.getElementById("modalTitle").textContent = title;
    document.getElementById("modalSubtitle").textContent = subtitle;
    document.getElementById("modalBody").innerHTML = body;
    document.getElementById("modalFooter").innerHTML = footer;
    document.getElementById("modalOverlay").hidden = false;
  },

  closeModal() {
    document.getElementById("modalOverlay").hidden = true;
  },

  /* ── ASSET MODALS ──────────────────────────────────────────────────────── */
  openAssetForm(asset) {
    const isEdit = Boolean(asset);
    const cats = ["Machinery", "Electrical", "HVAC", "Utility", "Conveyor", "Hydraulics", "Robotics", "Facility"];
    const crits = ["Critical", "High", "Medium", "Low"];
    const statuses = ["Running", "Warning", "Under Maintenance", "Breakdown", "Decommissioned"];

    const body = `
      <form id="assetForm" class="form-grid">
        <div class="form-field">
          <label class="form-label">${esc(t("form.assetCode"))} <span class="req">*</span></label>
          <input name="asset_code" class="input" required value="${esc(asset?.asset_code || "")}" placeholder="e.g. CNC-003" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.category"))}</label>
          <select name="category" class="select">
            ${cats.map((c) => `<option value="${c}" ${(asset?.category || "Machinery") === c ? "selected" : ""}>${esc(c)}</option>`).join("")}
          </select>
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.nameEn"))} <span class="req">*</span></label>
          <input name="name" class="input" required value="${esc(asset?.name || "")}" placeholder="Hydraulic Press 200T" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.nameTh"))}</label>
          <input name="name_th" class="input" value="${esc(asset?.name_th || "")}" placeholder="เครื่องปั๊มไฮดรอลิก 200 ตัน" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.location"))} <span class="req">*</span></label>
          <input name="location" class="input" required value="${esc(asset?.location || "")}" placeholder="Line A - Zone 3" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.department"))}</label>
          <input name="department" class="input" value="${esc(asset?.department || "")}" placeholder="Production / Utilities" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.criticality"))}</label>
          <select name="criticality" class="select">
            ${crits.map((c) => `<option value="${c}" ${(asset?.criticality || "Medium") === c ? "selected" : ""}>${esc(t(`prio.${c}`))}</option>`).join("")}
          </select>
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.status"))}</label>
          <select name="status" class="select">
            ${statuses.map((s) => `<option value="${s}" ${(asset?.status || "Running") === s ? "selected" : ""}>${esc(t(`status.${s}`))}</option>`).join("")}
          </select>
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.manufacturer"))}</label>
          <input name="manufacturer" class="input" value="${esc(asset?.manufacturer || "")}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.model"))}</label>
          <input name="model" class="input" value="${esc(asset?.model || "")}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.serialNumber"))}</label>
          <input name="serial_number" class="input" value="${esc(asset?.serial_number || "")}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.runtimeHours"))}</label>
          <input name="runtime_hours" type="number" step="0.1" min="0" class="input" value="${asset?.runtime_hours ?? 0}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.installDate"))}</label>
          <input name="install_date" type="date" class="input" value="${esc(asset?.install_date || "")}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.warrantyExpiry"))}</label>
          <input name="warranty_expiry" type="date" class="input" value="${esc(asset?.warranty_expiry || "")}" />
        </div>
        <div class="form-field full">
          <label class="form-label">${esc(t("form.purchaseCost"))}</label>
          <input name="purchase_cost" type="number" step="100" min="0" class="input" value="${asset?.purchase_cost ?? 0}" />
        </div>
        <div class="form-field full">
          <label class="form-label">${esc(t("form.notes"))}</label>
          <textarea name="notes" class="textarea">${esc(asset?.notes || "")}</textarea>
        </div>
      </form>
    `;

    this.openModal({
      title: isEdit ? `${t("action.edit")}: ${asset.asset_code}` : t("action.newAsset"),
      body,
      footer: `
        <button class="btn btn-secondary" id="mCancelBtn">${esc(t("action.cancel"))}</button>
        <button class="btn btn-primary" id="mSaveBtn">${esc(t("action.save"))}</button>
      `,
    });

    document.getElementById("mCancelBtn").onclick = () => this.closeModal();
    document.getElementById("mSaveBtn").onclick = async () => {
      const form = document.getElementById("assetForm");
      if (!form.reportValidity()) return;
      const fd = new FormData(form);
      const data = Object.fromEntries(fd.entries());
      data.runtime_hours = Number(data.runtime_hours || 0);
      data.purchase_cost = Number(data.purchase_cost || 0);
      try {
        if (isEdit) await API.updateAsset(asset.id, data);
        else await API.createAsset(data);
        showToast(t("msg.saved"), "success");
        this.closeModal();
        await this.renderCurrentView(true);
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  },

  async openAssetDetail(assetId) {
    const a = await API.getAsset(assetId);
    const sum = a.summary || {};
    const totalCost = Number(sum.total_labor_cost || 0) + Number(sum.total_parts_cost || 0);

    const woRows = (a.work_orders || [])
      .map(
        (w) => `
      <tr>
        <td><span class="mono-code">${esc(w.wo_number)}</span></td>
        <td>${esc(w.title)}</td>
        <td>${Views.badgeWOType(w.wo_type)}</td>
        <td>${Views.badgeWOStatus(w.status)}</td>
        <td>${fmtNum(w.downtime_hours, 1)} ${esc(t("unit.hrs"))}</td>
        <td style="text-align:right">${fmtMoney(w.total_cost)}</td>
      </tr>
    `
      )
      .join("");

    const pmRows = (a.pm_plans || [])
      .map(
        (p) => `
      <tr>
        <td><span class="mono-code">${esc(p.pm_code)}</span></td>
        <td>${esc(localizedName(p.title, p.title_th))}</td>
        <td>${esc(t(`freq.${p.frequency}`))}</td>
        <td>${esc(p.next_due_date)}</td>
      </tr>
    `
      )
      .join("");

    const body = `
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:14px;flex-wrap:wrap">
        <span class="mono-code" style="font-size:14px">${esc(a.asset_code)}</span>
        ${Views.badgeAssetStatus(a.status)}
        ${Views.badgePriority(a.criticality)}
        <span class="pill pill-gray">${esc(a.category)}</span>
      </div>

      <div class="kpi-grid-4" style="margin-bottom:14px">
        <div class="kpi-card" style="--kpi-accent:#2563eb;padding:11px 13px">
          <div class="kpi-label">${esc(t("col.runtime"))}</div>
          <div class="kpi-value" style="font-size:18px">${fmtNum(a.runtime_hours, 1)} h</div>
        </div>
        <div class="kpi-card" style="--kpi-accent:#f59e0b;padding:11px 13px">
          <div class="kpi-label">Total WOs</div>
          <div class="kpi-value" style="font-size:18px">${sum.total_wos || 0}</div>
        </div>
        <div class="kpi-card" style="--kpi-accent:#dc2626;padding:11px 13px">
          <div class="kpi-label">${esc(t("col.downtime"))}</div>
          <div class="kpi-value" style="font-size:18px">${fmtNum(sum.total_downtime_hours, 1)} h</div>
        </div>
        <div class="kpi-card" style="--kpi-accent:#10b981;padding:11px 13px">
          <div class="kpi-label">${esc(t("col.maintCost"))}</div>
          <div class="kpi-value" style="font-size:17px">${fmtMoney(totalCost)}</div>
        </div>
      </div>

      <div class="detail-section">
        <div class="detail-section-title">Specifications</div>
        <div class="spec-grid">
          <div><div class="spec-item-label">${esc(t("col.location"))}</div><div class="spec-item-val">${esc(a.location)}</div></div>
          <div><div class="spec-item-label">${esc(t("form.department"))}</div><div class="spec-item-val">${esc(a.department || "-")}</div></div>
          <div><div class="spec-item-label">${esc(t("form.manufacturer"))}</div><div class="spec-item-val">${esc(a.manufacturer || "-")}</div></div>
          <div><div class="spec-item-label">${esc(t("form.model"))}</div><div class="spec-item-val">${esc(a.model || "-")}</div></div>
          <div><div class="spec-item-label">${esc(t("form.serialNumber"))}</div><div class="spec-item-val">${esc(a.serial_number || "-")}</div></div>
          <div><div class="spec-item-label">${esc(t("form.installDate"))} / Warranty</div><div class="spec-item-val">${esc(a.install_date || "-")} → ${esc(a.warranty_expiry || "-")}</div></div>
        </div>
        ${a.notes ? `<div style="margin-top:10px;font-size:12.5px;color:var(--text-secondary)">${esc(a.notes)}</div>` : ""}
      </div>

      <div class="detail-section">
        <div class="detail-section-title">${esc(t("nav.pmPlans"))} (${(a.pm_plans || []).length})</div>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Code</th><th>Title</th><th>Freq</th><th>Next Due</th></tr></thead>
            <tbody>${pmRows || `<tr><td colspan="4" style="color:var(--text-muted)">-</td></tr>`}</tbody>
          </table>
        </div>
      </div>

      <div class="detail-section" style="margin-bottom:0">
        <div class="detail-section-title">${esc(t("nav.workOrders"))} (${(a.work_orders || []).length})</div>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>WO #</th><th>Title</th><th>Type</th><th>Status</th><th>Downtime</th><th style="text-align:right">Cost</th></tr></thead>
            <tbody>${woRows || `<tr><td colspan="6" style="color:var(--text-muted)">-</td></tr>`}</tbody>
          </table>
        </div>
      </div>
    `;

    this.openModal({
      title: localizedName(a.name, a.name_th),
      subtitle: localizedSubName(a.name, a.name_th),
      body,
      size: "modal-lg",
      footer: `
        <button class="btn btn-secondary" id="aPrintBtn">🖨 ${esc(t("action.print"))}</button>
        <button class="btn btn-warning" id="aNewWOBtn">+ ${esc(t("action.newWO"))}</button>
        <button class="btn btn-secondary" id="aEditBtn">${esc(t("action.edit"))}</button>
        <button class="btn btn-primary" id="aCloseBtn">${esc(t("action.close"))}</button>
      `,
    });

    document.getElementById("aCloseBtn").onclick = () => this.closeModal();
    document.getElementById("aEditBtn").onclick = () => this.openAssetForm(a);
    document.getElementById("aNewWOBtn").onclick = () => this.openWorkOrderForm(a.id);
    document.getElementById("aPrintBtn").onclick = () => this.printAssetCard(a);
  },

  openMeterModal(asset) {
    this.openModal({
      title: `${t("action.meter")}: ${asset.asset_code}`,
      subtitle: localizedName(asset.name, asset.name_th),
      size: "modal-sm",
      body: `
        <div class="form-field">
          <label class="form-label">${esc(t("form.runtimeHours"))}</label>
          <input id="meterInput" type="number" step="0.5" min="0" class="input" value="${asset.runtime_hours}" />
        </div>
      `,
      footer: `
        <button class="btn btn-secondary" id="mCancel">${esc(t("action.cancel"))}</button>
        <button class="btn btn-primary" id="mSave">${esc(t("action.save"))}</button>
      `,
    });
    document.getElementById("mCancel").onclick = () => this.closeModal();
    document.getElementById("mSave").onclick = async () => {
      const hrs = Number(document.getElementById("meterInput").value);
      try {
        await API.updateAssetMeter(asset.id, hrs);
        showToast(t("msg.saved"), "success");
        this.closeModal();
        await this.renderCurrentView(true);
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  },

  /* ── WORK ORDER MODALS ─────────────────────────────────────────────────── */
  async openWorkOrderForm(preselectedAssetId = null) {
    const assets = await API.getAssets();
    const today = new Date().toISOString().slice(0, 10);
    const body = `
      <form id="woCreateForm" class="form-grid">
        <div class="form-field full">
          <label class="form-label">${esc(t("col.title"))} <span class="req">*</span></label>
          <input name="title" class="input" required placeholder="e.g. Hydraulic oil pressure drop / เปลี่ยนซีลกระบอกไฮดรอลิก" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.asset"))} <span class="req">*</span></label>
          <select name="asset_id" class="select" required>
            ${assets
              .map(
                (a) =>
                  `<option value="${a.id}" ${Number(preselectedAssetId) === a.id ? "selected" : ""}>${esc(a.asset_code)} — ${esc(localizedName(a.name, a.name_th))}</option>`
              )
              .join("")}
          </select>
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.type"))}</label>
          <select name="wo_type" class="select">
            ${["Corrective", "Emergency", "Preventive", "Inspection"]
              .map((v) => `<option value="${v}">${esc(t(`woType.${v}`))}</option>`)
              .join("")}
          </select>
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.priority"))}</label>
          <select name="priority" class="select">
            ${["Critical", "High", "Medium", "Low"]
              .map((v) => `<option value="${v}" ${v === "High" ? "selected" : ""}>${esc(t(`prio.${v}`))}</option>`)
              .join("")}
          </select>
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.dueDate"))}</label>
          <input name="due_date" type="date" class="input" value="${today}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.requester"))}</label>
          <input name="requester" class="input" placeholder="Line Supervisor / Operator" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.assignedTo"))}</label>
          <input name="assigned_to" class="input" placeholder="Somchai K. (Mechanical)" />
        </div>
        <div class="form-field full">
          <label class="form-label">${esc(t("form.description"))}</label>
          <textarea name="description" class="textarea"></textarea>
        </div>
        <div class="form-field full">
          <label class="checkbox-row">
            <input type="checkbox" name="sync_asset_status" checked />
            <span>${esc(t("form.syncAsset"))}</span>
          </label>
        </div>
      </form>
    `;

    this.openModal({
      title: t("action.newWO"),
      body,
      footer: `
        <button class="btn btn-secondary" id="wCancel">${esc(t("action.cancel"))}</button>
        <button class="btn btn-primary" id="wCreate">${esc(t("action.save"))}</button>
      `,
    });

    document.getElementById("wCancel").onclick = () => this.closeModal();
    document.getElementById("wCreate").onclick = async () => {
      const form = document.getElementById("woCreateForm");
      if (!form.reportValidity()) return;
      const fd = new FormData(form);
      const data = Object.fromEntries(fd.entries());
      data.asset_id = Number(data.asset_id);
      data.sync_asset_status = form.querySelector('[name="sync_asset_status"]').checked;
      try {
        await API.createWorkOrder(data);
        showToast(t("msg.saved"), "success");
        this.closeModal();
        await this.renderCurrentView(true);
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  },

  async openWorkOrderDetail(woId) {
    const [wo, allParts] = await Promise.all([API.getWorkOrder(woId), API.getSpareParts()]);
    const statuses = ["Open", "In Progress", "Waiting Parts", "Completed", "Closed", "Cancelled"];
    const failureCodes = ["", "Mechanical", "Electrical", "Hydraulic", "Pneumatic", "PLC/Control", "Wear & Tear", "Operator Error", "Lubrication", "Other"];

    let checklistState = (wo.checklist || []).map((c) => ({ task: c.task, done: Boolean(c.done) }));
    let selectedStatus = wo.status;

    const renderChecklistHTML = () =>
      checklistState
        .map(
          (item, i) => `
        <label class="checklist-item ${item.done ? "done" : ""}">
          <input type="checkbox" data-chk-idx="${i}" ${item.done ? "checked" : ""} />
          <span style="flex:1">${esc(item.task)}</span>
        </label>
      `
        )
        .join("");

    const partsRows = (wo.parts_used || [])
      .map(
        (p) => `
      <tr>
        <td><span class="mono-code">${esc(p.part_number)}</span></td>
        <td>${esc(localizedName(p.part_name, p.part_name_th))}</td>
        <td>${fmtNum(p.quantity, 2)} ${esc(p.unit)}</td>
        <td style="text-align:right">${fmtMoneyExact(p.unit_cost)}</td>
        <td style="text-align:right;font-weight:600">${fmtMoneyExact(p.total_cost)}</td>
        <td style="text-align:right">
          <button type="button" class="btn btn-ghost btn-xs" data-remove-part="${p.id}" title="Return to stock">✕</button>
        </td>
      </tr>
    `
      )
      .join("");

    const partOptions = allParts
      .map(
        (p) =>
          `<option value="${p.id}" ${p.quantity <= 0 ? "disabled" : ""}>${esc(p.part_number)} — ${esc(localizedName(p.name, p.name_th))} (${fmtNum(p.quantity, 1)} ${esc(p.unit)} · ${fmtMoney(p.unit_cost)})</option>`
      )
      .join("");

    const body = `
      <div style="display:flex;align-items:center;gap:8px;margin-bottom:12px;flex-wrap:wrap">
        <span class="mono-code" style="font-size:13.5px">${esc(wo.wo_number)}</span>
        ${Views.badgeWOType(wo.wo_type)}
        ${Views.badgePriority(wo.priority)}
        <span class="pill pill-gray">${esc(wo.asset_code)} · ${esc(localizedName(wo.asset_name, wo.asset_name_th))}</span>
      </div>

      <div class="stepper" id="woStepper">
        ${statuses
          .map(
            (st) =>
              `<button type="button" class="step-btn ${selectedStatus === st ? "active" : ""}" data-wo-step="${st}">${esc(t(`woStatus.${st}`))}</button>`
          )
          .join("")}
      </div>

      <form id="woEditForm" class="form-grid-3" style="margin-bottom:16px">
        <div class="form-field full">
          <label class="form-label">${esc(t("col.title"))}</label>
          <input name="title" class="input" required value="${esc(wo.title)}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.assignedTo"))}</label>
          <input name="assigned_to" class="input" value="${esc(wo.assigned_to)}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.priority"))}</label>
          <select name="priority" class="select">
            ${["Critical", "High", "Medium", "Low"]
              .map((v) => `<option value="${v}" ${wo.priority === v ? "selected" : ""}>${esc(t(`prio.${v}`))}</option>`)
              .join("")}
          </select>
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.dueDate"))}</label>
          <input name="due_date" type="date" class="input" value="${esc(wo.due_date)}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.downtimeHours"))}</label>
          <input name="downtime_hours" type="number" step="0.25" min="0" class="input" value="${wo.downtime_hours}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.laborHours"))}</label>
          <input name="labor_hours" type="number" step="0.25" min="0" class="input" value="${wo.labor_hours}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.laborRate"))}</label>
          <input name="labor_rate" type="number" step="10" min="0" class="input" value="${wo.labor_rate}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.failureCode"))}</label>
          <select name="failure_code" class="select">
            ${failureCodes.map((fc) => `<option value="${fc}" ${wo.failure_code === fc ? "selected" : ""}>${esc(fc || "-")}</option>`).join("")}
          </select>
        </div>
        <div class="form-field" style="grid-column:span 2">
          <label class="form-label">${esc(t("form.rootCause"))}</label>
          <input name="root_cause" class="input" value="${esc(wo.root_cause)}" />
        </div>
        <div class="form-field full">
          <label class="form-label">${esc(t("form.description"))}</label>
          <textarea name="description" class="textarea" style="min-height:56px">${esc(wo.description)}</textarea>
        </div>
        <div class="form-field full">
          <label class="form-label">${esc(t("form.resolution"))}</label>
          <textarea name="resolution" class="textarea" style="min-height:56px">${esc(wo.resolution)}</textarea>
        </div>
        <div class="form-field full">
          <label class="checkbox-row">
            <input type="checkbox" name="sync_asset_status" checked />
            <span>${esc(t("form.syncAsset"))}</span>
          </label>
        </div>
      </form>

      ${
        checklistState.length
          ? `
      <div class="detail-section">
        <div class="detail-section-title">${esc(t("form.checklist"))}</div>
        <div class="checklist-list" id="woChecklistBox">${renderChecklistHTML()}</div>
      </div>`
          : ""
      }

      <div class="detail-section" style="margin-bottom:0">
        <div class="detail-section-title">
          <span>${esc(t("form.partsUsed"))}</span>
          <span style="color:var(--text-primary)">Labor: ${fmtMoney(wo.labor_cost)} · Parts: ${fmtMoney(wo.parts_cost)} · Total: ${fmtMoney(wo.total_cost)}</span>
        </div>
        <div style="display:flex;gap:8px;margin-bottom:12px;flex-wrap:wrap">
          <select id="issuePartSelect" class="select" style="flex:1;min-width:220px">
            <option value="">${esc(t("form.selectPart"))}</option>
            ${partOptions}
          </select>
          <input id="issuePartQty" type="number" step="1" min="0.1" value="1" class="input" style="width:90px" />
          <button type="button" class="btn btn-success btn-sm" id="issuePartBtn">+ ${esc(t("action.issuePart"))}</button>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr><th>Part #</th><th>Name</th><th>Qty</th><th style="text-align:right">Unit</th><th style="text-align:right">Total</th><th></th></tr>
            </thead>
            <tbody id="woPartsTbody">
              ${partsRows || `<tr><td colspan="6" style="color:var(--text-muted);text-align:center">-</td></tr>`}
            </tbody>
          </table>
        </div>
      </div>
    `;

    this.openModal({
      title: `${wo.wo_number} — ${wo.title}`,
      subtitle: `${wo.asset_code} (${wo.asset_location})`,
      body,
      size: "modal-lg",
      footer: `
        <button class="btn btn-secondary" id="woPrintBtn">🖨 ${esc(t("action.print"))}</button>
        <button class="btn btn-secondary" id="woCloseBtn">${esc(t("action.cancel"))}</button>
        <button class="btn btn-primary" id="woSaveBtn">${esc(t("action.save"))}</button>
      `,
    });

    // Status stepper interaction
    document.getElementById("woStepper").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-wo-step]");
      if (!btn) return;
      selectedStatus = btn.dataset.woStep;
      document.querySelectorAll("#woStepper .step-btn").forEach((b) => {
        b.classList.toggle("active", b.dataset.woStep === selectedStatus);
      });
    });

    // Checklist toggles
    const chkBox = document.getElementById("woChecklistBox");
    if (chkBox) {
      chkBox.addEventListener("change", (e) => {
        const idx = Number(e.target.dataset.chkIdx);
        if (!Number.isNaN(idx) && checklistState[idx]) {
          checklistState[idx].done = e.target.checked;
          e.target.closest(".checklist-item").classList.toggle("done", e.target.checked);
        }
      });
    }

    // Issue spare part
    document.getElementById("issuePartBtn").onclick = async () => {
      const partId = Number(document.getElementById("issuePartSelect").value);
      const qty = Number(document.getElementById("issuePartQty").value);
      if (!partId || !(qty > 0)) return;
      try {
        await API.addWorkOrderPart(woId, {
          spare_part_id: partId,
          quantity: qty,
          performed_by: wo.assigned_to || "Technician",
        });
        showToast(t("msg.partIssued"), "success");
        await this.renderCurrentView(false);
        await this.openWorkOrderDetail(woId);
      } catch (err) {
        showToast(err.message, "error");
      }
    };

    // Return spare part
    document.getElementById("woPartsTbody").addEventListener("click", async (e) => {
      const btn = e.target.closest("[data-remove-part]");
      if (!btn) return;
      try {
        await API.removeWorkOrderPart(woId, Number(btn.dataset.removePart));
        showToast(t("msg.partReturned"), "info");
        await this.renderCurrentView(false);
        await this.openWorkOrderDetail(woId);
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    document.getElementById("woPrintBtn").onclick = () => this.printWorkOrder(woId);
    document.getElementById("woCloseBtn").onclick = () => this.closeModal();
    document.getElementById("woSaveBtn").onclick = async () => {
      const form = document.getElementById("woEditForm");
      if (!form.reportValidity()) return;
      const fd = new FormData(form);
      const data = Object.fromEntries(fd.entries());
      data.status = selectedStatus;
      data.downtime_hours = Number(data.downtime_hours || 0);
      data.labor_hours = Number(data.labor_hours || 0);
      data.labor_rate = Number(data.labor_rate || 350);
      data.sync_asset_status = form.querySelector('[name="sync_asset_status"]').checked;
      data.checklist = checklistState;
      try {
        await API.updateWorkOrder(woId, data);
        showToast(t("msg.saved"), "success");
        this.closeModal();
        await this.renderCurrentView(true);
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  },

  /* ── PM PLAN MODAL ─────────────────────────────────────────────────────── */
  async openPMForm(pm) {
    const isEdit = Boolean(pm);
    const assets = await API.getAssets();
    const freqs = [
      ["Daily", 1], ["Weekly", 7], ["Bi-Weekly", 14], ["Monthly", 30],
      ["Quarterly", 90], ["Semi-Annual", 180], ["Annual", 365], ["Custom", 30],
    ];
    const nextDefault = new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10);
    const checklistText = (pm?.checklist || []).join("\n");

    const body = `
      <form id="pmForm" class="form-grid">
        <div class="form-field">
          <label class="form-label">${esc(t("col.asset"))} <span class="req">*</span></label>
          <select name="asset_id" class="select" required>
            ${assets
              .map(
                (a) =>
                  `<option value="${a.id}" ${pm?.asset_id === a.id ? "selected" : ""}>${esc(a.asset_code)} — ${esc(localizedName(a.name, a.name_th))}</option>`
              )
              .join("")}
          </select>
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.pmCode"))}</label>
          <input name="pm_code" class="input" value="${esc(pm?.pm_code || "")}" placeholder="Auto (PM-008)" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.pmTitleEn"))} <span class="req">*</span></label>
          <input name="title" class="input" required value="${esc(pm?.title || "")}" placeholder="Monthly Bearing & Oil Check" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.pmTitleTh"))}</label>
          <input name="title_th" class="input" value="${esc(pm?.title_th || "")}" placeholder="ตรวจเช็คตลับลูกปืนและน้ำมันหล่อลื่นรายเดือน" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.frequency"))}</label>
          <select name="frequency" id="pmFreqSel" class="select">
            ${freqs
              .map(([f]) => `<option value="${f}" ${(pm?.frequency || "Monthly") === f ? "selected" : ""}>${esc(t(`freq.${f}`))}</option>`)
              .join("")}
          </select>
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.intervalDays"))}</label>
          <input name="interval_days" id="pmIntervalInput" type="number" min="1" max="1825" class="input" value="${pm?.interval_days ?? 30}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.nextDue"))} <span class="req">*</span></label>
          <input name="next_due_date" type="date" class="input" required value="${esc(pm?.next_due_date || nextDefault)}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.priority"))}</label>
          <select name="priority" class="select">
            ${["Critical", "High", "Medium", "Low"]
              .map((v) => `<option value="${v}" ${(pm?.priority || "Medium") === v ? "selected" : ""}>${esc(t(`prio.${v}`))}</option>`)
              .join("")}
          </select>
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.assignedTo"))}</label>
          <input name="assigned_to" class="input" value="${esc(pm?.assigned_to || "")}" placeholder="Somchai K. (Mechanical)" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.estHours"))}</label>
          <input name="estimated_hours" type="number" step="0.5" min="0" class="input" value="${pm?.estimated_hours ?? 2}" />
        </div>
        <div class="form-field full">
          <label class="form-label">${esc(t("form.checklist"))} (1 task / line)</label>
          <textarea name="checklist_text" class="textarea" style="min-height:95px" placeholder="Inspect belt tension&#10;Check bearing temperature&#10;Clean air filter">${esc(checklistText)}</textarea>
        </div>
        <div class="form-field full">
          <label class="form-label">${esc(t("form.notes"))}</label>
          <textarea name="notes" class="textarea" style="min-height:56px">${esc(pm?.notes || "")}</textarea>
        </div>
        <div class="form-field full">
          <label class="checkbox-row">
            <input type="checkbox" name="is_active" ${(pm ? pm.is_active : true) ? "checked" : ""} />
            <span>${esc(t("form.isActive"))}</span>
          </label>
        </div>
      </form>
    `;

    this.openModal({
      title: isEdit ? `${t("action.edit")}: ${pm.pm_code}` : t("action.newPM"),
      body,
      footer: `
        <button class="btn btn-secondary" id="pmCancel">${esc(t("action.cancel"))}</button>
        <button class="btn btn-primary" id="pmSave">${esc(t("action.save"))}</button>
      `,
    });

    const freqMap = Object.fromEntries(freqs);
    document.getElementById("pmFreqSel").onchange = (e) => {
      if (e.target.value !== "Custom") {
        document.getElementById("pmIntervalInput").value = freqMap[e.target.value] || 30;
      }
    };

    document.getElementById("pmCancel").onclick = () => this.closeModal();
    document.getElementById("pmSave").onclick = async () => {
      const form = document.getElementById("pmForm");
      if (!form.reportValidity()) return;
      const fd = new FormData(form);
      const data = Object.fromEntries(fd.entries());
      data.asset_id = Number(data.asset_id);
      data.interval_days = Number(data.interval_days || 30);
      data.estimated_hours = Number(data.estimated_hours || 1);
      data.is_active = form.querySelector('[name="is_active"]').checked;
      data.checklist = (data.checklist_text || "")
        .split(/\r?\n/)
        .map((s) => s.trim())
        .filter(Boolean);
      delete data.checklist_text;
      if (!data.pm_code) delete data.pm_code;
      try {
        if (isEdit) await API.updatePMPlan(pm.id, data);
        else await API.createPMPlan(data);
        showToast(t("msg.saved"), "success");
        this.closeModal();
        await this.renderCurrentView(true);
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  },

  /* ── SPARE PART MODALS ─────────────────────────────────────────────────── */
  openPartForm(part) {
    const isEdit = Boolean(part);
    const cats = [
      "Bearings", "Belts & Chains", "Seals & Gaskets", "Electrical",
      "Sensors & PLC", "Filters", "Lubricants", "Pneumatics & Hydraulics",
      "Fasteners", "Other",
    ];
    const body = `
      <form id="partForm" class="form-grid">
        <div class="form-field">
          <label class="form-label">${esc(t("col.partNumber"))} <span class="req">*</span></label>
          <input name="part_number" class="input" required value="${esc(part?.part_number || "")}" placeholder="SP-BRG-6206" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.category"))}</label>
          <select name="category" class="select">
            ${cats.map((c) => `<option value="${c}" ${(part?.category || "Other") === c ? "selected" : ""}>${esc(c)}</option>`).join("")}
          </select>
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.partNameEn"))} <span class="req">*</span></label>
          <input name="name" class="input" required value="${esc(part?.name || "")}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.partNameTh"))}</label>
          <input name="name_th" class="input" value="${esc(part?.name_th || "")}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.bin"))}</label>
          <input name="warehouse_location" class="input" value="${esc(part?.warehouse_location || "")}" placeholder="Rack A-02-01" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.unit"))}</label>
          <input name="unit" class="input" value="${esc(part?.unit || "pcs")}" placeholder="pcs / set / pail / L" />
        </div>
        ${
          !isEdit
            ? `
        <div class="form-field">
          <label class="form-label">${esc(t("form.qty"))}</label>
          <input name="quantity" type="number" step="0.1" min="0" class="input" value="0" />
        </div>`
            : ""
        }
        <div class="form-field">
          <label class="form-label">${esc(t("form.minStock"))}</label>
          <input name="min_stock" type="number" step="0.1" min="0" class="input" value="${part?.min_stock ?? 5}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("col.unitCost"))} (THB)</label>
          <input name="unit_cost" type="number" step="0.01" min="0" class="input" value="${part?.unit_cost ?? 0}" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.supplier"))}</label>
          <input name="supplier" class="input" value="${esc(part?.supplier || "")}" />
        </div>
        <div class="form-field full">
          <label class="form-label">${esc(t("form.compatibleAssets"))}</label>
          <input name="compatible_assets" class="input" value="${esc(part?.compatible_assets || "")}" placeholder="CNC-001, COMP-001" />
        </div>
        <div class="form-field full">
          <label class="form-label">${esc(t("form.notes"))}</label>
          <textarea name="notes" class="textarea" style="min-height:56px">${esc(part?.notes || "")}</textarea>
        </div>
      </form>
    `;

    this.openModal({
      title: isEdit ? `${t("action.edit")}: ${part.part_number}` : t("action.newPart"),
      body,
      footer: `
        <button class="btn btn-secondary" id="spCancel">${esc(t("action.cancel"))}</button>
        <button class="btn btn-primary" id="spSave">${esc(t("action.save"))}</button>
      `,
    });

    document.getElementById("spCancel").onclick = () => this.closeModal();
    document.getElementById("spSave").onclick = async () => {
      const form = document.getElementById("partForm");
      if (!form.reportValidity()) return;
      const fd = new FormData(form);
      const data = Object.fromEntries(fd.entries());
      if (!isEdit) data.quantity = Number(data.quantity || 0);
      data.min_stock = Number(data.min_stock || 0);
      data.unit_cost = Number(data.unit_cost || 0);
      try {
        if (isEdit) await API.updateSparePart(part.id, data);
        else await API.createSparePart(data);
        showToast(t("msg.saved"), "success");
        this.closeModal();
        await this.renderCurrentView(true);
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  },

  openStockMoveModal(part, defaultType = "IN") {
    const body = `
      <div class="detail-section" style="margin-bottom:14px">
        <div style="display:flex;justify-content:space-between;align-items:center">
          <div>
            <span class="mono-code">${esc(part.part_number)}</span>
            <strong style="margin-left:8px">${esc(localizedName(part.name, part.name_th))}</strong>
          </div>
          <span class="pill pill-blue">${fmtNum(part.quantity, 1)} ${esc(part.unit)}</span>
        </div>
      </div>
      <form id="stockForm" class="form-grid">
        <div class="form-field full">
          <label class="form-label">${esc(t("form.txType"))}</label>
          <select name="tx_type" class="select">
            <option value="IN" ${defaultType === "IN" ? "selected" : ""}>${esc(t("form.txIn"))}</option>
            <option value="OUT" ${defaultType === "OUT" ? "selected" : ""}>${esc(t("form.txOut"))}</option>
            <option value="ADJUST" ${defaultType === "ADJUST" ? "selected" : ""}>${esc(t("form.txAdjust"))}</option>
          </select>
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.qty"))} (${esc(part.unit)}) <span class="req">*</span></label>
          <input name="quantity" type="number" step="0.1" min="0" required class="input" value="5" />
        </div>
        <div class="form-field">
          <label class="form-label">${esc(t("form.reference"))}</label>
          <input name="reference" class="input" placeholder="PO-2026-0142" />
        </div>
        <div class="form-field full">
          <label class="form-label">${esc(t("form.performedBy"))}</label>
          <input name="performed_by" class="input" value="Storekeeper" />
        </div>
        <div class="form-field full">
          <label class="form-label">${esc(t("form.notes"))}</label>
          <input name="notes" class="input" />
        </div>
      </form>
    `;

    this.openModal({
      title: `${t("action.stockMove")}: ${part.part_number}`,
      size: "modal-sm",
      body,
      footer: `
        <button class="btn btn-secondary" id="stCancel">${esc(t("action.cancel"))}</button>
        <button class="btn btn-success" id="stSave">${esc(t("action.save"))}</button>
      `,
    });

    document.getElementById("stCancel").onclick = () => this.closeModal();
    document.getElementById("stSave").onclick = async () => {
      const form = document.getElementById("stockForm");
      if (!form.reportValidity()) return;
      const fd = new FormData(form);
      const data = Object.fromEntries(fd.entries());
      data.quantity = Number(data.quantity);
      try {
        await API.adjustStock(part.id, data);
        showToast(t("msg.stockUpdated"), "success");
        this.closeModal();
        await this.renderCurrentView(true);
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  },

  async openPartLedger(partId) {
    const p = await API.getSparePart(partId);
    const txRows = (p.transactions || [])
      .map((tx) => {
        const sign = tx.quantity_change > 0 ? "+" : "";
        const pillCls = tx.tx_type === "IN" ? "pill-green" : tx.tx_type === "OUT" ? "pill-red" : "pill-blue";
        return `
        <tr>
          <td style="white-space:nowrap">${esc(tx.created_at.replace("T", " "))}</td>
          <td><span class="pill ${pillCls}">${esc(tx.tx_type)}</span></td>
          <td style="font-weight:700">${sign}${fmtNum(tx.quantity_change, 2)}</td>
          <td>${fmtNum(tx.balance_after, 2)} ${esc(p.unit)}</td>
          <td><span class="mono-code">${esc(tx.reference || "-")}</span></td>
          <td>${esc(tx.performed_by)}<div class="cell-sub">${esc(tx.notes)}</div></td>
        </tr>
      `;
      })
      .join("");

    const body = `
      <div class="detail-section">
        <div class="spec-grid">
          <div><div class="spec-item-label">${esc(t("col.bin"))}</div><div class="spec-item-val">${esc(p.warehouse_location || "-")}</div></div>
          <div><div class="spec-item-label">${esc(t("col.stock"))}</div><div class="spec-item-val">${fmtNum(p.quantity, 1)} / Min ${fmtNum(p.min_stock, 0)} ${esc(p.unit)}</div></div>
          <div><div class="spec-item-label">${esc(t("col.unitCost"))}</div><div class="spec-item-val">${fmtMoneyExact(p.unit_cost)}</div></div>
          <div><div class="spec-item-label">${esc(t("form.supplier"))}</div><div class="spec-item-val">${esc(p.supplier || "-")}</div></div>
          <div style="grid-column:span 2"><div class="spec-item-label">${esc(t("form.compatibleAssets"))}</div><div class="spec-item-val">${esc(p.compatible_assets || "-")}</div></div>
        </div>
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Date/Time</th><th>Type</th><th>Delta</th><th>Balance</th><th>Ref</th><th>By / Notes</th></tr></thead>
          <tbody>${txRows || `<tr><td colspan="6" class="empty-state">-</td></tr>`}</tbody>
        </table>
      </div>
    `;

    this.openModal({
      title: `${p.part_number} — ${localizedName(p.name, p.name_th)}`,
      subtitle: localizedSubName(p.name, p.name_th),
      size: "modal-lg",
      body,
      footer: `
        <button class="btn btn-success" id="plMoveBtn">± ${esc(t("action.stockMove"))}</button>
        <button class="btn btn-primary" id="plCloseBtn">${esc(t("action.close"))}</button>
      `,
    });
    document.getElementById("plCloseBtn").onclick = () => this.closeModal();
    document.getElementById("plMoveBtn").onclick = () => this.openStockMoveModal(p, "IN");
  },

  /* ── PRINT & CSV EXPORT ────────────────────────────────────────────────── */
  async printWorkOrder(woId) {
    const wo = await API.getWorkOrder(woId);
    const sheet = document.getElementById("printSheet");
    const chkRows = (wo.checklist || [])
      .map((c, idx) => `<tr><td style="width:40px;text-align:center">${c.done ? "☑" : "☐"}</td><td>${idx + 1}. ${esc(c.task)}</td></tr>`)
      .join("");
    const partRows = (wo.parts_used || [])
      .map(
        (p) =>
          `<tr><td>${esc(p.part_number)}</td><td>${esc(localizedName(p.part_name, p.part_name_th))}</td><td>${p.quantity} ${esc(p.unit)}</td><td>${fmtMoneyExact(p.total_cost)}</td></tr>`
      )
      .join("");

    sheet.innerHTML = `
      <div class="print-header">
        <div>
          <h2 style="margin:0">MAINTENANCE WORK ORDER / ใบงานแจ้งซ่อมบำรุง</h2>
          <div style="font-size:10pt;color:#475569">FactoryCore CMMS · Industrial Maintenance Department</div>
        </div>
        <div style="text-align:right">
          <div style="font-size:14pt;font-weight:700">${esc(wo.wo_number)}</div>
          <div style="font-size:10pt">Status: ${esc(wo.status)} · Priority: ${esc(wo.priority)}</div>
        </div>
      </div>
      <div class="print-grid">
        <div><strong>Title:</strong> ${esc(wo.title)}</div>
        <div><strong>Type:</strong> ${esc(wo.wo_type)}</div>
        <div><strong>Asset:</strong> ${esc(wo.asset_code)} — ${esc(localizedName(wo.asset_name, wo.asset_name_th))}</div>
        <div><strong>Location:</strong> ${esc(wo.asset_location)}</div>
        <div><strong>Requester:</strong> ${esc(wo.requester || "-")}</div>
        <div><strong>Technician:</strong> ${esc(wo.assigned_to || "-")}</div>
        <div><strong>Due Date:</strong> ${esc(wo.due_date || "-")}</div>
        <div><strong>Downtime / Labor:</strong> ${wo.downtime_hours}h / ${wo.labor_hours}h (${fmtMoneyExact(wo.total_cost)})</div>
      </div>
      <div class="print-box">
        <strong>Problem Description / อาการที่พบ:</strong>
        <p style="margin:6px 0 0">${esc(wo.description || "-")}</p>
      </div>
      ${
        chkRows
          ? `<div class="print-box"><strong>Maintenance Checklist / รายการตรวจเช็ค:</strong>
             <table class="print-table"><tbody>${chkRows}</tbody></table></div>`
          : ""
      }
      <div class="print-box">
        <strong>Spare Parts Used / อะไหล่ที่เบิกใช้:</strong>
        <table class="print-table">
          <thead><tr><th>Part #</th><th>Description</th><th>Qty</th><th>Cost</th></tr></thead>
          <tbody>${partRows || `<tr><td colspan="4" style="text-align:center">-</td></tr>`}</tbody>
        </table>
      </div>
      <div class="print-box">
        <strong>Failure Code:</strong> ${esc(wo.failure_code || "-")} &nbsp;|&nbsp; <strong>Root Cause:</strong> ${esc(wo.root_cause || "-")}
        <div style="margin-top:6px"><strong>Resolution / ผลการซ่อม:</strong> ${esc(wo.resolution || "-")}</div>
      </div>
      <div class="print-sigs">
        <div class="print-sig-line">Requester / ผู้แจ้งซ่อม<br/>Date: ____/____/______</div>
        <div class="print-sig-line">Technician / ช่างผู้ปฏิบัติงาน<br/>Date: ____/____/______</div>
        <div class="print-sig-line">Maintenance Supervisor / ผู้อนุมัติปิดงาน<br/>Date: ____/____/______</div>
      </div>
    `;
    window.print();
  },

  printAssetCard(a) {
    const sheet = document.getElementById("printSheet");
    sheet.innerHTML = `
      <div class="print-header">
        <div>
          <h2 style="margin:0">EQUIPMENT SPECIFICATION CARD / ทะเบียนประวัติเครื่องจักร</h2>
          <div style="font-size:10pt;color:#475569">FactoryCore CMMS</div>
        </div>
        <div style="text-align:right">
          <div style="font-size:16pt;font-weight:700">${esc(a.asset_code)}</div>
          <div>Status: ${esc(a.status)} · Criticality: ${esc(a.criticality)}</div>
        </div>
      </div>
      <div class="print-box">
        <div class="print-grid">
          <div><strong>Name (EN):</strong> ${esc(a.name)}</div>
          <div><strong>Name (TH):</strong> ${esc(a.name_th || "-")}</div>
          <div><strong>Category:</strong> ${esc(a.category)}</div>
          <div><strong>Location:</strong> ${esc(a.location)}</div>
          <div><strong>Department:</strong> ${esc(a.department || "-")}</div>
          <div><strong>Manufacturer / Model:</strong> ${esc(a.manufacturer)} ${esc(a.model)}</div>
          <div><strong>Serial Number:</strong> ${esc(a.serial_number || "-")}</div>
          <div><strong>Install / Warranty:</strong> ${esc(a.install_date || "-")} / ${esc(a.warranty_expiry || "-")}</div>
          <div><strong>Runtime Hours:</strong> ${fmtNum(a.runtime_hours, 1)} hrs</div>
          <div><strong>Purchase Cost:</strong> ${fmtMoney(a.purchase_cost)}</div>
        </div>
        <div><strong>Notes:</strong> ${esc(a.notes || "-")}</div>
      </div>
    `;
    window.print();
  },

  exportCSV(filename, rows, columns) {
    if (!rows || !rows.length) {
      showToast(t("msg.empty"), "warning");
      return;
    }
    const escapeCell = (v) => `"${String(v ?? "").replaceAll('"', '""')}"`;
    const lines = [
      columns.join(","),
      ...rows.map((r) => columns.map((c) => escapeCell(r[c])).join(",")),
    ];
    // UTF-8 BOM ensures Thai text displays properly in Microsoft Excel
    const blob = new Blob(["\uFEFF" + lines.join("\r\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
};

document.addEventListener("DOMContentLoaded", () => App.init());
