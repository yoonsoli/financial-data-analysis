// 외부 라이브러리 없는 SVG 차트 모음. 색은 CSS 변수(--fin, --ai, --ens, --base 등)로만 지정한다.
const NS = "http://www.w3.org/2000/svg";
function svgEl(tag, attrs = {}, parent = null, style = null) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (style) Object.assign(e.style, style);
  if (parent) parent.appendChild(e);
  return e;
}
function hEl(tag, cls, parent, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  if (parent) parent.appendChild(e);
  return e;
}
const fmt = (v, d = 3) => (v === null || v === undefined || Number.isNaN(v) ? "–" : Number(v).toFixed(d));
const pct = (v, d = 1) => (v === null || v === undefined ? "–" : (v * 100).toFixed(d) + "%");
const FAMCOLOR = { fin: "var(--fin)", ai: "var(--ai)", ens: "var(--ens)", base: "var(--base)", actual: "var(--actual)" };
const FAMNAME = { fin: "금융 전용 모형", ai: "범용 AI 모형", ens: "앙상블", base: "기준모형" };

// ---------- 툴팁 (값이 앞, 이름은 뒤. 텍스트는 textContent로만 넣는다)
const tip = hEl("div", "tip", document.body);
function showTip(evt, title, rows) {
  tip.replaceChildren();
  if (title) hEl("div", "tip-title", tip, title);
  for (const r of rows) {
    const row = hEl("div", "tip-row", tip);
    const key = hEl("span", "tip-key", row);
    if (r.color) key.style.background = r.color; else key.style.visibility = "hidden";
    hEl("strong", "", row, r.value);
    hEl("span", "tip-label", row, r.label);
  }
  tip.style.display = "block";
  const pad = 14, w = tip.offsetWidth, h = tip.offsetHeight;
  let x = evt.clientX + pad, y = evt.clientY + pad;
  if (x + w > window.innerWidth - 8) x = evt.clientX - w - pad;
  if (y + h > window.innerHeight - 8) y = evt.clientY - h - pad;
  tip.style.left = x + "px"; tip.style.top = y + "px";
}
function hideTip() { tip.style.display = "none"; }

function niceTicks(max, n = 4, min = 0) {
  const span = max - min, raw = span / n, mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => span / s <= n) || 10 * mag;
  const out = []; for (let v = Math.ceil(min / step) * step; v <= max + 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}
function legend(container, items, kind = "line") {
  const lg = hEl("div", "legend", container);
  for (const it of items) {
    const li = hEl("span", "lg-item", lg);
    const sw = hEl("span", kind === "line" ? "lg-line" : "lg-box", li);
    sw.style.background = it.color;
    hEl("span", "", li, it.name);
  }
  return lg;
}
function width(container) { return Math.max(320, container.clientWidth || 720); }

