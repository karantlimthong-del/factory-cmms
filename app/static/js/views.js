/* Module 1, 2, 3, 4, 6 View Renderers (incl. ISO 14224 Tree & Real-Time Andon TV Board) */

const Views = {
  badgeAssetStatus(st) {
    const m = {
      Running: { c: "pill-green", d: true },
      Warning: { c: "pill-amber", d: true },
      "Under Maintenance": { c: "pill-blue", d: true },
      Breakdown: { c: "pill-red", d: true, p: true },
      Decommissioned: { c: "pill-gray", d: false },
    }[st] || { c: "pill-gray", d: false };
    return `<span class="pill ${m.c}">${m.d ? `<span class="pill-dot ${m.p ? "pulse" : ""}"></span>` : ""}${esc(t(`status.${st}`))}</span>`;
  },

  badgeWOStatus(st) {
    const c = {
      Requested: "pill-amber", Approved: "pill-info", Assigned: "pill-purple",
      "In Progress": "pill-blue", "On Hold": "pill-red", Completed: "pill-green", Closed: "pill-gray",
    }[st] || "pill-gray";
    return `<span class="pill ${c}">${esc(t(`woStatus.${st}`))}</span>`;
  },

  badgeWOType(tp) {
    const c = { CM: "pill-amber", PM: "pill-info", PdM: "pill-purple" }[tp] || "pill-gray";
    return `<span class="pill ${c}">${esc(t(`woType.${tp}`))}</span>`;
  },

  badgePriority(pr) {
    const c = { Critical: "pill-red", High: "pill-amber", Medium: "pill-blue", Low: "pill-gray" }[pr] || "pill-gray";
    return `<span class="pill ${c}">${esc(t(`prio.${pr}`))}</span>`;
  },

  badgeCrit(cr) {
    return `<span class="crit-badge crit-${esc(cr || "B")}">${esc(cr || "B")}</span>`;
  },

  /* ═══ MODULE 6: KPI DASHBOARD ═════════════════════════════════════════════ */
  dashboard(d) {
    const { assets, work_orders: wo, reliability: rel, costs, inventory: inv } = d;
    const ccRows = (costs.by_cost_center || [])
      .map(
        (c) => `
      <tr>
        <td><span class="mono-code">${esc(c.cost_center)}</span></td>
        <td>${esc(c.location)}</td>
        <td>${c.wo_count}</td>
        <td style="text-align:right;font-weight:700">${fmtMoney(c.cost)}</td>
      </tr>`
      )
      .join("");

    const pmItems = (d.upcoming_pms || [])
      .map((p) => {
        const target =
          p.trigger_type === "Time"
            ? p.next_due_date
            : p.trigger_type === "Meter"
            ? `${fmtNum(p.current_reading, 0)} / ${fmtNum(p.next_due_meter, 0)} ${p.meter_unit || ""}`
            : `Sensor ${fmtNum(p.current_reading, 1)} / Thr ${fmtNum(p.condition_threshold, 1)} ${p.meter_unit || ""}`;
        return `
      <div class="alert-row">
        <div class="alert-info">
          <div style="display:flex;align-items:center;gap:7px;flex-wrap:wrap">
            <span class="mono-code">${esc(p.pm_code)}</span>
            <span class="pill pill-info" style="font-size:10.5px">${esc(p.trigger_type)}</span>
            <span class="cell-main">${esc(localizedName(p.title, p.title_th))}</span>
          </div>
          <div class="cell-sub">${esc(p.asset_code)} · ${esc(target)}</div>
        </div>
        <button class="btn btn-secondary btn-xs" data-action="trigger-pm" data-id="${p.schedule_id}">${esc(t("action.triggerNow"))}</button>
      </div>`;
      })
      .join("");

    const stockItems = (inv.low_stock_items || [])
      .map(
        (p) => `
      <div class="alert-row">
        <div class="alert-info">
          <div style="display:flex;align-items:center;gap:7px;flex-wrap:wrap">
            <span class="mono-code">${esc(p.part_number)}</span>
            <span class="cell-main">${esc(localizedName(p.name, p.name_th))}</span>
          </div>
          <div class="cell-sub">On Hand: ${fmtNum(p.qty_on_hand, 1)} · Reserved: ${fmtNum(p.qty_reserved, 1)} · Reorder Pt: ${fmtNum(p.reorder_point, 0)} ${esc(p.uom)}</div>
        </div>
        <span class="pill ${p.qty_on_hand <= 0 ? "pill-red" : "pill-amber"}">Avail ${fmtNum(p.qty_available, 1)}</span>
      </div>`
      )
      .join("");

    const recentRows = (d.recent_work_orders || [])
      .map(
        (w) => `
      <tr style="cursor:pointer" data-action="open-wo" data-id="${w.wo_id}">
        <td><span class="mono-code">${esc(w.wo_number)}</span></td>
        <td><div class="cell-main">${esc(w.title)}</div><div class="cell-sub">${esc(w.asset_code)} · ${esc(localizedName(w.asset_name, w.asset_name_th))}</div></td>
        <td>${Views.badgeWOType(w.wo_type)}</td>
        <td>${Views.badgePriority(w.priority)}</td>
        <td>${Views.badgeWOStatus(w.status)}</td>
        <td>${esc(w.tech_name)}</td>
        <td style="text-align:right;font-weight:700">${fmtMoney(w.total_cost)}</td>
      </tr>`
      )
      .join("");

    return `
      <div class="toolbar">
        <div class="toolbar-group">
          <button class="btn btn-primary btn-sm" data-action="nav" data-view="andon">📺 ${esc(t("nav.andon"))}</button>
          <button class="btn btn-secondary btn-sm" data-action="export-xlsx" data-module="kpi-summary">📊 ${esc(t("action.exportExcel"))} (KPI)</button>
        </div>
        <div class="toolbar-group">
          ${wo.pending_requests > 0 ? `<button class="btn btn-warning btn-sm" data-action="open-requests-tab">🔔 ${wo.pending_requests} Pending Work Requests</button>` : ""}
        </div>
      </div>

      <section class="kpi-grid">
        <div class="kpi-card" style="--kpi-accent:#10b981">
          <div class="kpi-label">${esc(t("kpi.availability"))}</div>
          <div class="kpi-value">${rel.availability_pct}%</div>
          <div class="kpi-sub">Fleet Running: ${assets.running}/${assets.active} (${assets.fleet_running_pct}%)</div>
        </div>
        <div class="kpi-card" style="--kpi-accent:#7c3aed">
          <div class="kpi-label">${esc(t("kpi.mtbf"))}</div>
          <div class="kpi-value">${fmtNum(rel.mtbf_hours, 0)} <small style="font-size:12px;color:var(--text-muted)">${esc(t("unit.hrs"))}</small></div>
          <div class="kpi-sub">Downtime: ${fmtNum(rel.total_downtime_hours, 1)}h</div>
        </div>
        <div class="kpi-card" style="--kpi-accent:#f59e0b">
          <div class="kpi-label">${esc(t("kpi.mttr"))}</div>
          <div class="kpi-value">${fmtNum(rel.mttr_hours, 2)} <small style="font-size:12px;color:var(--text-muted)">${esc(t("unit.hrs"))}</small></div>
          <div class="kpi-sub">CM / PdM Mean Repair Time</div>
        </div>
        <div class="kpi-card" style="--kpi-accent:#0284c7">
          <div class="kpi-label">${esc(t("kpi.pmCompliance"))}</div>
          <div class="kpi-value">${rel.pm_compliance_pct}%</div>
          <div class="kpi-sub">Overdue: ${rel.pm_overdue_count} · Due 7d: ${rel.pm_due_soon_count}</div>
        </div>
        <div class="kpi-card" style="--kpi-accent:#2563eb">
          <div class="kpi-label">${esc(t("kpi.activeWO"))}</div>
          <div class="kpi-value">${wo.active_total} <small style="font-size:13px;color:var(--warning)">+${wo.pending_requests} WR</small></div>
          <div class="kpi-sub">Overdue: ${wo.overdue_count} · PTW Pending: ${wo.pending_permits}</div>
        </div>
        <div class="kpi-card" style="--kpi-accent:#0f172a">
          <div class="kpi-label">${esc(t("kpi.totalCost"))}</div>
          <div class="kpi-value" style="font-size:20px">${fmtMoney(costs.total_maintenance_cost)}</div>
          <div class="kpi-sub">Labor ${fmtMoney(costs.total_labor_cost)} · Parts ${fmtMoney(costs.total_parts_cost)}</div>
        </div>
      </section>

      <section class="grid-2">
        <div class="card">
          <div class="card-header">
            <div><h3 class="card-title">Maintenance Cost & Downtime Trend (6 Months)</h3></div>
            <div class="chart-legend">
              <span class="legend-item"><span class="legend-swatch" style="background:#2563eb"></span>Labor</span>
              <span class="legend-item"><span class="legend-swatch" style="background:#06b6d4"></span>Parts</span>
              <span class="legend-item"><span class="legend-swatch" style="background:#f59e0b"></span>Downtime (h)</span>
            </div>
          </div>
          <div class="card-body">${Charts.renderCostDowntimeTrend(d.monthly_trends)}</div>
        </div>
        <div class="card">
          <div class="card-header"><h3 class="card-title">Fleet Status & RCA Failure Pareto</h3></div>
          <div class="card-body">${Charts.renderAssetHealth(assets, wo.by_failure_code)}</div>
        </div>
      </section>

      <section class="grid-3">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Cost by Cost Center (ERP)</h3></div>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Cost Center</th><th>Line</th><th>WOs</th><th style="text-align:right">Cost</th></tr></thead>
              <tbody>${ccRows || `<tr><td colspan="4" class="empty-state">-</td></tr>`}</tbody>
            </table>
          </div>
        </div>
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">PM / PdM Triggers</h3>
            <button class="btn btn-ghost btn-xs" data-action="nav" data-view="pm-plans">All →</button>
          </div>
          <div class="alert-list">${pmItems || `<div class="empty-state">-</div>`}</div>
        </div>
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Stock Alerts (Reorder Pt)</h3>
            <button class="btn btn-ghost btn-xs" data-action="nav" data-view="spare-parts">All →</button>
          </div>
          <div class="alert-list">${stockItems || `<div class="empty-state">All stock healthy</div>`}</div>
        </div>
      </section>

      <section class="card">
        <div class="card-header">
          <h3 class="card-title">Recent & Active Work Orders</h3>
          <button class="btn btn-ghost btn-xs" data-action="nav" data-view="work-orders">Manage All →</button>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>WO #</th><th>Title & Asset</th><th>Type</th><th>Priority</th><th>Status</th><th>Technician</th><th style="text-align:right">Cost</th></tr></thead>
            <tbody>${recentRows}</tbody>
          </table>
        </div>
      </section>
    `;
  },

  /* ═══ MODULE 6: REAL-TIME ANDON TV BOARD ══════════════════════════════════ */
  andon(a) {
    const linesHTML = (a.lines || [])
      .map((ln) => {
        const tiles = (ln.assets || [])
          .map((m) => {
            const stCls = m.status.startsWith("Under") ? "st-Under" : `st-${m.status}`;
            return `
            <div class="andon-tile ${stCls}">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
                <span style="font-family:var(--font-mono);font-weight:800;font-size:15px">${esc(m.asset_code)}</span>
                <span class="crit-badge crit-${esc(m.criticality)}">${esc(m.criticality)}</span>
              </div>
              <div style="font-weight:600;font-size:13.5px;margin-bottom:6px">${esc(localizedName(m.name, m.name_th))}</div>
              <div style="margin-bottom:6px">${Views.badgeAssetStatus(m.status)}</div>
              ${
                m.active_wo_number
                  ? `<div style="font-size:11.5px;color:#cbd5e1;border-top:1px solid rgba(255,255,255,.1);padding-top:6px;margin-top:6px">
                       <div><strong>${esc(m.active_wo_number)}</strong> · ${esc(m.active_tech || "Unassigned")}</div>
                       <div style="color:#94a3b8;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(m.active_wo_title)}</div>
                       ${m.elapsed_downtime_hrs > 0 ? `<div style="color:#f87171;font-weight:700">⏱ Downtime: ${m.elapsed_downtime_hrs} hrs</div>` : ""}
                     </div>`
                  : `<div style="font-size:11.5px;color:#64748b">Normal Production Operation</div>`
              }
            </div>`;
          })
          .join("");
        return `
        <div class="andon-line">
          <div class="andon-line-title">
            <span>🏭 ${esc(ln.location_code)} — ${esc(localizedName(ln.name, ln.name_th))}</span>
            <span style="color:#64748b">Cost Center: ${esc(ln.cost_center)}</span>
          </div>
          <div class="andon-grid">${tiles || `<div style="color:#64748b">No machines</div>`}</div>
        </div>`;
      })
      .join("");

    return `
      <div class="andon-board">
        <div class="andon-header">
          <div>
            <div style="font-size:20px;font-weight:800;letter-spacing:0.02em">FACTORYCORE LIVE ANDON BOARD</div>
            <div style="font-size:12px;color:#94a3b8">Auto-refreshing every 15s · Last sync: ${esc(a.timestamp.replace("T", " "))}</div>
          </div>
          <div style="display:flex;gap:10px;align-items:center">
            <span class="pill pill-red" style="font-size:13px;padding:5px 12px">BREAKDOWN: ${a.asset_summary.breakdown}</span>
            <span class="pill pill-amber" style="font-size:13px;padding:5px 12px">PENDING WR: ${a.pending_requests}</span>
            <button class="btn btn-secondary btn-sm" data-action="toggle-fullscreen">⛶ Fullscreen TV</button>
          </div>
        </div>

        <div class="andon-ticker">
          <div class="andon-kpi"><div class="andon-kpi-lbl">Availability</div><div class="andon-kpi-val" style="color:#34d399">${a.kpis.availability_pct}%</div></div>
          <div class="andon-kpi"><div class="andon-kpi-lbl">MTBF</div><div class="andon-kpi-val" style="color:#a78bfa">${fmtNum(a.kpis.mtbf_hours, 0)}h</div></div>
          <div class="andon-kpi"><div class="andon-kpi-lbl">MTTR</div><div class="andon-kpi-val" style="color:#fbbf24">${fmtNum(a.kpis.mttr_hours, 2)}h</div></div>
          <div class="andon-kpi"><div class="andon-kpi-lbl">PM Compliance</div><div class="andon-kpi-val" style="color:#38bdf8">${a.kpis.pm_compliance_pct}%</div></div>
          <div class="andon-kpi"><div class="andon-kpi-lbl">Active WOs</div><div class="andon-kpi-val" style="color:#f8fafc">${a.active_wos}</div></div>
        </div>
        ${linesHTML}
      </div>
    `;
  },

  /* ═══ MODULE 2: WORK ORDERS & WORK REQUESTS ═══════════════════════════════ */
  workOrdersView(subtab, wos, reqs, f) {
    const pendingCnt = reqs.filter((r) => r.status === "Pending").length;
    const tabs = `
      <div class="subtabs">
        <button class="subtab-btn ${subtab === "orders" ? "active" : ""}" data-subtab="orders">📋 Work Orders (${wos.length})</button>
        <button class="subtab-btn ${subtab === "requests" ? "active" : ""}" data-subtab="requests">
          📱 Work Requests / QR Inbox ${pendingCnt > 0 ? `<span class="pill pill-amber">${pendingCnt} Pending</span>` : ""}
        </button>
      </div>
    `;

    if (subtab === "requests") {
      const rows = reqs
        .map(
          (r) => `
        <tr>
          <td><span class="mono-code">${esc(r.request_number)}</span></td>
          <td><div class="cell-main">${esc(r.asset_code)} ${Views.badgeCrit(r.asset_criticality)}</div><div class="cell-sub">${esc(localizedName(r.asset_name, r.asset_name_th))}</div></td>
          <td><div class="cell-main">${esc(r.symptom)}</div><div class="cell-sub">By ${esc(r.requester_name)} · ${esc(r.created_at.replace("T", " "))}</div></td>
          <td>${Views.badgePriority(r.priority)}</td>
          <td>
            <span class="pill ${r.status === "Pending" ? "pill-amber" : r.status === "Converted" ? "pill-green" : "pill-red"}">${esc(r.status)}</span>
            ${r.converted_wo_number ? `<div class="cell-sub">${esc(r.converted_wo_number)}</div>` : ""}
          </td>
          <td>
            <div class="row-actions">
              ${
                r.status === "Pending"
                  ? `<button class="btn btn-success btn-xs" data-action="convert-req" data-id="${r.request_id}">${esc(t("action.approveConvert"))}</button>
                     <button class="btn btn-ghost btn-xs" data-action="reject-req" data-id="${r.request_id}">${esc(t("action.reject"))}</button>`
                  : r.converted_wo_id
                  ? `<button class="btn btn-secondary btn-xs" data-action="open-wo" data-id="${r.converted_wo_id}">Open WO</button>`
                  : "-"
              }
            </div>
          </td>
        </tr>`
        )
        .join("");

      return `
        ${tabs}
        <div class="toolbar">
          <div class="toolbar-group"><span style="color:var(--text-muted);font-size:12.5px">Simple shop-floor / QR-scan request inbox before Supervisor approval</span></div>
          <div class="toolbar-group">
            <button class="btn btn-secondary btn-sm" data-action="export-xlsx" data-module="work-requests">📊 ${esc(t("action.exportExcel"))}</button>
            <button class="btn btn-warning btn-sm" data-action="new-req">+ ${esc(t("action.quickReq"))}</button>
          </div>
        </div>
        <div class="card">
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Request #</th><th>Asset</th><th>Symptom & Requester</th><th>Priority</th><th>Status</th><th style="text-align:right">Actions</th></tr></thead>
              <tbody>${rows || `<tr><td colspan="6" class="empty-state">${esc(t("msg.empty"))}</td></tr>`}</tbody>
            </table>
          </div>
        </div>`;
    }

    const statuses = ["", "active", "Requested", "Approved", "Assigned", "In Progress", "On Hold", "Completed", "Closed"];
    const rows = wos
      .map(
        (w) => `
      <tr>
        <td>
          <span class="mono-code">${esc(w.wo_number)}</span>
          ${w.is_overdue ? `<div style="margin-top:3px"><span class="pill pill-red" style="font-size:10px">OVERDUE</span></div>` : ""}
        </td>
        <td>
          <div class="cell-main" style="cursor:pointer;color:var(--primary)" data-action="open-wo" data-id="${w.wo_id}">${esc(w.title)}</div>
          <div class="cell-sub">${esc(w.asset_code)} (${esc(w.cost_center)}) · ${esc(localizedName(w.asset_name, w.asset_name_th))}</div>
        </td>
        <td>${Views.badgeWOType(w.wo_type)}</td>
        <td>${Views.badgePriority(w.priority)}</td>
        <td>${Views.badgeWOStatus(w.status)}</td>
        <td>${esc(w.tech_name || "-")}${w.vendor_name ? `<div class="cell-sub">Vendor: ${esc(w.vendor_name)}</div>` : ""}</td>
        <td>
          <div class="cell-main">DT: ${fmtNum(w.downtime_hours, 1)}h · Wrench: ${fmtNum(w.wrench_hours, 1)}h</div>
          <div class="cell-sub">${fmtMoney(w.total_cost)} ${w.task_total > 0 ? `· Tasks ${w.task_done}/${w.task_total}` : ""}</div>
        </td>
        <td>
          <div class="row-actions">
            <button class="btn btn-primary btn-xs" data-action="open-wo" data-id="${w.wo_id}">${esc(t("action.view"))}</button>
            <button class="btn btn-secondary btn-xs" data-action="print-wo" data-id="${w.wo_id}" title="Print">🖨</button>
            <button class="btn btn-ghost btn-xs" data-action="delete-wo" data-id="${w.wo_id}" title="Delete">✕</button>
          </div>
        </td>
      </tr>`
      )
      .join("");

    return `
      ${tabs}
      <div class="toolbar">
        <div class="filter-tabs">
          ${statuses
            .map((s) => `<button class="filter-tab ${(f.status || "") === s ? "active" : ""}" data-filter-group="wo-status" data-val="${esc(s)}">${esc(s === "" ? "All" : s === "active" ? "Active" : t(`woStatus.${s}`))}</button>`)
            .join("")}
        </div>
        <div class="toolbar-group">
          <button class="btn btn-secondary btn-sm" data-action="export-xlsx" data-module="work-orders">📊 ${esc(t("action.exportExcel"))}</button>
          <button class="btn btn-primary btn-sm" data-action="new-wo">+ ${esc(t("action.newWO"))}</button>
        </div>
      </div>
      <div class="toolbar">
        <div class="toolbar-group">
          <input id="woSearch" class="input search-input" type="search" value="${esc(f.search || "")}" placeholder="Search WO #, title, asset, tech..." />
          <select id="woTypeFilter" class="select">
            <option value="">All Types (CM/PM/PdM)</option>
            ${["CM", "PM", "PdM"].map((v) => `<option value="${v}" ${f.wo_type === v ? "selected" : ""}>${esc(t(`woType.${v}`))}</option>`).join("")}
          </select>
          <select id="woPrioFilter" class="select">
            <option value="">All Priorities</option>
            ${["Critical", "High", "Medium", "Low"].map((v) => `<option value="${v}" ${f.priority === v ? "selected" : ""}>${esc(t(`prio.${v}`))}</option>`).join("")}
          </select>
        </div>
      </div>
      <div class="card">
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>WO #</th><th>Title & Asset</th><th>Type</th><th>Priority</th><th>Status</th><th>Tech / Vendor</th><th>Time & Cost</th><th style="text-align:right">Actions</th></tr></thead>
            <tbody>${rows || `<tr><td colspan="8" class="empty-state">${esc(t("msg.empty"))}</td></tr>`}</tbody>
          </table>
        </div>
      </div>`;
  },

  /* ═══ MODULE 1: ASSETS & ISO 14224 HIERARCHY ══════════════════════════════ */
  assetsView(subtab, list, tree, f) {
    const tabs = `
      <div class="subtabs">
        <button class="subtab-btn ${subtab === "list" ? "active" : ""}" data-subtab="list">⚙ Asset Registry (${list.length})</button>
        <button class="subtab-btn ${subtab === "tree" ? "active" : ""}" data-subtab="tree">🌳 ISO 14224 Hierarchy Tree</button>
      </div>
    `;

    if (subtab === "tree") {
      const renderAssetNode = (a) => `
        <div class="tree-node">
          <div class="tree-card">
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <span class="mono-code">${esc(a.asset_code)}</span>
              ${Views.badgeCrit(a.criticality)}
              <span class="pill pill-gray" style="font-size:10.5px">${esc(a.asset_level)}</span>
              <strong style="cursor:pointer;color:var(--primary)" data-action="view-asset" data-id="${a.asset_id}">${esc(localizedName(a.name, a.name_th))}</strong>
              ${Views.badgeAssetStatus(a.status)}
            </div>
            <div class="row-actions">
              <button class="btn btn-secondary btn-xs" data-action="qr-asset" data-id="${a.asset_id}">QR</button>
              <button class="btn btn-primary btn-xs" data-action="view-asset" data-id="${a.asset_id}">${esc(t("action.view"))}</button>
            </div>
          </div>
          ${(a.children || []).map(renderAssetNode).join("")}
        </div>`;

      const renderLocNode = (loc, isRoot = false) => `
        <div class="tree-node ${isRoot ? "tree-root" : ""}">
          <div class="tree-card ${loc.location_type === "Site" ? "loc-site" : loc.location_type === "Area" ? "loc-area" : ""}">
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <span class="pill pill-blue">${esc(loc.location_type)}</span>
              <span class="mono-code">${esc(loc.location_code)}</span>
              <strong>${esc(localizedName(loc.name, loc.name_th))}</strong>
              ${loc.cost_center ? `<span class="pill pill-gray">CC: ${esc(loc.cost_center)}</span>` : ""}
            </div>
          </div>
          ${(loc.assets || []).map(renderAssetNode).join("")}
          ${(loc.children || []).map((c) => renderLocNode(c, false)).join("")}
        </div>`;

      return `
        ${tabs}
        <div class="toolbar">
          <div class="toolbar-group"><span style="font-size:12.5px;color:var(--text-muted)">Site → Area/Building → Production Line → Machine → Sub-assembly → Component</span></div>
          <div class="toolbar-group">
            <button class="btn btn-secondary btn-sm" data-action="new-location">+ ${esc(t("action.newLocation"))}</button>
            <button class="btn btn-primary btn-sm" data-action="new-asset">+ ${esc(t("action.newAsset"))}</button>
          </div>
        </div>
        <div class="card"><div class="card-body">${(tree || []).map((n) => renderLocNode(n, true)).join("") || `<div class="empty-state">-</div>`}</div></div>`;
    }

    const rows = list
      .map(
        (a) => `
      <tr>
        <td>
          <span class="mono-code">${esc(a.asset_code)}</span>
          <div class="cell-sub">${esc(a.asset_level)}</div>
          ${
            a.wideiot_enabled
              ? `<div style="margin-top:3px"><span class="pill ${a.wideiot_last_seen ? "pill-green" : "pill-info"}" style="font-size:10px;padding:1px 6px" title="${esc(a.wideiot_last_seen ? "Last data: " + a.wideiot_last_seen : "Waiting for first WideIOT packet")}">📡 ${esc(a.wideiot_gateway_id || "WideIOT")}</span></div>`
              : ""
          }
        </td>
        <td>
          <div class="cell-main" style="cursor:pointer;color:var(--primary)" data-action="view-asset" data-id="${a.asset_id}">${esc(localizedName(a.name, a.name_th))}</div>
          <div class="cell-sub">${esc(localizedSubName(a.name, a.name_th))} ${a.parent_asset_code ? `· Parent: ${esc(a.parent_asset_code)}` : ""}</div>
        </td>
        <td><div class="cell-main">${esc(localizedName(a.location_name, a.location_name_th))}</div><div class="cell-sub">CC: ${esc(a.cost_center)}</div></td>
        <td>${Views.badgeCrit(a.criticality)}</td>
        <td>${Views.badgeAssetStatus(a.status)}</td>
        <td>${a.primary_meter_val != null ? `<strong>${fmtNum(a.primary_meter_val, 1)}</strong> ${esc(a.primary_meter_unit)}` : "-"}</td>
        <td><span class="pill pill-gray">BOM: ${a.bom_count}</span><div class="cell-sub">WOs: ${a.open_wo_count} · ${fmtMoney(a.total_maintenance_cost)}</div></td>
        <td>
          <div class="row-actions">
            <button class="btn btn-secondary btn-xs" data-action="qr-asset" data-id="${a.asset_id}">📱 QR</button>
            <button class="btn btn-primary btn-xs" data-action="view-asset" data-id="${a.asset_id}">${esc(t("action.view"))}</button>
            <button class="btn btn-ghost btn-xs" data-action="edit-asset" data-id="${a.asset_id}">✎</button>
            <button class="btn btn-ghost btn-xs" data-action="delete-asset" data-id="${a.asset_id}">✕</button>
          </div>
        </td>
      </tr>`
      )
      .join("");

    return `
      ${tabs}
      <div class="toolbar">
        <div class="toolbar-group">
          <input id="assetSearch" class="input search-input" type="search" value="${esc(f.search || "")}" placeholder="Search asset code, name, line, S/N..." />
          <select id="assetCritFilter" class="select">
            <option value="">Criticality (A/B/C)</option>
            <option value="A" ${f.criticality === "A" ? "selected" : ""}>Class A (Critical)</option>
            <option value="B" ${f.criticality === "B" ? "selected" : ""}>Class B (Important)</option>
            <option value="C" ${f.criticality === "C" ? "selected" : ""}>Class C (General)</option>
          </select>
          <select id="assetStatusFilter" class="select">
            <option value="">All Statuses</option>
            ${["Running", "Warning", "Under Maintenance", "Breakdown", "Decommissioned"]
              .map((s) => `<option value="${s}" ${f.status === s ? "selected" : ""}>${esc(t(`status.${s}`))}</option>`)
              .join("")}
          </select>
        </div>
        <div class="toolbar-group">
          <button class="btn btn-secondary btn-sm" data-action="export-xlsx" data-module="assets">📊 ${esc(t("action.exportExcel"))}</button>
          <button class="btn btn-secondary btn-sm" data-action="new-location">+ ${esc(t("action.newLocation"))}</button>
          <button class="btn btn-primary btn-sm" data-action="new-asset">+ ${esc(t("action.newAsset"))}</button>
        </div>
      </div>
      <div class="card">
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Code</th><th>Asset Name</th><th>Location / CC</th><th>Crit.</th><th>Status</th><th>Primary Meter</th><th>BOM & Cost</th><th style="text-align:right">Actions</th></tr></thead>
            <tbody>${rows || `<tr><td colspan="8" class="empty-state">${esc(t("msg.empty"))}</td></tr>`}</tbody>
          </table>
        </div>
      </div>`;
  },

  /* ═══ MODULE 3: PM & SCHEDULING ═══════════════════════════════════════════ */
  pmView(subtab, scheds, tpls, cal) {
    const tabs = `
      <div class="subtabs">
        <button class="subtab-btn ${subtab === "schedules" ? "active" : ""}" data-subtab="schedules">⏱ PM/PdM Schedules (${scheds.length})</button>
        <button class="subtab-btn ${subtab === "templates" ? "active" : ""}" data-subtab="templates">📝 Checklist Templates (${tpls.length})</button>
        <button class="subtab-btn ${subtab === "calendar" ? "active" : ""}" data-subtab="calendar">📅 Calendar & Load Leveling</button>
      </div>
    `;

    if (subtab === "templates") {
      const cards = tpls
        .map(
          (tp) => `
        <div class="card" style="margin-bottom:14px">
          <div class="card-header">
            <div>
              <span class="mono-code">${esc(tp.pm_code)}</span>
              <strong style="margin-left:8px">${esc(localizedName(tp.title, tp.title_th))}</strong>
              <span class="pill pill-gray" style="margin-left:8px">~${tp.estimated_hours}h</span>
            </div>
            <button class="btn btn-ghost btn-xs" data-action="delete-pm-tpl" data-id="${tp.pm_id}">✕</button>
          </div>
          <div class="card-body">
            ${tp.safety_loto_note ? `<div class="pill pill-amber" style="margin-bottom:10px;white-space:normal">⚠ LOTO: ${esc(tp.safety_loto_note)}</div>` : ""}
            <table class="data-table">
              <thead><tr><th style="width:50px">#</th><th>Instruction</th><th>Input Type</th><th>Standard Min – Max</th></tr></thead>
              <tbody>
                ${(tp.tasks || [])
                  .map(
                    (tk) => `
                  <tr>
                    <td>${tk.step_no}</td>
                    <td>${esc(tk.instruction)}</td>
                    <td><span class="pill pill-info">${esc(tk.input_type)}</span></td>
                    <td>${tk.min_standard != null || tk.max_standard != null ? `${tk.min_standard ?? "-"} to ${tk.max_standard ?? "-"}` : "-"}</td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>`
        )
        .join("");
      return `
        ${tabs}
        <div class="toolbar">
          <div class="toolbar-group"><span style="font-size:12.5px;color:var(--text-muted)">Reusable checklists supporting Checkbox, Number (Min/Max auto-fail), Text & Photo</span></div>
          <button class="btn btn-primary btn-sm" data-action="new-pm-tpl">+ ${esc(t("action.newPMTpl"))}</button>
        </div>
        ${cards || `<div class="empty-state">-</div>`}`;
    }

    if (subtab === "calendar") {
      const evRows = (cal.events || [])
        .map(
          (e) => `
        <tr>
          <td><strong>${esc(e.next_due_date)}</strong></td>
          <td><span class="mono-code">${esc(e.pm_code)}</span> ${esc(localizedName(e.title, e.title_th))}</td>
          <td>${esc(e.asset_code)} · ${esc(e.asset_name)}</td>
          <td>${esc(e.tech_name || "Unassigned")}</td>
          <td>${e.estimated_hours}h</td>
        </tr>`
        )
        .join("");

      const maxLoad = Math.max(4, ...(cal.technician_load || []).map((x) => x.planned_pm_hours + x.active_wo_count * 2));
      const loadBars = (cal.technician_load || [])
        .map((x) => {
          const score = x.planned_pm_hours + x.active_wo_count * 2;
          const pct = Math.min(100, Math.round((score / maxLoad) * 100));
          return `
          <div style="margin-bottom:12px">
            <div style="display:flex;justify-content:space-between;font-size:12.5px">
              <strong>${esc(x.full_name)} <span style="color:var(--text-muted);font-weight:400">(${esc(x.shift_schedule)})</span></strong>
              <span>Active WOs: <strong>${x.active_wo_count}</strong> · Planned PM: <strong>${x.planned_pm_hours}h</strong></span>
            </div>
            <div class="stock-bar-bg"><div class="stock-bar-fill" style="width:${pct}%;background:${pct > 80 ? "#ef4444" : "#2563eb"}"></div></div>
          </div>`;
        })
        .join("");

      return `
        ${tabs}
        <div class="grid-2">
          <div class="card">
            <div class="card-header"><h3 class="card-title">Upcoming 45-Day PM Calendar</h3></div>
            <div class="table-wrap">
              <table class="data-table">
                <thead><tr><th>Due Date</th><th>PM Plan</th><th>Asset</th><th>Technician</th><th>Est.</th></tr></thead>
                <tbody>${evRows || `<tr><td colspan="5" class="empty-state">-</td></tr>`}</tbody>
              </table>
            </div>
          </div>
          <div class="card">
            <div class="card-header"><h3 class="card-title">Technician Load Leveling</h3></div>
            <div class="card-body">${loadBars || `<div class="empty-state">-</div>`}</div>
          </div>
        </div>`;
    }

    const rows = scheds
      .map((s) => {
        const triggerDetail =
          s.trigger_type === "Time"
            ? `Every ${s.interval_value} ${s.interval_unit} (${s.schedule_mode}) · Lead ${s.lead_time_days}d`
            : s.trigger_type === "Meter"
            ? `Every ${s.interval_value} ${s.interval_unit} (${s.meter_type || "Meter"})`
            : `Sensor ${s.meter_type || ""} ≥ ${s.condition_threshold} ${s.meter_unit || ""}`;
        const nextVal =
          s.trigger_type === "Time"
            ? s.next_due_date
            : s.trigger_type === "Meter"
            ? `${fmtNum(s.current_reading, 0)} / ${fmtNum(s.next_due_meter, 0)} ${s.meter_unit || ""}`
            : `Now: ${fmtNum(s.current_reading, 1)} (Limit ${s.condition_threshold})`;
        const duePill =
          s.due_status === "overdue" ? "pill-red" : s.due_status === "due_soon" ? "pill-amber" : s.due_status === "inactive" ? "pill-gray" : "pill-green";

        return `
      <tr>
        <td><span class="mono-code">${esc(s.pm_code)}</span><div class="cell-sub">${s.task_count} tasks · ${s.estimated_hours}h</div></td>
        <td><div class="cell-main">${esc(localizedName(s.title, s.title_th))}</div><div class="cell-sub">${esc(s.asset_code)} · ${esc(localizedName(s.asset_name, s.asset_name_th))}</div></td>
        <td><span class="pill ${s.trigger_type === "Condition" ? "pill-purple" : s.trigger_type === "Meter" ? "pill-blue" : "pill-info"}">${esc(s.trigger_type)}</span><div class="cell-sub">${esc(triggerDetail)}</div></td>
        <td>${esc(s.tech_name || "-")}</td>
        <td><div class="cell-main">${esc(nextVal)}</div><span class="pill ${duePill}" style="margin-top:3px">${esc(s.due_status.toUpperCase())}</span></td>
        <td>
          <div class="row-actions">
            <button class="btn btn-primary btn-xs" data-action="trigger-pm" data-id="${s.schedule_id}">${esc(t("action.triggerNow"))}</button>
            <button class="btn btn-ghost btn-xs" data-action="delete-pm-sched" data-id="${s.schedule_id}">✕</button>
          </div>
        </td>
      </tr>`;
      })
      .join("");

    return `
      ${tabs}
      <div class="toolbar">
        <div class="toolbar-group">
          <button class="btn btn-success btn-sm" data-action="run-pm-triggers">⚡ ${esc(t("action.runTriggers"))}</button>
          <button class="btn btn-secondary btn-sm" data-action="export-xlsx" data-module="pm-schedules">📊 ${esc(t("action.exportExcel"))}</button>
        </div>
        <div class="toolbar-group">
          <button class="btn btn-secondary btn-sm" data-action="new-pm-tpl">+ ${esc(t("action.newPMTpl"))}</button>
          <button class="btn btn-primary btn-sm" data-action="new-pm-sched">+ ${esc(t("action.newPMSched"))}</button>
        </div>
      </div>
      <div class="card">
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>PM Code</th><th>Plan & Asset</th><th>Trigger Condition</th><th>Technician</th><th>Next Trigger / Status</th><th style="text-align:right">Actions</th></tr></thead>
            <tbody>${rows || `<tr><td colspan="6" class="empty-state">${esc(t("msg.empty"))}</td></tr>`}</tbody>
          </table>
        </div>
      </div>`;
  },

  /* ═══ MODULE 4: SPARE PARTS, TOOL CRIB, WAREHOUSES & LEDGER ═══════════════ */
  inventoryView(subtab, parts, warehouses, txs, f) {
    const spareList = parts.filter((p) => !p.is_tool);
    const toolList = parts.filter((p) => p.is_tool);
    const tabs = `
      <div class="subtabs">
        <button class="subtab-btn ${subtab === "parts" ? "active" : ""}" data-subtab="parts">📦 Spare Parts (${spareList.length})</button>
        <button class="subtab-btn ${subtab === "tools" ? "active" : ""}" data-subtab="tools">🔧 Tool Crib (${toolList.length})</button>
        <button class="subtab-btn ${subtab === "warehouses" ? "active" : ""}" data-subtab="warehouses">🏢 Warehouses & Bins (${warehouses.length})</button>
        <button class="subtab-btn ${subtab === "ledger" ? "active" : ""}" data-subtab="ledger">📑 Transaction Ledger</button>
      </div>
    `;

    if (subtab === "warehouses") {
      const rows = warehouses
        .map(
          (w) => `
        <tr>
          <td><strong>${esc(w.name)}</strong></td>
          <td><span class="mono-code">${esc(w.bin_location)}</span></td>
          <td>${esc(w.description || "-")}</td>
          <td>${w.sku_count} SKUs</td>
          <td style="text-align:right;font-weight:700">${fmtMoney(w.total_value)}</td>
        </tr>`
        )
        .join("");
      return `
        ${tabs}
        <div class="toolbar">
          <div></div>
          <button class="btn btn-primary btn-sm" data-action="new-wh">+ ${esc(t("action.newWarehouse"))}</button>
        </div>
        <div class="card"><div class="table-wrap"><table class="data-table">
          <thead><tr><th>Warehouse</th><th>Bin Location</th><th>Description</th><th>Items</th><th style="text-align:right">Valuation</th></tr></thead>
          <tbody>${rows}</tbody>
        </table></div></div>`;
    }

    if (subtab === "ledger") {
      const rows = txs
        .map(
          (tx) => `
        <tr>
          <td style="white-space:nowrap">${esc(tx.created_at.replace("T", " "))}</td>
          <td><span class="pill ${["Receive", "Return", "ToolReturn"].includes(tx.tx_type) ? "pill-green" : ["Issue", "ToolBorrow"].includes(tx.tx_type) ? "pill-red" : "pill-blue"}">${esc(tx.tx_type)}</span></td>
          <td><span class="mono-code">${esc(tx.part_number)}</span> ${esc(tx.part_name)}</td>
          <td>${esc(tx.warehouse_name)} (${esc(tx.bin_location)})</td>
          <td><strong>${fmtNum(tx.qty, 2)}</strong> ${esc(tx.uom)}</td>
          <td>${fmtMoneyExact(tx.unit_cost_snapshot)}</td>
          <td><span class="mono-code">${esc(tx.wo_number || tx.reference || "-")}</span></td>
          <td>${esc(tx.performed_by)}</td>
        </tr>`
        )
        .join("");
      return `
        ${tabs}
        <div class="toolbar">
          <div></div>
          <button class="btn btn-secondary btn-sm" data-action="export-xlsx" data-module="inventory-transactions">📊 ${esc(t("action.exportExcel"))}</button>
        </div>
        <div class="card"><div class="table-wrap"><table class="data-table">
          <thead><tr><th>Time</th><th>Type</th><th>Part</th><th>Warehouse / Bin</th><th>Qty</th><th>Cost Snapshot</th><th>WO / Ref</th><th>By</th></tr></thead>
          <tbody>${rows || `<tr><td colspan="8" class="empty-state">-</td></tr>`}</tbody>
        </table></div></div>`;
    }

    const activeList = subtab === "tools" ? toolList : spareList;
    const rows = activeList
      .map((p) => {
        const bins = (p.balances || []).map((b) => `${b.bin_location}: ${fmtNum(b.qty_on_hand, 0)}`).join(", ");
        const stCls = p.stock_status === "out" ? "pill-red" : p.stock_status === "low" ? "pill-amber" : "pill-green";
        return `
      <tr>
        <td><span class="mono-code">${esc(p.part_number)}</span></td>
        <td>
          <div class="cell-main" style="cursor:pointer;color:var(--primary)" data-action="view-part" data-id="${p.part_id}">${esc(localizedName(p.name, p.name_th))}</div>
          <div class="cell-sub">${esc(p.category)} · ${esc(bins || "-")}</div>
        </td>
        <td><strong>${fmtNum(p.qty_on_hand, 1)}</strong> ${esc(p.uom)}</td>
        <td>${fmtNum(p.qty_reserved, 1)}</td>
        <td><strong style="color:${p.qty_available <= p.reorder_point ? "var(--danger)" : "var(--success)"}">${fmtNum(p.qty_available, 1)}</strong></td>
        <td>Min ${fmtNum(p.min_stock, 0)} / ROP ${fmtNum(p.reorder_point, 0)}</td>
        <td><span class="pill ${stCls}">${esc(p.stock_status.toUpperCase())}</span></td>
        <td style="text-align:right">${fmtMoneyExact(p.unit_cost)}<div class="cell-sub">${fmtMoney(p.inventory_value)}</div></td>
        <td>
          <div class="row-actions">
            <button class="btn btn-success btn-xs" data-action="part-tx" data-id="${p.part_id}">${p.is_tool ? "Borrow/Return" : "± Stock"}</button>
            <button class="btn btn-secondary btn-xs" data-action="view-part" data-id="${p.part_id}">Ledger</button>
            <button class="btn btn-ghost btn-xs" data-action="delete-part" data-id="${p.part_id}">✕</button>
          </div>
        </td>
      </tr>`;
      })
      .join("");

    return `
      ${tabs}
      <div class="toolbar">
        <div class="toolbar-group">
          <input id="partSearch" class="input search-input" type="search" value="${esc(f.search || "")}" placeholder="Search part #, name, supplier..." />
          <select id="partStatusFilter" class="select">
            <option value="">All Stock States</option>
            <option value="low" ${f.stock_status === "low" ? "selected" : ""}>Low / Reorder Alert</option>
            <option value="out" ${f.stock_status === "out" ? "selected" : ""}>Out of Stock</option>
            <option value="ok" ${f.stock_status === "ok" ? "selected" : ""}>Healthy</option>
          </select>
        </div>
        <div class="toolbar-group">
          <button class="btn btn-secondary btn-sm" data-action="export-xlsx" data-module="parts">📊 ${esc(t("action.exportExcel"))}</button>
          <button class="btn btn-primary btn-sm" data-action="new-part">+ ${esc(t("action.newPart"))}</button>
        </div>
      </div>
      <div class="card"><div class="table-wrap"><table class="data-table">
        <thead><tr><th>Part #</th><th>Name & Bin</th><th>On Hand</th><th>Reserved</th><th>Available</th><th>Min / ROP</th><th>Health</th><th style="text-align:right">Unit / Total</th><th style="text-align:right">Actions</th></tr></thead>
        <tbody>${rows || `<tr><td colspan="9" class="empty-state">${esc(t("msg.empty"))}</td></tr>`}</tbody>
      </table></div></div>`;
  },
};
