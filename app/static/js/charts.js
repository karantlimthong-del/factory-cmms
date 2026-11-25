/* Zero-dependency crisp SVG charts for offline industrial factory networks */

const Charts = {
  /**
   * Stacked Bar (Labor + Parts Cost) + Downtime Line SVG Chart
   */
  renderCostDowntimeTrend(trends) {
    if (!trends || !trends.length) {
      return `<div class="empty-state">${esc(t("msg.empty"))}</div>`;
    }

    const W = 620;
    const H = 235;
    const padL = 56;
    const padR = 44;
    const padT = 18;
    const padB = 34;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    const maxCost = Math.max(2000, ...trends.map((d) => d.total_cost)) * 1.18;
    const maxDt = Math.max(4, ...trends.map((d) => d.downtime_hours)) * 1.25;

    const stepX = plotW / trends.length;
    const barW = Math.min(40, stepX * 0.46);

    const gridLines = [0, 0.25, 0.5, 0.75, 1]
      .map((ratio) => {
        const y = padT + plotH * (1 - ratio);
        const val = Math.round((maxCost * ratio) / 100) * 100;
        const label = val >= 1000 ? `${(val / 1000).toFixed(val % 1000 === 0 ? 0 : 1)}k` : `${val}`;
        return `
          <line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="var(--border)" stroke-dasharray="3 3" />
          <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10.5" fill="var(--text-muted)">฿${label}</text>
        `;
      })
      .join("");

    const dtTicks = [0, 0.5, 1]
      .map((ratio) => {
        const y = padT + plotH * (1 - ratio);
        const val = (maxDt * ratio).toFixed(0);
        return `<text x="${W - padR + 8}" y="${y + 4}" text-anchor="start" font-size="10.5" fill="#f59e0b">${val}h</text>`;
      })
      .join("");

    const bars = [];
    const linePoints = [];
    const dots = [];
    const xLabels = [];

    trends.forEach((d, idx) => {
      const cx = padL + stepX * idx + stepX / 2;
      const x = cx - barW / 2;

      const laborH = (d.labor_cost / maxCost) * plotH;
      const partsH = (d.parts_cost / maxCost) * plotH;
      const laborY = padT + plotH - laborH;
      const partsY = laborY - partsH;

      const tip = `${d.month}: Labor ${fmtMoney(d.labor_cost)}, Parts ${fmtMoney(d.parts_cost)}, Downtime ${d.downtime_hours}h (${d.wo_count} WOs)`;

      bars.push(`
        <g>
          <title>${esc(tip)}</title>
          <rect x="${x}" y="${laborY}" width="${barW}" height="${Math.max(0, laborH)}" rx="3" fill="#2563eb" opacity="0.9" />
          <rect x="${x}" y="${partsY}" width="${barW}" height="${Math.max(0, partsH)}" rx="3" fill="#06b6d4" opacity="0.9" />
        </g>
      `);

      const dtY = padT + plotH - (d.downtime_hours / maxDt) * plotH;
      linePoints.push(`${cx.toFixed(1)},${dtY.toFixed(1)}`);
      dots.push(`
        <circle cx="${cx}" cy="${dtY}" r="4" fill="#f59e0b" stroke="var(--bg-surface)" stroke-width="2">
          <title>${esc(tip)}</title>
        </circle>
      `);

      const monthShort = d.month.slice(2); // YY-MM
      xLabels.push(
        `<text x="${cx}" y="${H - 10}" text-anchor="middle" font-size="11" font-weight="600" fill="var(--text-secondary)">${esc(monthShort)}</text>`
      );
    });

    return `
      <svg viewBox="0 0 ${W} ${H}" width="100%" style="display:block;max-height:250px;">
        ${gridLines}
        ${dtTicks}
        ${bars.join("")}
        <polyline points="${linePoints.join(" ")}" fill="none" stroke="#f59e0b" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" />
        ${dots.join("")}
        ${xLabels.join("")}
      </svg>
    `;
  },

  /**
   * Asset Status Donut Chart + Failure Mode Horizontal Bars
   */
  renderAssetHealth(assets, failureCodes) {
    const segments = [
      { key: "Running", count: assets.running, color: "#10b981", label: t("status.Running") },
      { key: "Warning", count: assets.warning, color: "#f59e0b", label: t("status.Warning") },
      { key: "Under Maintenance", count: assets.under_maintenance, color: "#3b82f6", label: t("status.Under Maintenance") },
      { key: "Breakdown", count: assets.breakdown, color: "#ef4444", label: t("status.Breakdown") },
    ].filter((s) => s.count > 0);

    const total = Math.max(1, segments.reduce((acc, s) => acc + s.count, 0));
    const r = 46;
    const circ = 2 * Math.PI * r;
    let offset = 0;

    const arcs = segments
      .map((s) => {
        const dash = (s.count / total) * circ;
        const svgArc = `
          <circle cx="62" cy="62" r="${r}" fill="none" stroke="${s.color}" stroke-width="15"
            stroke-dasharray="${dash.toFixed(2)} ${(circ - dash).toFixed(2)}"
            stroke-dashoffset="${(-offset).toFixed(2)}"
            transform="rotate(-90 62 62)">
            <title>${esc(s.label)}: ${s.count}</title>
          </circle>
        `;
        offset += dash;
        return svgArc;
      })
      .join("");

    const statRows = [
      { label: t("status.Running"), val: assets.running, color: "#10b981" },
      { label: t("status.Warning"), val: assets.warning, color: "#f59e0b" },
      { label: t("status.Under Maintenance"), val: assets.under_maintenance, color: "#3b82f6" },
      { label: t("status.Breakdown"), val: assets.breakdown, color: "#ef4444" },
    ]
      .map(
        (s) => `
      <div class="donut-stat-row">
        <span class="legend-item">
          <span class="legend-swatch" style="background:${s.color}"></span>
          <span>${esc(s.label)}</span>
        </span>
        <strong>${s.val}</strong>
      </div>
    `
      )
      .join("");

    const maxFail = Math.max(1, ...(failureCodes || []).map((f) => f.cnt));
    const failBars = (failureCodes || []).slice(0, 4)
      .map((f) => {
        const pct = Math.round((f.cnt / maxFail) * 100);
        return `
          <div class="bar-row">
            <div class="bar-row-head">
              <span>${esc(f.failure_code)}</span>
              <span style="color:var(--text-muted)">${f.cnt} WOs · ${f.downtime} ${esc(t("unit.hrs"))}</span>
            </div>
            <div class="stock-bar-bg">
              <div class="stock-bar-fill" style="width:${pct}%;background:#6366f1"></div>
            </div>
          </div>
        `;
      })
      .join("");

    return `
      <div class="donut-layout">
        <svg viewBox="0 0 124 124" width="124" height="124" style="flex-shrink:0;">
          <circle cx="62" cy="62" r="${r}" fill="none" stroke="var(--border)" stroke-width="15" />
          ${arcs}
          <text x="62" y="59" text-anchor="middle" font-size="18" font-weight="800" fill="var(--text-primary)">${assets.availability_pct}%</text>
          <text x="62" y="74" text-anchor="middle" font-size="9.5" fill="var(--text-muted)">UPTIME</text>
        </svg>
        <div class="donut-stats">${statRows}</div>
      </div>
      <div class="bar-breakdown">
        <div style="font-size:12px;font-weight:700;color:var(--text-muted);text-transform:uppercase;letter-spacing:.03em">
          ${esc(t("chart.failureCodes"))}
        </div>
        ${failBars || `<div style="font-size:12px;color:var(--text-muted)">${esc(t("chart.noAlerts"))}</div>`}
      </div>
    `;
  },
};