// ---------- 선 그래프 (십자선 + 모든 계열 값 툴팁)
function lineChart(container, o) {
  const W = width(container), H = o.height || 300, m = { l: 48, r: o.endLabels ? 120 : 16, t: 12, b: 30 };
  if (o.series.length > 1) legend(container, o.series.map((s) => ({ name: s.name, color: s.color })));
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img", "aria-label": o.aria || "" }, container);
  const data = o.data, n = data.length;
  const ymax = o.yMax || Math.max(...data.flatMap((d) => o.series.map((s) => d[s.key] ?? 0))) * 1.05;
  const X = (i) => m.l + (i / (n - 1)) * (W - m.l - m.r), Y = (v) => H - m.b - (v / ymax) * (H - m.t - m.b);
  const idxOf = (d) => { let k = data.findIndex((r) => r.d >= d); return k < 0 ? n - 1 : k; };
  for (const b of o.bands || []) {
    const a = X(idxOf(b.from)), z = X(idxOf(b.to));
    svgEl("rect", { x: a, y: m.t, width: Math.max(1, z - a), height: H - m.t - m.b }, svg, { fill: b.fill, opacity: 0.12 });
    const t = svgEl("text", { x: a + 6, y: m.t + 14, class: "band-label" }, svg); t.textContent = b.label;
  }
  for (const v of niceTicks(ymax, 4)) {
    svgEl("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: v === 0 ? "axis" : "grid" }, svg);
    const t = svgEl("text", { x: m.l - 8, y: Y(v) + 4, class: "tick", "text-anchor": "end" }, svg); t.textContent = v + (o.yUnit || "");
  }
  // x 눈금: 연도 또는 월
  const years = new Set(data.map((d) => d.d.slice(0, 4)));
  const byYear = years.size > 3, every = byYear ? Math.ceil(years.size / 8) : 1;
  let last = null, cnt = 0, lastX = -1e9;
  data.forEach((d, i) => {
    const key = byYear ? d.d.slice(0, 4) : d.d.slice(0, 7);
    if (key !== last) {
      last = key;
      if (cnt++ % every === 0 && (byYear || +d.d.slice(5, 7) % (o.monthStep || 3) === 1) && X(i) - lastX > 44) {
        lastX = X(i);
        const t = svgEl("text", { x: X(i), y: H - 10, class: "tick", "text-anchor": "middle" }, svg);
        t.textContent = byYear ? key : key.replace("-", ".");
      }
    }
  });
  for (const r of o.refs || []) {
    svgEl("line", { x1: m.l, x2: W - m.r, y1: Y(r.value), y2: Y(r.value), class: "ref" }, svg);
    const t = svgEl("text", { x: W - m.r - 4, y: Y(r.value) - 5, class: "ref-label", "text-anchor": "end" }, svg); t.textContent = r.label;
  }
  for (const s of o.series) {
    let dstr = "";
    data.forEach((d, i) => { if (d[s.key] != null) dstr += (dstr ? "L" : "M") + X(i).toFixed(1) + "," + Y(d[s.key]).toFixed(1); });
    svgEl("path", { d: dstr, fill: "none", "stroke-width": s.width || 2, "stroke-linejoin": "round", "stroke-linecap": "round" }, svg, { stroke: s.color });
  }
  if (o.endLabels) {
    let used = [];
    const ends = o.series.map((s) => ({ s, y: Y(data[n - 1][s.key]) })).sort((a, b) => a.y - b.y);
    for (const e of ends) {
      let y = e.y; for (const u of used) if (Math.abs(u - y) < 13) y = u + 13; used.push(y);
      svgEl("line", { x1: X(n - 1) + 3, x2: X(n - 1) + 10, y1: e.y, y2: y, class: "leader" }, svg);
      const t = svgEl("text", { x: X(n - 1) + 13, y: y + 4, class: "end-label" }, svg); t.textContent = e.s.short || e.s.name;
    }
  }
  for (const mk of o.markers || []) {
    const i = idxOf(mk.d);
    svgEl("line", { x1: X(i), x2: X(i), y1: m.t, y2: H - m.b, class: "marker-line" }, svg);
    const t = svgEl("text", { x: X(i) + (mk.left ? -4 : 4), y: m.t + 14 + (mk.dy || 0), class: "marker-label", "text-anchor": mk.left ? "end" : "start" }, svg); t.textContent = mk.label;
  }
  const cross = svgEl("line", { y1: m.t, y2: H - m.b, class: "cross", visibility: "hidden" }, svg);
  const dots = o.series.map((s) => svgEl("circle", { r: 4, visibility: "hidden", class: "dot" }, svg, { fill: s.color }));
  const hit = svgEl("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent", tabindex: 0 }, svg);
  const at = (evt) => {
    const p = svg.createSVGPoint(); p.x = evt.clientX; p.y = evt.clientY;
    const q = p.matrixTransform(svg.getScreenCTM().inverse());
    const i = Math.max(0, Math.min(n - 1, Math.round(((q.x - m.l) / (W - m.l - m.r)) * (n - 1))));
    cross.setAttribute("x1", X(i)); cross.setAttribute("x2", X(i)); cross.setAttribute("visibility", "visible");
    o.series.forEach((s, k) => { const v = data[i][s.key]; if (v == null) return; dots[k].setAttribute("cx", X(i)); dots[k].setAttribute("cy", Y(v)); dots[k].setAttribute("visibility", "visible"); });
    showTip(evt, data[i].d, o.series.map((s) => ({ color: s.color, value: fmt(data[i][s.key], o.dec ?? 1) + (o.yUnit || ""), label: s.name })));
  };
  hit.addEventListener("pointermove", at);
  hit.addEventListener("pointerleave", () => { hideTip(); cross.setAttribute("visibility", "hidden"); dots.forEach((d) => d.setAttribute("visibility", "hidden")); });
  return svg;
}

