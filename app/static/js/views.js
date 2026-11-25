/* HTML View Renderers for Dashboard, Work Orders, Assets, PM Schedules, and Spare Parts */

const Views = {
  badgeAssetStatus(status) {
    const map = {
      Running: { cls: "pill-green", dot: true },
      Warning: { cls: "pill-amber", dot: true },
      "Under Maintenance": { cls: "pill-blue", dot: true },
      Breakdown: { cls: "pill-red", dot: true, pulse: true },
      Decommissioned: { cls: "pill-gray", dot: false },
    };
    const cfg = map[status] || { cls: "pill-gray", dot: false };
    const dot = cfg.dot ? `<span class="pill-dot ${cfg.pulse ? "pulse" : ""}"></span>` : "";
    return `<span class="pill ${cfg.cls}">${dot}${esc(t(`status.${status}`))}</span>`;
  },

  badgeWOStatus(status) {
    const map = {
      Open: "pill-amber",
      "In Progress": "pill-blue",
      "Waiting Parts": "pill-purple",
      Completed: "pill-green",
      Closed: "pill-gray",
      Cancelled: "pill-red",
    };
    return `<span class="pill ${map[status] || "pill-gray"}">${esc(t(`woStatus.${status}`))}</span>`;
  },

  badgeWOType(type) {
    const map = {
      Emergency: "pill-red",
      Corrective: "pill-amber",
      Preventive: "pill-info",
      Inspection: "pill-purple",
    };
    return `<span class="pill ${map[type] || "pill-gray"}">${esc(t(`woType.${type}`))}</span>`;
  },

  badgePriority(prio) {
    const map = {
      Critical: "pill-red",
      High: "pill-amber",
      Medium: "pill-blue",
      Low: "pill-gray",
    };
    return `<span class="pill ${map[prio] || "pill-gray"}">${esc(t(`prio.${prio}`))}</span>`;
  },

  badgePMDue(pm) {
    if (!pm.is_active || pm.due_status === "inactive") {
      return `<span class="pill pill-gray">${esc(t("pmDue.inactive"))}</span>`;
    }
    const d = Number(pm.days_until_due ?? 0);
    if (d < 0) {
      return `<span class="pill pill-red">${esc(t("pmDue.overdue", { d: Math.abs(d) }))}</span>`;
    }
    if (d === 0) {
      return `<span class="pill pill-amber">${esc(t("pmDue.today"))}</span>`;
    }
    if (d <= 7) {
      return `<span class="pill pill-amber">${esc(t("pmDue.soon", { d }))}</span>`;
    }
    return `<span class="pill pill-green">${esc(t("pmDue.scheduled", { d }))}</span>`;
  },

  badgeStockStatus(status) {
    const map = { out: "pill-red", low: "pill-amber", ok: "pill-green" };
    return `<span class="pill ${map[status] || "pill-gray"}">${esc(t(`stock.${status}`))}</span>`;
  },

  /* ── 1. DASHBOARD VIEW ─────────────────────────────────────────────────── */
  dashboard(d) {
    const { assets, work_orders: wo, reliability: rel, costs, inventory: inv } = d;

    const kpis = `
      <section class="kpi-grid">
        <div class="kpi-card" style="--kpi-accent:#10b981">
          <div class="kpi-label">${esc(t("kpi.availability"))}</div>
          <div class="kpi-value">${assets.availability_pct}%</div>
          <div class="kpi-sub">${esc(t("kpi.runningOf", { running: assets.running, active: assets.active }))}</div>
        </div>

        <div class="kpi-card" style="--kpi-accent:#2563eb">
          <div class="kpi-label">${esc(t("kpi.activeWO"))}</div>
          <div class="kpi-value">${wo.active_total}</div>
          <div class="kpi-sub">
            ${
              wo.overdue_count > 0
                ? `<span class="pill pill-red">${esc(t("kpi.overdue", { n: wo.overdue_count }))}</span>`
                : `<span class="pill pill-green">${esc(t("kpi.onTrack"))}</span>`
            }
          </div>
        </div>

        <div class="kpi-card" style="--kpi-accent:#0284c7">
          <div class="kpi-label">${esc(t("kpi.pmCompliance"))}</div>
          <div class="kpi-value">${rel.pm_compliance_pct}%</div>
          <div class="kpi-sub">${esc(t("kpi.pmOverdueSub", { ov: rel.pm_overdue_count, soon: rel.pm_due_soon_count }))}</div>
        </div>

        <div class="kpi-card" style="--kpi-accent:#f59e0b">
          <div class="kpi-label">${esc(t("kpi.mttr"))}</div>
          <div class="kpi-value">${fmtNum(rel.mttr_hours, 1)} <span style="font-size:13px;font-weight:600;color:var(--text-muted)">${esc(t("unit.hrs"))}</span></div>
          <div class="kpi-sub">${esc(t("kpi.mttrSub"))}</div>
        </div>

        <div class="kpi-card" style="--kpi-accent:#7c3aed">
          <div class="kpi-label">${esc(t("kpi.mtbf"))}</div>
          <div class="kpi-value">${fmtNum(rel.mtbf_hours, 0)} <span style="font-size:13px;font-weight:600;color:var(--text-muted)">${esc(t("unit.hrs"))}</span></div>
          <div class="kpi-sub">${esc(t("kpi.mtbfSub", { dt: fmtNum(rel.total_downtime_hours, 1) }))}</div>
        </div>

        <div class="kpi-card" style="--kpi-accent:#0f172a">
          <div class="kpi-label">${esc(t("kpi.totalCost"))}</div>
          <div class="kpi-value" style="font-size:21px">${fmtMoney(costs.total_maintenance_cost)}</div>
          <div class="kpi-sub">${esc(t("kpi.costSub", { labor: fmtMoney(costs.total_labor_cost), parts: fmtMoney(costs.total_parts_cost) }))}</div>
        </div>
      </section>
    `;

    const chartsRow = `
      <section class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">${esc(t("chart.costTrend"))}</h3>
              <div class="card-subtitle">${esc(t("chart.costTrendSub"))}</div>
            </div>
            <div class="chart-legend">
              <span class="legend-item"><span class="legend-swatch" style="background:#2563eb"></span>${esc(t("chart.laborCost"))}</span>
              <span class="legend-item"><span class="legend-swatch" style="background:#06b6d4"></span>${esc(t("chart.partsCost"))}</span>
              <span class="legend-item"><span class="legend-swatch" style="background:#f59e0b"></span>${esc(t("chart.downtime"))}</span>
            </div>
          </div>
          <div class="card-body">
            <div class="chart-box">${Charts.renderCostDowntimeTrend(d.monthly_trends)}</div>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">${esc(t("chart.assetHealth"))}</h3>
              <div class="card-subtitle">${esc(t("chart.assetHealthSub"))}</div>
            </div>
          </div>
          <div class="card-body">
            ${Charts.renderAssetHealth(assets, wo.by_failure_code)}
          </div>
        </div>
      </section>
    `;

    const pmItems = (d.upcoming_pms || [])
      .map(
        (pm) => `
      <div class="alert-row">
        <div class="alert-info">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <span class="mono-code">${esc(pm.pm_code)}</span>
            <span class="cell-main">${esc(localizedName(pm.title, pm.title_th))}</span>
          </div>
          <div class="cell-sub">${esc(pm.asset_code)} · ${esc(localizedName(pm.asset_name, pm.asset_name_th))} · ${esc(pm.next_due_date)}</div>
        </div>
        <div style="display:flex;align-items:center;gap:8px;flex-shrink:0">
          ${Views.badgePMDue({ ...pm, is_active: true })}
          <button class="btn btn-secondary btn-xs" data-action="generate-pm-wo" data-id="${pm.id}">
            ${esc(t("action.generateWO"))}
          </button>
        </div>
      </div>
    `
      )
      .join("");

    const stockItems = (inv.low_stock_items || [])
      .map(
        (p) => `
      <div class="alert-row">
        <div class="alert-info">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <span class="mono-code">${esc(p.part_number)}</span>
            <span class="cell-main">${esc(localizedName(p.name, p.name_th))}</span>
          </div>
          <div class="cell-sub">${esc(p.warehouse_location || "-")} · Min ${fmtNum(p.min_stock, 0)} ${esc(p.unit)}</div>
        </div>
        <div style="display:flex;align-items:center;gap:8px;flex-shrink:0">
          <span class="pill ${p.quantity <= 0 ? "pill-red" : "pill-amber"}">
            ${fmtNum(p.quantity, 1)} / ${fmtNum(p.min_stock, 0)} ${esc(p.unit)}
          </span>
          <button class="btn btn-success btn-xs" data-action="stock-move" data-id="${p.id}" data-default-type="IN">
            + IN
          </button>
        </div>
      </div>
    `
      )
      .join("");

    const alertsRow = `
      <section class="grid-2-equal">
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">${esc(t("chart.upcomingPM"))}</h3>
            <button class="btn btn-ghost btn-xs" data-action="nav" data-view="pm-plans">${esc(t("nav.pmPlans"))} →</button>
          </div>
          <div class="alert-list">
            ${pmItems || `<div class="empty-state">${esc(t("chart.noAlerts"))}</div>`}
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <h3 class="card-title">${esc(t("chart.lowStockAlerts"))}</h3>
            <button class="btn btn-ghost btn-xs" data-action="nav" data-view="spare-parts">${esc(t("nav.spareParts"))} →</button>
          </div>
          <div class="alert-list">
            ${stockItems || `<div class="empty-state">${esc(t("chart.noAlerts"))}</div>`}
          </div>
        </div>
      </section>
    `;

    const recentRows = (d.recent_work_orders || [])
      .map(
        (w) => `
      <tr style="cursor:pointer" data-action="open-wo" data-id="${w.id}">
        <td><span class="mono-code">${esc(w.wo_number)}</span></td>
        <td>
          <div class="cell-main">${esc(w.title)}</div>
          <div class="cell-sub">${esc(w.asset_code)} · ${esc(localizedName(w.asset_name, w.asset_name_th))}</div>
        </td>
        <td>${Views.badgeWOType(w.wo_type)}</td>
        <td>${Views.badgePriority(w.priority)}</td>
        <td>${Views.badgeWOStatus(w.status)}</td>
        <td>${esc(w.assigned_to || "-")}</td>
        <td>${esc(w.due_date || "-")}</td>
        <td style="text-align:right;font-weight:600">${fmtMoney(w.total_cost)}</td>
      </tr>
    `
      )
      .join("");

    const recentCard = `
      <section class="card">
        <div class="card-header">
          <h3 class="card-title">${esc(t("chart.recentWO"))}</h3>
          <button class="btn btn-ghost btn-xs" data-action="nav" data-view="work-orders">${esc(t("nav.workOrders"))} →</button>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>${esc(t("col.woNumber"))}</th>
                <th>${esc(t("col.title"))}</th>
                <th>${esc(t("col.type"))}</th>
                <th>${esc(t("col.priority"))}</th>
                <th>${esc(t("col.status"))}</th>
                <th>${esc(t("col.technician"))}</th>
                <th>${esc(t("col.dueDate"))}</th>
                <th style="text-align:right">${esc(t("col.cost"))}</th>
              </tr>
            </thead>
            <tbody>
              ${recentRows || `<tr><td colspan="8"><div class="empty-state">${esc(t("msg.empty"))}</div></td></tr>`}
            </tbody>
          </table>
        </div>
      </section>
    `;

    return kpis + chartsRow + alertsRow + recentCard;
  },

  /* ── 2. WORK ORDERS VIEW ───────────────────────────────────────────────── */
  workOrders(list, f) {
    const statusTabs = [
      { val: "", label: t("filter.all") },
      { val: "active", label: t("filter.active") },
      { val: "Open", label: t("woStatus.Open") },
      { val: "In Progress", label: t("woStatus.In Progress") },
      { val: "Waiting Parts", label: t("woStatus.Waiting Parts") },
      { val: "Completed", label: t("woStatus.Completed") },
      { val: "Closed", label: t("woStatus.Closed") },
      { val: "__overdue", label: t("filter.overdue") },
    ];

    const activeVal = f.overdue_only ? "__overdue" : f.status || "";

    const rows = list
      .map(
        (w) => `
      <tr>
        <td>
          <span class="mono-code">${esc(w.wo_number)}</span>
          ${w.is_overdue ? `<div style="margin-top:4px"><span class="pill pill-red" style="font-size:10.5px">${esc(t("filter.overdue"))}</span></div>` : ""}
        </td>
        <td>
          <div class="cell-main" style="cursor:pointer;color:var(--primary)" data-action="open-wo" data-id="${w.id}">${esc(w.title)}</div>
          <div class="cell-sub">${esc(w.asset_code)} · ${esc(localizedName(w.asset_name, w.asset_name_th))} (${esc(w.asset_location)})</div>
        </td>
        <td>${Views.badgeWOType(w.wo_type)}</td>
        <td>${Views.badgePriority(w.priority)}</td>
        <td>${Views.badgeWOStatus(w.status)}</td>
        <td>${esc(w.assigned_to || "-")}</td>
        <td>${esc(w.due_date || "-")}</td>
        <td>
          <div class="cell-main">${fmtNum(w.downtime_hours, 1)} ${esc(t("unit.hrs"))}</div>
          <div class="cell-sub">${fmtMoney(w.total_cost)}</div>
        </td>
        <td>
          <div class="row-actions">
            <button class="btn btn-primary btn-xs" data-action="open-wo" data-id="${w.id}">${esc(t("action.view"))}</button>
            <button class="btn btn-secondary btn-xs" data-action="print-wo" data-id="${w.id}" title="${esc(t("action.print"))}">🖨</button>
            <button class="btn btn-ghost btn-xs" data-action="delete-wo" data-id="${w.id}" title="${esc(t("action.delete"))}">✕</button>
          </div>
        </td>
      </tr>
    `
      )
      .join("");

    return `
      <div class="toolbar">
        <div class="filter-tabs">
          ${statusTabs
            .map(
              (tab) =>
                `<button class="filter-tab ${activeVal === tab.val ? "active" : ""}" data-filter-group="wo-status" data-val="${esc(tab.val)}">${esc(tab.label)}</button>`
            )
            .join("")}
        </div>
        <div class="toolbar-group">
          <button class="btn btn-secondary btn-sm" data-action="export-wo">${esc(t("action.exportCSV"))}</button>
          <button class="btn btn-primary btn-sm" data-action="new-wo">+ ${esc(t("action.newWO"))}</button>
        </div>
      </div>

      <div class="toolbar">
        <div class="toolbar-group" style="flex:1">
          <input id="woSearch" class="input search-input" type="search" value="${esc(f.search || "")}" placeholder="${esc(t("filter.searchPlaceholder"))}" />
          <select id="woTypeFilter" class="select">
            <option value="">${esc(t("filter.allTypes"))}</option>
            ${["Corrective", "Preventive", "Emergency", "Inspection"]
              .map((v) => `<option value="${v}" ${f.wo_type === v ? "selected" : ""}>${esc(t(`woType.${v}`))}</option>`)
              .join("")}
          </select>
          <select id="woPrioFilter" class="select">
            <option value="">${esc(t("filter.allPriorities"))}</option>
            ${["Critical", "High", "Medium", "Low"]
              .map((v) => `<option value="${v}" ${f.priority === v ? "selected" : ""}>${esc(t(`prio.${v}`))}</option>`)
              .join("")}
          </select>
        </div>
      </div>

      <div class="card">
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>${esc(t("col.woNumber"))}</th>
                <th>${esc(t("col.title"))}</th>
                <th>${esc(t("col.type"))}</th>
                <th>${esc(t("col.priority"))}</th>
                <th>${esc(t("col.status"))}</th>
                <th>${esc(t("col.technician"))}</th>
                <th>${esc(t("col.dueDate"))}</th>
                <th>${esc(t("col.downtime"))} / ${esc(t("col.cost"))}</th>
                <th style="text-align:right">${esc(t("col.actions"))}</th>
              </tr>
            </thead>
            <tbody>
              ${rows || `<tr><td colspan="9"><div class="empty-state">${esc(t("msg.empty"))}</div></td></tr>`}
            </tbody>
          </table>
        </div>
      </div>
    `;
  },

  /* ── 3. ASSETS VIEW ────────────────────────────────────────────────────── */
  assets(list, f) {
    const statusTabs = [
      { val: "", label: t("filter.all") },
      { val: "Running", label: t("status.Running") },
      { val: "Warning", label: t("status.Warning") },
      { val: "Under Maintenance", label: t("status.Under Maintenance") },
      { val: "Breakdown", label: t("status.Breakdown") },
    ];
    const cats = ["Machinery", "Electrical", "HVAC", "Utility", "Conveyor", "Hydraulics", "Robotics", "Facility"];

    const rows = list
      .map((a) => {
        const sub = localizedSubName(a.name, a.name_th);
        return `
      <tr>
        <td><span class="mono-code">${esc(a.asset_code)}</span></td>
        <td>
          <div class="cell-main" style="cursor:pointer;color:var(--primary)" data-action="view-asset" data-id="${a.id}">${esc(localizedName(a.name, a.name_th))}</div>
          ${sub ? `<div class="cell-sub">${esc(sub)}</div>` : ""}
        </td>
        <td><span class="pill pill-gray">${esc(a.category)}</span></td>
        <td>
          <div class="cell-main">${esc(a.location)}</div>
          <div class="cell-sub">${esc(a.manufacturer)} ${esc(a.model)}</div>
        </td>
        <td>${Views.badgePriority(a.criticality)}</td>
        <td>${Views.badgeAssetStatus(a.status)}</td>
        <td>
          <div style="display:flex;align-items:center;gap:6px">
            <strong>${fmtNum(a.runtime_hours, 1)}</strong>
            <button class="btn btn-ghost btn-xs" data-action="meter-asset" data-id="${a.id}" title="${esc(t("action.meter"))}">⏱</button>
          </div>
        </td>
        <td>
          <div class="cell-main">${a.open_wo_count > 0 ? `<span class="pill pill-amber">${a.open_wo_count}</span>` : "0"}</div>
          <div class="cell-sub">${fmtMoney(a.total_maintenance_cost)}</div>
        </td>
        <td>${esc(a.next_pm_due || "-")}</td>
        <td>
          <div class="row-actions">
            <button class="btn btn-secondary btn-xs" data-action="view-asset" data-id="${a.id}">${esc(t("action.view"))}</button>
            <button class="btn btn-warning btn-xs" data-action="quick-wo-asset" data-id="${a.id}" title="${esc(t("action.newWO"))}">+ WO</button>
            <button class="btn btn-ghost btn-xs" data-action="edit-asset" data-id="${a.id}" title="${esc(t("action.edit"))}">✎</button>
            <button class="btn btn-ghost btn-xs" data-action="delete-asset" data-id="${a.id}" title="${esc(t("action.delete"))}">✕</button>
          </div>
        </td>
      </tr>
    `;
      })
      .join("");

    return `
      <div class="toolbar">
        <div class="filter-tabs">
          ${statusTabs
            .map(
              (tab) =>
                `<button class="filter-tab ${(f.status || "") === tab.val ? "active" : ""}" data-filter-group="asset-status" data-val="${esc(tab.val)}">${esc(tab.label)}</button>`
            )
            .join("")}
        </div>
        <div class="toolbar-group">
          <button class="btn btn-secondary btn-sm" data-action="export-assets">${esc(t("action.exportCSV"))}</button>
          <button class="btn btn-primary btn-sm" data-action="new-asset">+ ${esc(t("action.newAsset"))}</button>
        </div>
      </div>

      <div class="toolbar">
        <div class="toolbar-group" style="flex:1">
          <input id="assetSearch" class="input search-input" type="search" value="${esc(f.search || "")}" placeholder="${esc(t("filter.searchPlaceholder"))}" />
          <select id="assetCatFilter" class="select">
            <option value="">${esc(t("filter.allCategories"))}</option>
            ${cats.map((c) => `<option value="${c}" ${f.category === c ? "selected" : ""}>${esc(c)}</option>`).join("")}
          </select>
          <select id="assetCritFilter" class="select">
            <option value="">${esc(t("filter.allPriorities"))}</option>
            ${["Critical", "High", "Medium", "Low"]
              .map((v) => `<option value="${v}" ${f.criticality === v ? "selected" : ""}>${esc(t(`prio.${v}`))}</option>`)
              .join("")}
          </select>
        </div>
      </div>

      <div class="card">
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>${esc(t("col.code"))}</th>
                <th>${esc(t("col.asset"))}</th>
                <th>${esc(t("col.category"))}</th>
                <th>${esc(t("col.location"))}</th>
                <th>${esc(t("col.criticality"))}</th>
                <th>${esc(t("col.status"))}</th>
                <th>${esc(t("col.runtime"))}</th>
                <th>${esc(t("col.openWO"))} / ${esc(t("col.maintCost"))}</th>
                <th>${esc(t("col.nextPM"))}</th>
                <th style="text-align:right">${esc(t("col.actions"))}</th>
              </tr>
            </thead>
            <tbody>
              ${rows || `<tr><td colspan="10"><div class="empty-state">${esc(t("msg.empty"))}</div></td></tr>`}
            </tbody>
          </table>
        </div>
      </div>
    `;
  },

  /* ── 4. PM SCHEDULES VIEW ──────────────────────────────────────────────── */
  pmPlans(list, f) {
    const activeCount = list.filter((p) => p.is_active).length;
    const overdueCount = list.filter((p) => p.due_status === "overdue").length;
    const soonCount = list.filter((p) => p.due_status === "due_soon").length;
    const freqs = ["Daily", "Weekly", "Bi-Weekly", "Monthly", "Quarterly", "Semi-Annual", "Annual", "Custom"];

    const statusTabs = [
      { val: "", label: t("filter.all") },
      { val: "overdue", label: t("filter.overdue") },
      { val: "due_soon", label: t("filter.dueSoon") },
      { val: "active", label: t("filter.active") },
      { val: "inactive", label: t("filter.inactive") },
    ];

    const rows = list
      .map((p) => {
        const sub = localizedSubName(p.title, p.title_th);
        return `
      <tr>
        <td><span class="mono-code">${esc(p.pm_code)}</span></td>
        <td>
          <div class="cell-main">${esc(localizedName(p.title, p.title_th))}</div>
          ${sub ? `<div class="cell-sub">${esc(sub)}</div>` : ""}
          <div class="cell-sub">${(p.checklist || []).length} checklist items · ~${fmtNum(p.estimated_hours, 1)} ${esc(t("unit.hrs"))}</div>
        </td>
        <td>
          <div class="cell-main">${esc(p.asset_code)}</div>
          <div class="cell-sub">${esc(localizedName(p.asset_name, p.asset_name_th))}</div>
        </td>
        <td>
          <span class="pill pill-info">${esc(t(`freq.${p.frequency}`))}</span>
          <div class="cell-sub">${p.interval_days} ${esc(t("unit.days"))}</div>
        </td>
        <td>${esc(p.assigned_to || "-")}</td>
        <td>${esc(p.last_completed_date || "-")}</td>
        <td>
          <div class="cell-main">${esc(p.next_due_date)}</div>
          <div style="margin-top:3px">${Views.badgePMDue(p)}</div>
        </td>
        <td>
          <div class="row-actions">
            <button class="btn btn-primary btn-xs" data-action="generate-pm-wo" data-id="${p.id}">${esc(t("action.generateWO"))}</button>
            <button class="btn btn-secondary btn-xs" data-action="edit-pm" data-id="${p.id}">${esc(t("action.edit"))}</button>
            <button class="btn btn-ghost btn-xs" data-action="delete-pm" data-id="${p.id}" title="${esc(t("action.delete"))}">✕</button>
          </div>
        </td>
      </tr>
    `;
      })
      .join("");

    return `
      <section class="kpi-grid-4">
        <div class="kpi-card" style="--kpi-accent:#2563eb">
          <div class="kpi-label">${esc(t("kpi.activePlans"))}</div>
          <div class="kpi-value">${activeCount}</div>
        </div>
        <div class="kpi-card" style="--kpi-accent:#dc2626">
          <div class="kpi-label">${esc(t("kpi.overduePM"))}</div>
          <div class="kpi-value">${overdueCount}</div>
        </div>
        <div class="kpi-card" style="--kpi-accent:#f59e0b">
          <div class="kpi-label">${esc(t("kpi.dueSoonPM"))}</div>
          <div class="kpi-value">${soonCount}</div>
        </div>
        <div class="kpi-card" style="--kpi-accent:#10b981;justify-content:center">
          <button class="btn btn-success" data-action="generate-due-pms">⚡ ${esc(t("action.generateDuePM"))}</button>
        </div>
      </section>

      <div class="toolbar">
        <div class="filter-tabs">
          ${statusTabs
            .map(
              (tab) =>
                `<button class="filter-tab ${(f.status_filter || "") === tab.val ? "active" : ""}" data-filter-group="pm-status" data-val="${esc(tab.val)}">${esc(tab.label)}</button>`
            )
            .join("")}
        </div>
        <div class="toolbar-group">
          <button class="btn btn-primary btn-sm" data-action="new-pm">+ ${esc(t("action.newPM"))}</button>
        </div>
      </div>

      <div class="toolbar">
        <div class="toolbar-group" style="flex:1">
          <input id="pmSearch" class="input search-input" type="search" value="${esc(f.search || "")}" placeholder="${esc(t("filter.searchPlaceholder"))}" />
          <select id="pmFreqFilter" class="select">
            <option value="">${esc(t("filter.allFreq"))}</option>
            ${freqs.map((fr) => `<option value="${fr}" ${f.frequency === fr ? "selected" : ""}>${esc(t(`freq.${fr}`))}</option>`).join("")}
          </select>
        </div>
      </div>

      <div class="card">
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>${esc(t("col.pmCode"))}</th>
                <th>${esc(t("col.title"))}</th>
                <th>${esc(t("col.asset"))}</th>
                <th>${esc(t("col.frequency"))}</th>
                <th>${esc(t("col.technician"))}</th>
                <th>${esc(t("col.lastDone"))}</th>
                <th>${esc(t("col.nextDue"))}</th>
                <th style="text-align:right">${esc(t("col.actions"))}</th>
              </tr>
            </thead>
            <tbody>
              ${rows || `<tr><td colspan="8"><div class="empty-state">${esc(t("msg.empty"))}</div></td></tr>`}
            </tbody>
          </table>
        </div>
      </div>
    `;
  },

  /* ── 5. SPARE PARTS INVENTORY VIEW ─────────────────────────────────────── */
  spareParts(list, f) {
    const totalSKUs = list.length;
    const totalVal = list.reduce((sum, p) => sum + Number(p.inventory_value || 0), 0);
    const lowCount = list.filter((p) => p.stock_status === "low").length;
    const outCount = list.filter((p) => p.stock_status === "out").length;

    const cats = [
      "Bearings", "Belts & Chains", "Seals & Gaskets", "Electrical",
      "Sensors & PLC", "Filters", "Lubricants", "Pneumatics & Hydraulics",
      "Fasteners", "Other",
    ];
    const statusTabs = [
      { val: "", label: t("filter.all") },
      { val: "low", label: t("filter.lowStock") },
      { val: "out", label: t("filter.outStock") },
      { val: "ok", label: t("filter.inStock") },
    ];

    const rows = list
      .map((p) => {
        const sub = localizedSubName(p.name, p.name_th);
        const target = Math.max(p.min_stock * 2, 1);
        const pct = Math.min(100, Math.round((p.quantity / target) * 100));
        const barColor =
          p.stock_status === "out" ? "#ef4444" : p.stock_status === "low" ? "#f59e0b" : "#10b981";
        return `
      <tr>
        <td><span class="mono-code">${esc(p.part_number)}</span></td>
        <td>
          <div class="cell-main" style="cursor:pointer;color:var(--primary)" data-action="view-part" data-id="${p.id}">${esc(localizedName(p.name, p.name_th))}</div>
          ${sub ? `<div class="cell-sub">${esc(sub)}</div>` : ""}
          ${p.compatible_assets ? `<div class="cell-sub">${esc(p.compatible_assets)}</div>` : ""}
        </td>
        <td><span class="pill pill-gray">${esc(p.category)}</span></td>
        <td>${esc(p.warehouse_location || "-")}</td>
        <td>
          <div class="stock-meter">
            <div style="display:flex;justify-content:space-between;font-size:12px">
              <strong>${fmtNum(p.quantity, 1)} ${esc(p.unit)}</strong>
              <span style="color:var(--text-muted)">Min ${fmtNum(p.min_stock, 0)}</span>
            </div>
            <div class="stock-bar-bg">
              <div class="stock-bar-fill" style="width:${pct}%;background:${barColor}"></div>
            </div>
          </div>
        </td>
        <td>${Views.badgeStockStatus(p.stock_status)}</td>
        <td style="text-align:right">${fmtMoneyExact(p.unit_cost)}</td>
        <td style="text-align:right;font-weight:600">${fmtMoney(p.inventory_value)}</td>
        <td>
          <div class="row-actions">
            <button class="btn btn-success btn-xs" data-action="stock-move" data-id="${p.id}">± ${esc(t("action.stockMove"))}</button>
            <button class="btn btn-secondary btn-xs" data-action="view-part" data-id="${p.id}">${esc(t("action.ledger"))}</button>
            <button class="btn btn-ghost btn-xs" data-action="edit-part" data-id="${p.id}" title="${esc(t("action.edit"))}">✎</button>
            <button class="btn btn-ghost btn-xs" data-action="delete-part" data-id="${p.id}" title="${esc(t("action.delete"))}">✕</button>
          </div>
        </td>
      </tr>
    `;
      })
      .join("");

    return `
      <section class="kpi-grid-4">
        <div class="kpi-card" style="--kpi-accent:#2563eb">
          <div class="kpi-label">${esc(t("kpi.totalSKUs"))}</div>
          <div class="kpi-value">${totalSKUs}</div>
        </div>
        <div class="kpi-card" style="--kpi-accent:#10b981">
          <div class="kpi-label">${esc(t("kpi.invValue"))}</div>
          <div class="kpi-value" style="font-size:21px">${fmtMoney(totalVal)}</div>
        </div>
        <div class="kpi-card" style="--kpi-accent:#f59e0b">
          <div class="kpi-label">${esc(t("kpi.lowStock"))}</div>
          <div class="kpi-value">${lowCount}</div>
        </div>
        <div class="kpi-card" style="--kpi-accent:#dc2626">
          <div class="kpi-label">${esc(t("kpi.outOfStock"))}</div>
          <div class="kpi-value">${outCount}</div>
        </div>
      </section>

      <div class="toolbar">
        <div class="filter-tabs">
          ${statusTabs
            .map(
              (tab) =>
                `<button class="filter-tab ${(f.stock_status || "") === tab.val ? "active" : ""}" data-filter-group="part-status" data-val="${esc(tab.val)}">${esc(tab.label)}</button>`
            )
            .join("")}
        </div>
        <div class="toolbar-group">
          <button class="btn btn-secondary btn-sm" data-action="export-parts">${esc(t("action.exportCSV"))}</button>
          <button class="btn btn-primary btn-sm" data-action="new-part">+ ${esc(t("action.newPart"))}</button>
        </div>
      </div>

      <div class="toolbar">
        <div class="toolbar-group" style="flex:1">
          <input id="partSearch" class="input search-input" type="search" value="${esc(f.search || "")}" placeholder="${esc(t("filter.searchPlaceholder"))}" />
          <select id="partCatFilter" class="select">
            <option value="">${esc(t("filter.allCategories"))}</option>
            ${cats.map((c) => `<option value="${c}" ${f.category === c ? "selected" : ""}>${esc(c)}</option>`).join("")}
          </select>
        </div>
      </div>

      <div class="card">
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>${esc(t("col.partNumber"))}</th>
                <th>${esc(t("col.partName"))}</th>
                <th>${esc(t("col.category"))}</th>
                <th>${esc(t("col.bin"))}</th>
                <th>${esc(t("col.stock"))}</th>
                <th>${esc(t("col.status"))}</th>
                <th style="text-align:right">${esc(t("col.unitCost"))}</th>
                <th style="text-align:right">${esc(t("col.invValue"))}</th>
                <th style="text-align:right">${esc(t("col.actions"))}</th>
              </tr>
            </thead>
            <tbody>
              ${rows || `<tr><td colspan="9"><div class="empty-state">${esc(t("msg.empty"))}</div></td></tr>`}
            </tbody>
          </table>
        </div>
      </div>
    `;
  },
};
