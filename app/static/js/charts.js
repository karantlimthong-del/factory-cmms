/* Zero-dependency crisp SVG charts for Module 6 KPI Analytics */

const Charts = {
  renderCostDowntimeTrend(trends) {
    if (!trends || !trends.length) return `<div class="empty-state">${esc(t("msg.empty"))}</div>`;
    const W = 620, H = 225, padL = 56, padR = 44, padT = 18, padB = 32;
    const plotW = W - padL - padR, plotH = H - padT - padB;
    const maxCost = Math.max(2000, ...trends.map((d) => d.total_cost)) * 1.18;
    const maxDt = Math.max(4, ...trends.map((d) => d.downtime_hours)) * 1.25;
    const stepX = plotW / trends.length;
    const barW = Math.min(38, stepX * 0.45);

    const gridLines = [0, 0.25, 0.5, 0.75, 1]
      .map((r) => {
        const y = padT + plotH * (1 - r);
        const val = Math.round((maxCost * r) / 100) * 100;
        const lbl = val >= 1000 ? `${(val / 1000).toFixed(val % 1000 === 0 ? 0 : 1)}k` : `${val}`;
        return `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="var(--border)" stroke-dasharray="3 3" />
                <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10.5" fill="var(--text-muted)">฿${lbl}</text>`;
      })
      .join("");

    const dtTicks = [0, 0.5, 1]
      .map((r) => {
        const y = padT + plotH * (1 - r);
        return `<text x="${W - padR + 8}" y="${y + 4}" font-size="10.5" fill="#f59e0b">${(maxDt * r).toFixed(0)}h</text>`;
      })
      .join("");

    const bars = [], pts = [], dots = [], xl = [];
    trends.forEach((d, i) => {
      const cx = padL + stepX * i + stepX / 2;
      const x = cx - barW / 2;
      const lh = (d.labor_cost / maxCost) * plotH;
      const ph = (d.parts_cost / maxCost) * plotH;
      const ly = padT + plotH - lh;
      const py = ly - ph;
      const tip = `${d.month}: Labor ${fmtMoney(d.labor_cost)}, Parts ${fmtMoney(d.parts_cost)}, Downtime ${d.downtime_hours}h`;
      bars.push(`<g><title>${esc(tip)}</title>
        <rect x="${x}" y="${ly}" width="${barW}" height="${Math.max(0, lh)}" rx="3" fill="#2563eb" opacity="0.9"/>
        <rect x="${x}" y="${py}" width="${barW}" height="${Math.max(0, ph)}" rx="3" fill="#06b6d4" opacity="0.9"/>
      </g>`);
      const dy = padT + plotH - (d.downtime_hours / maxDt) * plotH;
      pts.push(`${cx.toFixed(1)},${dy.toFixed(1)}`);
      dots.push(`<circle cx="${cx}" cy="${dy}" r="4" fill="#f59e0b" stroke="var(--bg-surface)" stroke-width="2"><title>${esc(tip)}</title></circle>`);
      xl.push(`<text x="${cx}" y="${H - 8}" text-anchor="middle" font-size="11" font-weight="600" fill="var(--text-secondary)">${esc(d.month.slice(2))}</text>`);
    });

    return `<svg viewBox="0 0 ${W} ${H}" width="100%" style="display:block;max-height:240px">
      ${gridLines}${dtTicks}${bars.join("")}
      <polyline points="${pts.join(" ")}" fill="none" stroke="#f59e0b" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
      ${dots.join("")}${xl.join("")}
    </svg>`;
  },

  renderAssetHealth(assets, failureCodes) {
    const segs = [
      { count: assets.running, color: "#10b981", label: t("status.Running") },
      { count: assets.warning, color: "#f59e0b", label: t("status.Warning") },
      { count: assets.under_maintenance, color: "#3b82f6", label: t("status.Under Maintenance") },
      { count: assets.breakdown, color: "#ef4444", label: t("status.Breakdown") },
    ].filter((s) => s.count > 0);

    const total = Math.max(1, segs.reduce((a, s) => a + s.count, 0));
    const r = 45, circ = 2 * Math.PI * r;
    let offset = 0;
    const arcs = segs.map((s) => {
      const dash = (s.count / total) * circ;
      const el = `<circle cx="60" cy="60" r="${r}" fill="none" stroke="${s.color}" stroke-width="14"
        stroke-dasharray="${dash.toFixed(2)} ${(circ - dash).toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}" transform="rotate(-90 60 60)"/>`;
      offset += dash;
      return el;
    }).join("");

    const statRows = [
      { label: t("status.Running"), val: assets.running, color: "#10b981" },
      { label: t("status.Warning"), val: assets.warning, color: "#f59e0b" },
      { label: t("status.Under Maintenance"), val: assets.under_maintenance, color: "#3b82f6" },
      { label: t("status.Breakdown"), val: assets.breakdown, color: "#ef4444" },
    ].map((s) => `<div class="donut-stat-row"><span class="legend-item"><span class="legend-swatch" style="background:${s.color}"></span>${esc(s.label)}</span><strong>${s.val}</strong></div>`).join("");

    const maxFail = Math.max(1, ...(failureCodes || []).map((f) => f.cnt));
    const failBars = (failureCodes || []).slice(0, 4).map((f) => `
      <div>
        <div class="bar-row-head"><span class="mono-code" style="font-size:11px">${esc(f.problem_code)}</span><span style="color:var(--text-muted)">${f.cnt} WOs · ${f.downtime}h</span></div>
        <div class="stock-bar-bg"><div class="stock-bar-fill" style="width:${Math.round((f.cnt / maxFail) * 100)}%;background:#6366f1"></div></div>
      </div>
    `).join("");

    return `
      <div class="donut-layout">
        <svg viewBox="0 0 120 120" width="120" height="120" style="flex-shrink:0">
          <circle cx="60" cy="60" r="${r}" fill="none" stroke="var(--border)" stroke-width="14"/>
          ${arcs}
          <text x="60" y="57" text-anchor="middle" font-size="16" font-weight="800" fill="var(--text-primary)">${assets.fleet_running_pct}%</text>
          <text x="60" y="72" text-anchor="middle" font-size="9" fill="var(--text-muted)">RUNNING</text>
        </svg>
        <div class="donut-stats">${statRows}</div>
      </div>
      <div class="bar-breakdown">
        <div style="font-size:11.5px;font-weight:700;color:var(--text-muted);text-transform:uppercase">RCA Problem Codes</div>
        ${failBars || `<div style="font-size:12px;color:var(--text-muted)">-</div>`}
      </div>
    `;
  },
};