// ---------- 가로 막대 (값은 막대 끝, 기준선 선택)
function barChart(container, o) {
  const W = width(container), row = o.row || 34, lw = o.labelWidth || 190, m = { l: lw, r: 90, t: o.ref ? 22 : 6, b: 24 };
  const H = m.t + m.b + row * o.items.length;
  const fams = [...new Set(o.items.map((d) => d.fam))].filter(Boolean);
  if (!o.noLegend && fams.length > 1) legend(container, fams.map((f) => ({ name: FAMNAME[f], color: FAMCOLOR[f] })), "box");
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img", "aria-label": o.aria || "" }, container);
  const xmax = o.xMax || Math.max(...o.items.map((d) => d.value)) * 1.08;
  const X = (v) => m.l + (v / xmax) * (W - m.l - m.r);
  for (const v of niceTicks(xmax, 4)) {
    svgEl("line", { x1: X(v), x2: X(v), y1: m.t, y2: H - m.b, class: v === 0 ? "axis" : "grid" }, svg);
    const t = svgEl("text", { x: X(v), y: H - 6, class: "tick", "text-anchor": "middle" }, svg); t.textContent = o.tickFmt ? o.tickFmt(v) : v;
  }
  o.items.forEach((d, i) => {
    const y = m.t + i * row + (row - 18) / 2, x0 = X(0), x1 = Math.max(X(d.value), x0 + 2), r = Math.min(4, x1 - x0);
    const g = svgEl("g", { class: "bar" + (d.dim ? " dim" : ""), tabindex: 0 }, svg);
    svgEl("rect", { x: 0, y: y - 6, width: W, height: row, fill: "transparent" }, g);
    svgEl("path", { d: `M${x0},${y}H${x1 - r}Q${x1},${y} ${x1},${y + r}V${y + 18 - r}Q${x1},${y + 18} ${x1 - r},${y + 18}H${x0}Z` }, g, { fill: d.color || FAMCOLOR[d.fam] });
    const lab = svgEl("text", { x: m.l - 10, y: y + 13, class: "bar-label" + (d.bold ? " strong" : ""), "text-anchor": "end" }, g); lab.textContent = d.label;
    const val = svgEl("text", { x: x1 + 6, y: y + 13, class: "bar-value" + (d.bold ? " strong" : "") }, g); val.textContent = (o.valFmt ? o.valFmt(d.value) : fmt(d.value)) + (d.note ? "  " + d.note : "");
    const show = (e) => showTip(e, d.label, [{ color: d.color || FAMCOLOR[d.fam], value: o.valFmt ? o.valFmt(d.value) : fmt(d.value), label: o.valName || "" }, ...(d.extra || [])]);
    g.addEventListener("pointermove", show); g.addEventListener("pointerleave", hideTip);
    g.addEventListener("focus", (e) => { const b = g.getBoundingClientRect(); show({ clientX: b.right - 80, clientY: b.top }); }); g.addEventListener("blur", hideTip);
  });
  if (o.ref) {
    svgEl("line", { x1: X(o.ref.value), x2: X(o.ref.value), y1: m.t - 6, y2: H - m.b, class: "ref" }, svg);
    const t = svgEl("text", { x: X(o.ref.value) + 4, y: m.t - 9, class: "ref-label" }, svg); t.textContent = o.ref.label;
  }
  return svg;
}

