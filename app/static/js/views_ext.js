/* Module 5 (Workforce, Vendors, PTW/LOTO) & Module 7 (RBAC Users, LINE, IIoT/MQTT, ERP) Views */

const ViewsExt = {
  /* ═══ MODULE 5: WORKFORCE, VENDORS & PTW/LOTO ═════════════════════════════ */
  workforceView(subtab, techs, vendors, permits) {
    const pendingPTW = permits.filter((p) => p.status === "Pending").length;
    const tabs = `
      <div class="subtabs">
        <button class="subtab-btn ${subtab === "techs" ? "active" : ""}" data-subtab="techs">👷 Technicians & Skill Matrix (${techs.length})</button>
        <button class="subtab-btn ${subtab === "vendors" ? "active" : ""}" data-subtab="vendors">🤝 Vendors & AMC/SLA (${vendors.length})</button>
        <button class="subtab-btn ${subtab === "permits" ? "active" : ""}" data-subtab="permits">
          🔒 Work Permits / LOTO (${permits.length}) ${pendingPTW > 0 ? `<span class="pill pill-amber">${pendingPTW}</span>` : ""}
        </button>
      </div>
    `;

    if (subtab === "vendors") {
      const rows = vendors
        .map(
          (v) => `
        <tr>
          <td><div class="cell-main">${esc(v.company_name)}</div><div class="cell-sub">${esc(v.specialty)}</div></td>
          <td><div class="cell-main">${esc(v.contact_name || "-")}</div><div class="cell-sub">${esc(v.phone)} · ${esc(v.email)}</div></td>
          <td><span class="pill pill-blue">SLA ${v.sla_hours}h</span></td>
          <td>${esc(v.amc_expiry || "-")}</td>
          <td>${v.wo_count} WOs</td>
          <td>
            <div class="row-actions">
              <button class="btn btn-ghost btn-xs" data-action="delete-vendor" data-id="${v.vendor_id}">✕</button>
            </div>
          </td>
        </tr>`
        )
        .join("");
      return `
        ${tabs}
        <div class="toolbar">
          <div></div>
          <div class="toolbar-group">
            <button class="btn btn-secondary btn-sm" data-action="export-xlsx" data-module="vendors">📊 ${esc(t("action.exportExcel"))}</button>
            <button class="btn btn-primary btn-sm" data-action="new-vendor">+ ${esc(t("action.newVendor"))}</button>
          </div>
        </div>
        <div class="card"><div class="table-wrap"><table class="data-table">
          <thead><tr><th>Company & Specialty</th><th>Contact</th><th>SLA</th><th>AMC Expiry</th><th>Jobs</th><th style="text-align:right">Actions</th></tr></thead>
          <tbody>${rows || `<tr><td colspan="6" class="empty-state">-</td></tr>`}</tbody>
        </table></div></div>`;
    }

    if (subtab === "permits") {
      const rows = permits
        .map(
          (p) => `
        <tr>
          <td><span class="mono-code">${esc(p.permit_number)}</span></td>
          <td><span class="pill pill-purple">${esc(p.permit_type)}</span></td>
          <td><div class="cell-main">${esc(p.wo_number)} · ${esc(p.asset_code)}</div><div class="cell-sub">${esc(p.wo_title)}</div></td>
          <td><div class="cell-main">${esc(p.hazards || "-")}</div><div class="cell-sub">Precautions: ${esc(p.precautions || "-")}</div></td>
          <td><div class="cell-sub">${esc((p.valid_from || "").replace("T", " "))} → ${esc((p.valid_to || "").replace("T", " "))}</div><div>Approver: ${esc(p.approved_by || "-")}</div></td>
          <td><span class="pill ${p.status === "Active" ? "pill-green" : p.status === "Pending" ? "pill-amber" : p.status === "Approved" ? "pill-blue" : "pill-gray"}">${esc(p.status)}</span></td>
          <td>
            <div class="row-actions">
              ${p.status === "Pending" ? `<button class="btn btn-success btn-xs" data-action="permit-status" data-id="${p.permit_id}" data-status="Active">Approve & Activate</button>` : ""}
              ${p.status === "Active" ? `<button class="btn btn-secondary btn-xs" data-action="permit-status" data-id="${p.permit_id}" data-status="Closed">Close PTW</button>` : ""}
            </div>
          </td>
        </tr>`
        )
        .join("");
      return `
        ${tabs}
        <div class="toolbar">
          <div></div>
          <div class="toolbar-group">
            <button class="btn btn-secondary btn-sm" data-action="export-xlsx" data-module="work-permits">📊 ${esc(t("action.exportExcel"))}</button>
            <button class="btn btn-primary btn-sm" data-action="new-permit">+ ${esc(t("action.newPermit"))}</button>
          </div>
        </div>
        <div class="card"><div class="table-wrap"><table class="data-table">
          <thead><tr><th>Permit #</th><th>Type</th><th>Work Order</th><th>Hazards & LOTO Precautions</th><th>Validity & Approver</th><th>Status</th><th style="text-align:right">Actions</th></tr></thead>
          <tbody>${rows || `<tr><td colspan="7" class="empty-state">-</td></tr>`}</tbody>
        </table></div></div>`;
    }

    const rows = techs
      .map(
        (tc) => `
      <tr>
        <td><span class="mono-code">${esc(tc.employee_code)}</span></td>
        <td><div class="cell-main">${esc(tc.full_name)}</div><div class="cell-sub">${esc(tc.phone || "-")}</div></td>
        <td><div style="display:flex;gap:4px;flex-wrap:wrap">${(tc.skills || []).map((sk) => `<span class="pill pill-info">${esc(sk)}</span>`).join("")}</div></td>
        <td>${esc(tc.shift_schedule)}</td>
        <td style="font-weight:700">${fmtMoney(tc.hourly_rate)}/h</td>
        <td><span class="pill ${tc.status === "Available" ? "pill-green" : tc.status === "Busy" ? "pill-amber" : "pill-gray"}">${esc(tc.status)}</span></td>
        <td><strong>${tc.active_wo_count}</strong> active · ${tc.total_hours_logged}h logged</td>
        <td><div class="row-actions"><button class="btn btn-ghost btn-xs" data-action="delete-tech" data-id="${tc.tech_id}">✕</button></div></td>
      </tr>`
      )
      .join("");

    return `
      ${tabs}
      <div class="toolbar">
        <div></div>
        <div class="toolbar-group">
          <button class="btn btn-secondary btn-sm" data-action="export-xlsx" data-module="technicians">📊 ${esc(t("action.exportExcel"))}</button>
          <button class="btn btn-primary btn-sm" data-action="new-tech">+ ${esc(t("action.newTech"))}</button>
        </div>
      </div>
      <div class="card"><div class="table-wrap"><table class="data-table">
        <thead><tr><th>Emp Code</th><th>Name & Phone</th><th>Skill Matrix</th><th>Shift</th><th>Rate</th><th>Status</th><th>Workload</th><th style="text-align:right">Actions</th></tr></thead>
        <tbody>${rows || `<tr><td colspan="8" class="empty-state">-</td></tr>`}</tbody>
      </table></div></div>`;
  },

  /* ═══ MODULE 7: SECURITY (RBAC), LINE, IIoT/MQTT, ERP & LOGS ══════════════ */
  adminView(subtab, users, configs, logs, erpData, assets, wideiotStatus = null) {
    const tabs = `
      <div class="subtabs">
        <button class="subtab-btn ${subtab === "users" ? "active" : ""}" data-subtab="users">🛡 RBAC Users (${users.length})</button>
        <button class="subtab-btn ${subtab === "line" ? "active" : ""}" data-subtab="line">💬 LINE Messaging API</button>
        <button class="subtab-btn ${subtab === "iot" ? "active" : ""}" data-subtab="iot">📡 WideIOT / MQTT Gateway</button>
        <button class="subtab-btn ${subtab === "erp" ? "active" : ""}" data-subtab="erp">🏛 ERP Webhook & Cost Centers</button>
        <button class="subtab-btn ${subtab === "logs" ? "active" : ""}" data-subtab="logs">📜 Integration Logs (${logs.length})</button>
      </div>
    `;

    if (subtab === "line") {
      const lineCfg = configs.line_messaging || { is_enabled: false, config_value: {} };
      const v = lineCfg.config_value || {};
      return `
        ${tabs}
        <div class="grid-2-equal">
          <div class="card">
            <div class="card-header"><h3 class="card-title">LINE Messaging API / OA Group Config</h3></div>
            <div class="card-body">
              <form id="lineCfgForm" class="form-grid">
                <div class="form-field full">
                  <label class="checkbox-row"><input type="checkbox" name="is_enabled" ${lineCfg.is_enabled ? "checked" : ""} /> <strong>Enable live LINE Push API delivery</strong></label>
                </div>
                <div class="form-field full">
                  <label class="form-label">Channel Access Token (Bearer)</label>
                  <input name="channel_access_token" class="input" value="${esc(v.channel_access_token || "")}" placeholder="Paste LINE Messaging API Channel Access Token..." />
                </div>
                <div class="form-field full">
                  <label class="form-label">Target Group ID / User ID</label>
                  <input name="target_id" class="input" value="${esc(v.target_id || "")}" placeholder="Cxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx" />
                </div>
                <div class="form-field full">
                  <button type="button" class="btn btn-primary" data-action="save-line-cfg">💾 Save LINE Config</button>
                </div>
              </form>
            </div>
          </div>
          <div class="card">
            <div class="card-header"><h3 class="card-title">Send Test Notification</h3></div>
            <div class="card-body">
              <p style="font-size:12.5px;color:var(--text-muted);margin-top:0">Test sending an alert to LINE OA/Group. If disabled or token empty, it records a safe DryRun event in Integration Logs.</p>
              <div class="form-field" style="margin-bottom:12px">
                <label class="form-label">Test Message</label>
                <textarea id="lineTestMsg" class="textarea">[FactoryCore CMMS] ทดสอบการเชื่อมต่อระบบแจ้งเตือน LINE Messaging API</textarea>
              </div>
              <button class="btn btn-success" data-action="send-line-test">📨 Send Test Push</button>
            </div>
          </div>
        </div>`;
    }

    if (subtab === "iot") {
      const iotCfg = configs.iot_mqtt || { is_enabled: false, config_value: {} };
      const v = iotCfg.config_value || {};
      const mq = wideiotStatus?.mqtt || {};
      const webhookUrl = `${window.location.origin}/api/integrations/wideiot/webhook`;
      return `
        ${tabs}
        <div class="grid-2-equal">
          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">📡 WideIOT HTTP Webhook & Built-in MQTT Broker</h3>
                <div class="card-subtitle">เชื่อมต่อกล่อง WideIOT (WG583 / WG585 / WG783 / WG793) เข้าสู่ระบบโดยตรง</div>
              </div>
              <span class="pill ${mq.connected ? "pill-green" : mq.enabled ? "pill-amber" : "pill-gray"}">
                MQTT: ${mq.connected ? "Connected" : mq.enabled ? "Connecting..." : "HTTP Webhook Mode"}
              </span>
            </div>
            <div class="card-body">
              <div class="detail-section" style="margin-bottom:14px">
                <div class="detail-section-title">1. HTTP/HTTPS Push Webhook URL (วางในหน้าตั้งค่า WideIOT ได้ทันที)</div>
                <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
                  <code style="flex:1;padding:7px 10px;background:var(--bg-surface);border:1px solid var(--border);border-radius:6px;word-break:break-all">${esc(webhookUrl)}</code>
                  <button type="button" class="btn btn-secondary btn-xs" data-action="copy-text" data-text="${esc(webhookUrl)}">📋 Copy URL</button>
                </div>
                <div style="font-size:11.5px;color:var(--text-muted);margin-top:6px">
                  ผูกเครื่องจักรแล้ว: <strong>${wideiotStatus?.linked_assets ?? 0}</strong> เครื่อง · ส่งข้อมูลเข้ามาแล้ว: <strong>${wideiotStatus?.reporting_assets ?? 0}</strong> เครื่อง
                </div>
              </div>

              <form id="wideiotCfgForm" class="form-grid">
                <div class="form-field full">
                  <label class="form-label">Webhook Security Token (ทางเลือก — หากตั้งค่า ต้องส่ง Header <code>X-Gateway-Token</code> หรือ <code>?token=...</code>)</label>
                  <input name="gateway_token" class="input" value="${esc(v.gateway_token || "")}" placeholder="เว้นว่างได้หากไม่ใช้ Token" />
                </div>
                <div class="form-field full" style="margin-top:4px">
                  <label class="checkbox-row">
                    <input type="checkbox" name="is_enabled" ${iotCfg.is_enabled ? "checked" : ""} />
                    <strong>2. เปิดใช้งาน Built-in MQTT Subscriber (ให้เซิร์ฟเวอร์เกาะ MQTT Broker รับข้อมูลอัตโนมัติ)</strong>
                  </label>
                </div>
                <div class="form-field">
                  <label class="form-label">MQTT Broker Host</label>
                  <input name="broker_host" class="input" value="${esc(v.broker_host || "")}" placeholder="broker.emqx.io หรือ IP ของคุณ" />
                </div>
                <div class="form-field">
                  <label class="form-label">MQTT Port</label>
                  <input name="broker_port" type="number" class="input" value="${esc(v.broker_port || 1883)}" />
                </div>
                <div class="form-field">
                  <label class="form-label">MQTT Username (ถ้ามี)</label>
                  <input name="username" class="input" value="${esc(v.username || "")}" />
                </div>
                <div class="form-field">
                  <label class="form-label">MQTT Password (ถ้ามี)</label>
                  <input name="password" type="password" class="input" value="${esc(v.password || "")}" />
                </div>
                <div class="form-field full">
                  <label class="form-label">Subscribe Topic Pattern</label>
                  <input name="topic_pattern" class="input" value="${esc(v.topic_pattern || "wideiot/#")}" placeholder="wideiot/#" />
                </div>
                ${mq.last_error ? `<div class="form-field full" style="color:var(--danger);font-size:12px">MQTT Warning: ${esc(mq.last_error)}</div>` : ""}
                <div class="form-field full">
                  <button type="button" class="btn btn-primary" data-action="save-wideiot-cfg">💾 บันทึกการตั้งค่า WideIOT & MQTT</button>
                </div>
              </form>
            </div>
          </div>

          <div class="card">
            <div class="card-header"><h3 class="card-title">🧪 ทดสอบรับ Payload W-JSON ของ WideIOT</h3></div>
            <div class="card-body">
              <p style="font-size:12.5px;color:var(--text-muted);margin-top:0">
                หลังเพิ่มเครื่องจักรและกรอก <strong>Gateway ID</strong> ในเมนู <strong>M1: เครื่องจักร</strong> แล้ว สามารถวางตัวอย่าง JSON ที่กล่อง WideIOT ส่งออกมาเพื่อทดสอบการจับคู่ Tag และมิเตอร์ได้ที่นี่:
              </p>
              <div class="form-field" style="margin-bottom:10px">
                <label class="form-label">WideIOT JSON Payload</label>
                <textarea id="wideiotTestJson" class="textarea" style="min-height:150px;font-family:var(--font-mono);font-size:12px">{
  "gateway_id": "WG783-01",
  "device_id": "PLC_1",
  "data": {
    "values": {
      "running_state": 1,
      "run_hours": 125.5,
      "temperature": 46.8,
      "vibration": 2.1
    }
  }
}</textarea>
              </div>
              <button type="button" class="btn btn-success" data-action="test-wideiot-webhook">⚡ ทดสอบส่งเข้า Webhook</button>
            </div>
          </div>
        </div>`;
    }

    if (subtab === "erp") {
      const erpCfg = configs.erp_webhook || { is_enabled: false, config_value: {} };
      const v = erpCfg.config_value || {};
      const ccRows = (erpData.cost_centers || [])
        .map(
          (c) => `
        <tr>
          <td><span class="mono-code">${esc(c.cost_center)}</span></td>
          <td>${esc(c.location_name)}</td>
          <td>${c.wo_count}</td>
          <td style="text-align:right">${fmtMoney(c.labor_cost)}</td>
          <td style="text-align:right">${fmtMoney(c.parts_cost)}</td>
          <td style="text-align:right;font-weight:700">${fmtMoney(c.total_cost)}</td>
        </tr>`
        )
        .join("");

      return `
        ${tabs}
        <div class="grid-2-equal">
          <div class="card">
            <div class="card-header"><h3 class="card-title">ERP Webhook Config (SAP / Odoo)</h3></div>
            <div class="card-body">
              <form id="erpCfgForm" class="form-grid">
                <div class="form-field full">
                  <label class="checkbox-row"><input type="checkbox" name="is_enabled" ${erpCfg.is_enabled ? "checked" : ""} /> <strong>Enable outbound ERP Webhooks (wo.closed, inventory.issued)</strong></label>
                </div>
                <div class="form-field full">
                  <label class="form-label">Webhook Endpoint URL</label>
                  <input name="webhook_url" class="input" value="${esc(v.webhook_url || "")}" placeholder="https://erp.company.local/api/cmms/webhook" />
                </div>
                <div class="form-field full">
                  <label class="form-label">X-API-Key Secret</label>
                  <input name="api_key" class="input" value="${esc(v.api_key || "")}" placeholder="Optional API Key" />
                </div>
                <div class="form-field full">
                  <button type="button" class="btn btn-primary" data-action="save-erp-cfg">💾 Save ERP Webhook</button>
                </div>
              </form>
            </div>
          </div>
          <div class="card">
            <div class="card-header">
              <h3 class="card-title">Cost Center Accounting Feed</h3>
              <a class="btn btn-secondary btn-xs" href="/api/integrations/erp/cost-summary" target="_blank">JSON API →</a>
            </div>
            <div class="table-wrap"><table class="data-table">
              <thead><tr><th>Cost Center</th><th>Location</th><th>WOs</th><th style="text-align:right">Labor</th><th style="text-align:right">Parts</th><th style="text-align:right">Total</th></tr></thead>
              <tbody>${ccRows}</tbody>
            </table></div>
          </div>
        </div>`;
    }

    if (subtab === "logs") {
      const rows = logs
        .map(
          (l) => `
        <tr>
          <td style="white-space:nowrap">${esc(l.created_at.replace("T", " "))}</td>
          <td><span class="pill ${l.channel === "IoT" ? "pill-purple" : l.channel === "LINE" ? "pill-green" : "pill-blue"}">${esc(l.channel)}</span></td>
          <td><span class="mono-code">${esc(l.event_type)}</span></td>
          <td><span class="pill ${l.status === "Success" ? "pill-green" : l.status === "DryRun" ? "pill-amber" : "pill-red"}">${esc(l.status)}</span></td>
          <td style="font-size:12px">${esc(l.response_summary)}</td>
        </tr>`
        )
        .join("");
      return `
        ${tabs}
        <div class="card"><div class="table-wrap"><table class="data-table">
          <thead><tr><th>Timestamp</th><th>Channel</th><th>Event</th><th>Status</th><th>Summary</th></tr></thead>
          <tbody>${rows || `<tr><td colspan="5" class="empty-state">-</td></tr>`}</tbody>
        </table></div></div>`;
    }

    const uRows = users
      .map(
        (u) => `
      <tr>
        <td><span class="mono-code">${esc(u.username)}</span></td>
        <td><strong>${esc(u.full_name)}</strong></td>
        <td>${esc(u.email || "-")}</td>
        <td><span class="pill ${u.role === "Admin" ? "pill-red" : u.role === "Supervisor" ? "pill-purple" : u.role === "Technician" ? "pill-blue" : u.role === "Storekeeper" ? "pill-amber" : "pill-gray"}">${esc(u.role)}</span></td>
        <td><span class="pill ${u.is_active ? "pill-green" : "pill-gray"}">${u.is_active ? "Active" : "Disabled"}</span></td>
        <td>
          <div class="row-actions">
            <button class="btn btn-secondary btn-xs" data-action="edit-user" data-id="${u.user_id}">✎ Edit / Reset PW</button>
            <button class="btn btn-ghost btn-xs" data-action="delete-user" data-id="${u.user_id}">✕</button>
          </div>
        </td>
      </tr>`
      )
      .join("");

    return `
      ${tabs}
      <div class="toolbar">
        <div class="toolbar-group"><span style="font-size:12.5px;color:var(--text-muted)">RBAC Roles: Admin · Supervisor · Technician · Storekeeper · Requester</span></div>
        <button class="btn btn-primary btn-sm" data-action="new-user">+ ${esc(t("action.newUser"))}</button>
      </div>
      <div class="card"><div class="table-wrap"><table class="data-table">
        <thead><tr><th>Username</th><th>Full Name</th><th>Email</th><th>Role</th><th>Status</th><th style="text-align:right">Actions</th></tr></thead>
        <tbody>${uRows}</tbody>
      </table></div></div>`;
  },
};