// ---------- 순위 변화 (왼쪽 → 오른쪽). 강조한 모형만 색, 나머지는 회색
function slopeChart(container, o) {
  const N = o.items.length, W = width(container), row = 30, m = { t: 34, b: 10 }, H = m.t + m.b + row * N;
  const narrow = W < 560;  // 좁으면 왼쪽엔 순위만, 이름은 오른쪽에만
  const xl = narrow ? 44 : Math.min(240, W * 0.32), xr = narrow ? W - 170 : W - Math.min(240, W * 0.32);
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img", "aria-label": o.aria || "" }, container);
  const Y = (rk) => m.t + (rk - 1) * row + row / 2;
  for (const [x, t, a] of [[xl, o.leftTitle, "end"], [xr, o.rightTitle, "start"]]) {
    const e = svgEl("text", { x: x + (a === "end" ? -8 : 8), y: 16, class: "col-title", "text-anchor": a }, svg); e.textContent = t;
  }
  const order = [...o.items].sort((a, b) => (a.emph ? 1 : 0) - (b.emph ? 1 : 0));
  for (const d of order) {
    const col = d.emph ? d.color || FAMCOLOR[d.fam] : "var(--muted-line)";
    const g = svgEl("g", { class: "slope" + (d.emph ? " emph" : ""), tabindex: 0 }, svg);
    svgEl("line", { x1: xl, y1: Y(d.a), x2: xr, y2: Y(d.b), "stroke-width": d.emph ? 3 : 1.5 }, g, { stroke: col });
    svgEl("line", { x1: xl, y1: Y(d.a), x2: xr, y2: Y(d.b), "stroke-width": 16, stroke: "transparent" }, g);
    for (const [x, rk] of [[xl, d.a], [xr, d.b]]) svgEl("circle", { cx: x, cy: Y(rk), r: d.emph ? 6 : 4.5, class: "ring" }, g, { fill: col });
    const L = svgEl("text", { x: xl - 14, y: Y(d.a) + 4, "text-anchor": "end", class: "slope-label" + (d.emph ? " strong" : "") }, g); L.textContent = narrow ? `${d.a}위` : `${d.label}  ${d.a}위`;
    const R = svgEl("text", { x: xr + 14, y: Y(d.b) + 4, class: "slope-label" + (d.emph ? " strong" : "") }, g); R.textContent = `${d.b}위  ${d.label}`;
    const show = (e) => showTip(e, d.label, [{ value: `${d.a}위 → ${d.b}위`, label: "", color: col }, ...(d.extra || [])]);
    g.addEventListener("pointermove", show); g.addEventListener("pointerleave", hideTip);
  }
  return svg;
}

// ---------- 사건 구간: 일별 수익률 막대 + 99% VaR 선(손실 쪽, 음수)
function eventChart(container, o) {
  const W = width(container), H = o.height || 320, m = { l: 48, r: 16, t: 12, b: 30 };
  legend(container, [{ name: "일별 수익률", color: "var(--bar-neutral)" }, ...o.lines.map((l) => ({ name: l.name, color: l.color })), { name: o.breachLabel || "손실이 VaR을 넘은 날(✕)", color: "var(--critical)" }]);
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img", "aria-label": o.aria || "" }, container);
  const d = o.data, n = d.length, lo = Math.min(...d.map((r) => Math.min(r.ret, ...o.lines.map((l) => -r[l.key])))) * 1.1, hi = Math.max(...d.map((r) => r.ret)) * 1.15;
  const X = (i) => m.l + ((i + 0.5) / n) * (W - m.l - m.r), Y = (v) => m.t + ((hi - v) / (hi - lo)) * (H - m.t - m.b), bw = Math.min(14, ((W - m.l - m.r) / n) * 0.6);
  for (const v of niceTicks(hi, 2, 0).concat(niceTicks(-lo, 4, 0).map((x) => -x))) {
    svgEl("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: v === 0 ? "axis" : "grid" }, svg);
    const t = svgEl("text", { x: m.l - 8, y: Y(v) + 4, class: "tick", "text-anchor": "end" }, svg); t.textContent = v + "%";
  }
  d.forEach((r, i) => {
    const y0 = Y(0), y1 = Y(r.ret);
    svgEl("rect", { x: X(i) - bw / 2, y: Math.min(y0, y1), width: bw, height: Math.max(1, Math.abs(y1 - y0)), rx: 2 }, svg, { fill: r.ret < 0 ? "var(--bar-neg)" : "var(--bar-neutral)" });
    if (i % 5 === 0) { const t = svgEl("text", { x: X(i), y: H - 10, class: "tick", "text-anchor": "middle" }, svg); t.textContent = r.d.slice(5).replace("-", "."); }
  });
  for (const l of o.lines) {
    let s = ""; d.forEach((r, i) => (s += (i ? "L" : "M") + X(i).toFixed(1) + "," + Y(-r[l.key]).toFixed(1)));
    svgEl("path", { d: s, fill: "none", "stroke-width": 2, "stroke-linejoin": "round" }, svg, { stroke: l.color });
  }
  d.forEach((r, i) => {
    if (o.lines.some((l) => r.ret < -r[l.key])) { const t = svgEl("text", { x: X(i), y: Y(r.ret) + 16, class: "breach", "text-anchor": "middle" }, svg); t.textContent = "✕"; }
  });
  if (o.mark) { const i = d.findIndex((r) => r.d === o.mark.d); const t = svgEl("text", { x: X(i) - bw, y: Y(d[i].ret) + 4, class: "marker-label", "text-anchor": "end" }, svg); t.textContent = o.mark.label; }
  const hit = svgEl("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent" }, svg);
  const cross = svgEl("line", { y1: m.t, y2: H - m.b, class: "cross", visibility: "hidden" }, svg);
  hit.addEventListener("pointermove", (evt) => {
    const p = svg.createSVGPoint(); p.x = evt.clientX; p.y = evt.clientY; const q = p.matrixTransform(svg.getScreenCTM().inverse());
    const i = Math.max(0, Math.min(n - 1, Math.floor(((q.x - m.l) / (W - m.l - m.r)) * n)));
    cross.setAttribute("x1", X(i)); cross.setAttribute("x2", X(i)); cross.setAttribute("visibility", "visible");
    const r = d[i];
    showTip(evt, r.d, [{ value: r.ret.toFixed(2) + "%", label: "수익률", color: "var(--bar-neutral)" },
      ...o.lines.map((l) => ({ value: "−" + r[l.key].toFixed(2) + "%" + (r.ret < -r[l.key] ? "  ✕ 초과" : ""), label: l.name, color: l.color }))]);
  });
  hit.addEventListener("pointerleave", () => { hideTip(); cross.setAttribute("visibility", "hidden"); });
}

// ---------- 표 (차트의 표 보기 쌍둥이로도 쓴다)
function table(container, cols, rows, o = {}) {
  const wrap = hEl("div", "table-wrap", container), t = hEl("table", o.cls || "", wrap), tr = hEl("tr", "", hEl("thead", "", t));
  for (const c of cols) { const th = hEl("th", c.num ? "num" : "", tr, c.name); if (c.title) th.title = c.title; }
  const tb = hEl("tbody", "", t);
  for (const r of rows) {
    const row = hEl("tr", r._cls || "", tb);
    for (const c of cols) {
      const td = hEl("td", c.num ? "num" : "", row);
      const v = typeof c.get === "function" ? c.get(r) : r[c.key];
      if (c.swatch && r.fam) { const s = hEl("span", "sw", td); s.style.background = FAMCOLOR[r.fam]; }
      td.appendChild(document.createTextNode(v === null || v === undefined ? "–" : v));
      if (c.cls) { const k = c.cls(r); if (k) td.classList.add(k); }
    }
  }
  return t;
}
function tableView(container, cols, rows, label = "표로 보기") {
  const det = hEl("details", "tv", container); hEl("summary", "", det, label);
  table(det, cols, rows);
}
