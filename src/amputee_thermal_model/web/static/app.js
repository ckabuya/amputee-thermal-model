"use strict";
// Dataset generation page (roadmap 3.6). Builds a spec from the form, posts it
// to /api/generate, follows the job and previews the result.

const $ = (sel) => document.querySelector(sel);
const el = (tag, attrs = {}, text) => {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text !== undefined) node.textContent = text;
  return node;
};
const SVG_NS = "http://www.w3.org/2000/svg";
const svgEl = (tag, attrs = {}) => {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
};

const LIMB_LABELS = {
  length_mean_m: "Residual limb length",
  r_muscle_out_mean_m: "Muscle radius",
  skin_thickness_mean_m: "Skin thickness",
  socket_thickness_mean_m: "Socket wall thickness",
};
const PRESET_LABELS = {
  r_muscle_out: "Muscle radius",
  fat_thickness: "Fat thickness",
  skin_thickness: "Skin thickness",
  perfusion_scale: "Resting perfusion scale",
  q_basal_skin_vol: "Dermis heat generation, W/m³",
  arterial_cold_coeff: "Arterial cold response",
  arterial_cold_tau_s: "Arterial cold time constant, s",
  hyperemia_factor: "Exercise hyperaemia factor",
};
const SERIES = [
  { key: "interface", label: "Interface", color: "var(--series-1)" },
  { key: "skin", label: "Skin", color: "var(--series-2)" },
  { key: "liner", label: "Liner", color: "var(--series-3)" },
];
const STANDARD_PHASES = [10, 10, 15];

let meta = null;
let jobId = null;
let preview = null;

function tag(status, source) {
  const t = el("span", { class: `tag ${status}` }, status);
  if (source) t.title = source;
  return t;
}

function plural(n, one, many = `${one}s`) {
  return `${n} ${n === 1 ? one : many}`;
}

function numbersFrom(text) {
  return text
    .split(",")
    .map((s) => s.trim())
    .filter((s) => s.length)
    .map(Number);
}

// --- form ----------------------------------------------------------------------

function fillForm() {
  const f = $("#spec-form");
  const d = meta.defaults;
  $("#version").textContent = meta.version;
  const doi = meta.doi_version || meta.doi_concept;
  const a = el("a", { href: `https://doi.org/${doi}` }, `doi:${doi}`);
  $("#doi").replaceChildren(a);
  $("#statement").textContent = meta.statement;

  f.n_per_condition.value = d.n_per_condition;
  f.n_per_condition.max = meta.caps.n_per_condition;
  f.seed.value = d.seed;
  f.ambient_temps.value = d.ambient_temps.join(", ");
  f.humidities.value = d.humidities.map((h) => Math.round(h * 100)).join(", ");
  f.activity.value = d.activity;
  f.t_eval_points.value = d.t_eval_points;
  [f.rest1.value, f.walk.value, f.rest2.value] = STANDARD_PHASES;
  for (const k of ["white_sd", "offset_sd", "drift_sd_c_per_h", "resolution"]) f[k].value = d.sensor[k];

  const conds = $("#conditions");
  for (const [name, text] of Object.entries(meta.conditions)) {
    const label = el("label", { title: text });
    const box = el("input", { type: "checkbox", name: "condition", value: name });
    box.checked = d.conditions.includes(name);
    label.append(box, ` ${name.replaceAll("_", " ")}`);
    conds.append(label);
  }

  const liners = $("#liners");
  for (const [name, spec] of Object.entries(meta.liners)) {
    const label = el("label", {
      title: `k ${spec.k} W/m·K, ${(spec.thickness_m * 1000).toFixed(1)} mm`,
    });
    const box = el("input", { type: "checkbox", name: "liner", value: name });
    box.checked = true;
    label.append(box, ` ${name.replaceAll("_", " ")}`);
    liners.append(label);
  }

  for (const [key, p] of Object.entries(meta.population)) {
    const target = key === "socket_thickness_mean_m" ? $("#socket") : $("#limb");
    const label = el("label");
    const head = el("span", {}, `${LIMB_LABELS[key]}, mm`);
    head.append(tag(p.status, p.source || "no source in the ledger"));
    const input = el("input", {
      type: "number", name: key, step: "any",
      min: +(p.minimum * 1000).toFixed(3), max: +(p.maximum * 1000).toFixed(3),
    });
    input.value = +(p.default * 1000).toFixed(3);
    input.dataset.default = input.value;
    const range = el(
      "small", {},
      `ledger range ${+(p.minimum * 1000).toFixed(2)}–${+(p.maximum * 1000).toFixed(2)} mm, ` +
        `SD ${+(p.sd * 1000).toFixed(2)} mm`,
    );
    if (p.fixed_by_sourced) range.dataset.sourcedNote = "fixed by the sourced preset";
    label.append(head, input, range);
    target.append(label);
  }

  const tbody = $("#preset tbody");
  for (const [name, p] of Object.entries(meta.sourced_preset)) {
    const tr = el("tr");
    tr.append(
      el("td", {}, PRESET_LABELS[name] || name),
      el("td", { class: "num" }, p.value === null ? "Sherk/Gulati" : String(p.value)),
    );
    const st = el("td");
    st.append(tag(p.status));
    tr.append(st, el("td", {}, p.source));
    tbody.append(tr);
  }

  f.addEventListener("input", refresh);
  f.addEventListener("change", refresh);
  refresh();
}

function refresh() {
  const f = $("#spec-form");
  const sourced = f.basis.value === "sourced";
  $("#preset").hidden = !sourced;
  for (const [key, p] of Object.entries(meta.population)) {
    if (!p.fixed_by_sourced) continue;
    f[key].disabled = sourced;
    const note = f[key].nextElementSibling;
    note.textContent = sourced
      ? note.dataset.sourcedNote
      : `ledger range ${+(p.minimum * 1000).toFixed(2)}–${+(p.maximum * 1000).toFixed(2)} mm, ` +
        `SD ${+(p.sd * 1000).toFixed(2)} mm`;
  }
  $("#phases").hidden = f.activity.value !== "rest_walk_rest";
  $("#sensor-custom").hidden = f.sensor_mode.value !== "custom";

  const err = $("#form-error");
  try {
    const spec = buildSpec();
    const subjects = spec.n_per_condition * spec.conditions.length;
    const runs = subjects * spec.ambient_temps.length * spec.humidities.length;
    const minutes = spec.activity_minutes ? spec.activity_minutes.reduce((a, b) => a + b, 0) : 35;
    $("#size").textContent =
      `${subjects} subjects × ${plural(spec.ambient_temps.length, "temperature")} × ` +
      `${plural(spec.humidities.length, "humidity", "humidities")} = ${runs} runs of ${minutes} min ` +
      `(limits: ${meta.caps.total_subjects} subjects, ${meta.caps.total_runs} runs, ` +
      `${meta.caps.session_min} min).`;
    const over =
      spec.n_per_condition > meta.caps.n_per_condition ||
      subjects > meta.caps.total_subjects ||
      runs > meta.caps.total_runs ||
      minutes > meta.caps.session_min;
    err.hidden = !over;
    err.textContent = over ? "This dataset is larger than the limits above." : "";
    $("#go").disabled = over;
  } catch (e) {
    err.hidden = false;
    err.textContent = e.message;
    $("#go").disabled = true;
  }
}

function buildSpec() {
  const f = $("#spec-form");
  const spec = {
    basis: f.basis.value,
    n_per_condition: Number(f.n_per_condition.value),
    seed: Number(f.seed.value),
    conditions: [...f.querySelectorAll("input[name=condition]:checked")].map((b) => b.value),
    ambient_temps: numbersFrom(f.ambient_temps.value),
    humidities: numbersFrom(f.humidities.value).map((h) => h / 100),
    activity: f.activity.value,
    t_eval_points: Number(f.t_eval_points.value),
  };
  if (!Number.isInteger(spec.n_per_condition) || spec.n_per_condition < 1)
    throw new Error("Subjects per condition must be a whole number of at least 1.");
  if (!Number.isInteger(spec.seed) || spec.seed < 0) throw new Error("The seed must be a whole number ≥ 0.");
  if (!spec.conditions.length) throw new Error("Choose at least one condition.");
  const temps = spec.ambient_temps;
  if (!temps.length || temps.length > 10 || temps.some((t) => !Number.isFinite(t) || t < -20 || t > 50))
    throw new Error("Give 1 to 10 air temperatures between −20 and 50 °C.");
  const rh = spec.humidities;
  if (!rh.length || rh.length > 10 || rh.some((h) => !Number.isFinite(h) || h < 0 || h > 1))
    throw new Error("Give 1 to 10 humidities between 0 and 100 %.");
  if (!Number.isInteger(spec.t_eval_points) || spec.t_eval_points < 50 || spec.t_eval_points > 500)
    throw new Error("Time points must be a whole number from 50 to 500.");

  const liners = [...f.querySelectorAll("input[name=liner]:checked")].map((b) => b.value);
  if (!liners.length) throw new Error("Choose at least one liner.");
  if (liners.length < Object.keys(meta.liners).length) spec.liners = liners;

  for (const [key, p] of Object.entries(meta.population)) {
    const input = f[key];
    if (input.disabled || input.value === input.dataset.default) continue;
    const mm = Number(input.value);
    if (!Number.isFinite(mm) || mm < p.minimum * 1000 - 1e-9 || mm > p.maximum * 1000 + 1e-9)
      throw new Error(`${LIMB_LABELS[key]} must be within the ledger range.`);
    spec[key] = +(mm / 1000).toPrecision(12);
  }

  if (spec.activity === "rest_walk_rest") {
    const phases = [f.rest1.value, f.walk.value, f.rest2.value].map(Number);
    if (phases.some((m) => !Number.isFinite(m) || m <= 0 || m > 60))
      throw new Error("Each phase must last more than 0 and at most 60 min.");
    if (phases.some((m, i) => m !== STANDARD_PHASES[i])) spec.activity_minutes = phases;
  }

  const mode = f.sensor_mode.value;
  if (mode === "ideal") spec.sensor = { ideal: true };
  if (mode === "custom") {
    spec.sensor = {};
    for (const k of ["white_sd", "offset_sd", "drift_sd_c_per_h", "resolution"]) {
      const v = Number(f[k].value);
      if (!Number.isFinite(v) || v < 0) throw new Error("Sensor error terms must be ≥ 0.");
      spec.sensor[k] = v;
    }
  }
  return spec;
}

function saveSpec() {
  let spec;
  try {
    spec = buildSpec();
  } catch (e) {
    return;
  }
  const blob = new Blob([JSON.stringify(spec, null, 2) + "\n"], { type: "application/json" });
  const a = el("a", { href: URL.createObjectURL(blob), download: "spec.json" });
  document.body.append(a);
  a.click();
  a.remove();
}

// --- job -------------------------------------------------------------------------

// --- ready-made datasets ----------------------------------------------------------

async function loadCatalog() {
  const r = await fetch("/api/catalog");
  const cat = await r.json();
  const list = $("#catalog-list");
  list.replaceChildren();
  for (const d of cat.datasets) {
    const card = el("div", { class: "card" });
    card.append(
      el("h3", {}, d.title),
      el("p", {}, d.description),
      el("p", { class: "caveat" }, `Caveat: ${d.caveat}`),
      el("p", { class: "meta" },
        `${d.subjects} subjects, ${d.runs} runs, seed ${d.spec.seed} · ` +
          (d.cached ? `ready (v${cat.version})` : "built on first use")),
    );
    const open = el("button", { type: "button" }, "Open");
    open.addEventListener("click", () => openCatalog(d.name, open));
    card.append(open);
    list.append(card);
  }
}

async function openCatalog(name, button) {
  button.disabled = true;
  const r = await fetch(`/api/catalog/${encodeURIComponent(name)}`, { method: "POST" });
  const body = await r.json();
  button.disabled = false;
  if (!r.ok) {
    alert(body.error || `Request failed (${r.status})`);
    return;
  }
  startJob(body.job_id);
}

function startJob(id) {
  jobId = id;
  $("#job").hidden = false;
  $("#downloads").hidden = true;
  $("#preview").hidden = true;
  $("#bar").style.width = "0%";
  $("#job-status").textContent = "Running…";
  $("#job").scrollIntoView({ behavior: "smooth" });
  poll();
}

async function submit(event) {
  event.preventDefault();
  let spec;
  try {
    spec = buildSpec();
  } catch (e) {
    return;
  }
  $("#go").disabled = true;
  const err = $("#form-error");
  const r = await fetch("/api/generate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(spec),
  });
  const body = await r.json();
  if (!r.ok) {
    err.hidden = false;
    err.textContent = body.error || `Request failed (${r.status})`;
    $("#go").disabled = false;
    return;
  }
  startJob(body.job_id);
}

async function poll() {
  const r = await fetch(`/api/jobs/${jobId}`);
  const job = await r.json();
  $("#bar").style.width = `${job.progress || 0}%`;
  if (job.status === "running") {
    $("#job-status").textContent = `Running… ${job.progress || 0} %`;
    setTimeout(poll, 500);
    return;
  }
  $("#go").disabled = false;
  if (job.status === "failed") {
    $("#job-status").textContent = `Failed: ${job.error}`;
    return;
  }
  const res = job.result;
  $("#job-status").textContent =
    (res.catalog ? `${res.catalog.title}: ` : "") +
    `${res.n_subjects} subjects, ${res.n_runs} runs, ${res.basis} basis, seed ${res.seed}.`;
  if (res.catalog) loadCatalog();
  for (const kind of ["bundle", "features", "timeseries", "subjects", "metadata"])
    $(`#dl-${kind}`).href = `/api/download/${jobId}/${kind}`;
  $("#downloads").hidden = false;
  await loadPreview(0, true);
  await loadSummary();
  $("#preview").hidden = false;
}

// --- preview -------------------------------------------------------------------

async function loadPreview(index, fillRuns) {
  const r = await fetch(`/api/jobs/${jobId}/preview?run=${index}`);
  preview = await r.json();
  if (fillRuns) {
    const sel = $("#run");
    sel.replaceChildren();
    for (const run of preview.runs) {
      sel.append(
        el(
          "option", { value: run.index },
          `${run.subject_id} · ${run.condition.replaceAll("_", " ")} · ` +
            `${run.t_ambient_c} °C · ${Math.round(run.rh * 100)} % · ${run.liner_type.replaceAll("_", " ")}`,
        ),
      );
    }
  }
  const run = preview.run;
  $("#chart-title").textContent =
    `${run.subject_id} (${run.condition.replaceAll("_", " ")}), ${run.t_ambient_c} °C, ` +
    `${Math.round(run.rh * 100)} % humidity: temperature over time`;
  drawChart();
  if (!$("#series-table").hidden) drawTable();
}

function niceTicks(lo, hi, target) {
  const raw = (hi - lo) / target;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw);
  const ticks = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) ticks.push(+v.toFixed(6));
  return { ticks, step };
}

function drawChart() {
  const svg = $("#chart");
  svg.replaceChildren();
  const legend = $("#legend");
  legend.replaceChildren();
  const series = SERIES.filter((s) => preview.series[s.key]);
  for (const s of series) {
    const item = el("span");
    const swatch = el("i");
    swatch.style.background = s.color;
    item.append(swatch, s.label);
    legend.append(item);
  }

  const W = svg.clientWidth || 800;
  const H = svg.clientHeight || 340;
  const m = { l: 44, r: 92, t: 12, b: 34 };
  const t = preview.time_min;
  const all = series.flatMap((s) => preview.series[s.key]).filter((v) => v !== null);
  let lo = Math.min(...all);
  let hi = Math.max(...all);
  const pad = Math.max((hi - lo) * 0.08, 0.2);
  lo -= pad;
  hi += pad;
  const yt = niceTicks(lo, hi, 5);
  lo = Math.min(lo, yt.ticks[0]);
  hi = Math.max(hi, yt.ticks[yt.ticks.length - 1]);
  const t0 = t[0];
  const t1 = t[t.length - 1];
  const x = (v) => m.l + ((v - t0) / (t1 - t0)) * (W - m.l - m.r);
  const y = (v) => H - m.b - ((v - lo) / (hi - lo)) * (H - m.t - m.b);
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);

  // Walking phases.
  const act = preview.activity;
  let start = null;
  for (let i = 0; i <= act.length; i++) {
    const on = i < act.length && act[i] > 0;
    if (on && start === null) start = i;
    if (!on && start !== null) {
      const xa = x(t[start]);
      const xb = x(t[Math.min(i, act.length - 1)]);
      svg.append(svgEl("rect", { class: "band", x: xa, y: m.t, width: Math.max(xb - xa, 1), height: H - m.t - m.b }));
      const lbl = svgEl("text", { x: xa + 4, y: m.t + 12 });
      lbl.textContent = "walking";
      svg.append(lbl);
      start = null;
    }
  }

  for (const v of yt.ticks) {
    svg.append(svgEl("line", { class: "grid", x1: m.l, x2: W - m.r, y1: y(v), y2: y(v) }));
    const lbl = svgEl("text", { x: m.l - 6, y: y(v) + 4, "text-anchor": "end" });
    lbl.textContent = v.toFixed(yt.step < 1 ? 1 : 0);
    svg.append(lbl);
  }
  const xt = niceTicks(t0, t1, 7);
  for (const v of xt.ticks) {
    const lbl = svgEl("text", { x: x(v), y: H - m.b + 16, "text-anchor": "middle" });
    lbl.textContent = v;
    svg.append(lbl);
  }
  const xl = svgEl("text", { x: (m.l + W - m.r) / 2, y: H - 4, "text-anchor": "middle" });
  xl.textContent = "time, min";
  svg.append(xl);
  const yl = svgEl("text", { x: 4, y: m.t + 2, "dominant-baseline": "hanging" });
  yl.textContent = "°C";
  svg.append(yl);

  const ends = [];
  for (const s of series) {
    const v = preview.series[s.key];
    let d = "";
    v.forEach((val, i) => {
      if (val === null) return;
      d += `${d ? "L" : "M"}${x(t[i]).toFixed(1)},${y(val).toFixed(1)}`;
    });
    const path = svgEl("path", { d, fill: "none", "stroke-width": 2, "stroke-linejoin": "round" });
    path.style.stroke = s.color;
    svg.append(path);
    ends.push({ s, yv: y(v[v.length - 1]), val: v[v.length - 1] });
  }
  // Direct labels at the line ends, pushed apart so they do not collide.
  ends.sort((a, b) => a.yv - b.yv);
  for (let i = 1; i < ends.length; i++) ends[i].yv = Math.max(ends[i].yv, ends[i - 1].yv + 14);
  for (const e of ends) {
    const lbl = svgEl("text", { class: "label", x: W - m.r + 6, y: e.yv + 4 });
    lbl.textContent = `${e.s.label} ${e.val.toFixed(1)}`;
    svg.append(lbl);
  }

  // Hover layer: crosshair, ringed dots and a tooltip with every series.
  const cross = svgEl("line", { class: "crosshair", y1: m.t, y2: H - m.b, visibility: "hidden" });
  svg.append(cross);
  const dots = series.map((s) => {
    const c = svgEl("circle", { r: 4, "stroke-width": 2, visibility: "hidden" });
    c.style.fill = s.color;
    c.style.stroke = "var(--surface-1)";
    svg.append(c);
    return c;
  });
  const hit = svgEl("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent" });
  svg.append(hit);
  const tip = $("#tooltip");
  hit.addEventListener("pointermove", (ev) => {
    const box = svg.getBoundingClientRect();
    const px = ((ev.clientX - box.left) / box.width) * W;
    const tv = t0 + ((px - m.l) / (W - m.l - m.r)) * (t1 - t0);
    let i = 0;
    for (let k = 1; k < t.length; k++) if (Math.abs(t[k] - tv) < Math.abs(t[i] - tv)) i = k;
    const xi = x(t[i]);
    cross.setAttribute("x1", xi);
    cross.setAttribute("x2", xi);
    cross.setAttribute("visibility", "visible");
    tip.replaceChildren(el("div", {}, `${t[i].toFixed(1)} min${act[i] > 0 ? " · walking" : ""}`));
    series.forEach((s, k) => {
      const val = preview.series[s.key][i];
      dots[k].setAttribute("cx", xi);
      dots[k].setAttribute("cy", y(val));
      dots[k].setAttribute("visibility", "visible");
      const row = el("div");
      const sw = el("i");
      sw.style.background = s.color;
      row.append(sw, `${s.label} ${val.toFixed(2)} °C`);
      tip.append(row);
    });
    tip.hidden = false;
    const scale = box.width / W;
    const left = xi * scale + 12;
    tip.style.left = `${Math.min(left, box.width - tip.offsetWidth - 4)}px`;
    tip.style.top = `${m.t * scale}px`;
  });
  hit.addEventListener("pointerleave", () => {
    cross.setAttribute("visibility", "hidden");
    dots.forEach((d) => d.setAttribute("visibility", "hidden"));
    tip.hidden = true;
  });
}

function drawTable() {
  const series = SERIES.filter((s) => preview.series[s.key]);
  const table = el("table", { class: "small" });
  const head = el("tr");
  head.append(el("th", { class: "num" }, "time, min"), el("th", {}, "activity"));
  for (const s of series) head.append(el("th", { class: "num" }, `${s.label}, °C`));
  table.append(el("thead"));
  table.tHead.append(head);
  const body = el("tbody");
  preview.time_min.forEach((tv, i) => {
    const tr = el("tr");
    tr.append(el("td", { class: "num" }, tv.toFixed(2)), el("td", {}, preview.activity[i] > 0 ? "walk" : "rest"));
    for (const s of series) tr.append(el("td", { class: "num" }, preview.series[s.key][i].toFixed(3)));
    body.append(tr);
  });
  table.append(body);
  $("#series-table").replaceChildren(table);
}

async function loadSummary() {
  const r = await fetch(`/api/jobs/${jobId}/summary`);
  const sum = await r.json();
  const table = el("table");
  const head = el("tr");
  head.append(el("th", {}, "Feature"));
  for (const c of sum.conditions) head.append(el("th", { class: "num" }, c.replaceAll("_", " ")));
  table.append(el("thead"));
  table.tHead.append(head);
  const body = el("tbody");
  for (const f of sum.features) {
    const tr = el("tr");
    const name = el("td", { title: f.feature }, `${f.label}, ${f.unit}`);
    tr.append(name);
    for (const c of sum.conditions) {
      const v = f.by_condition[c];
      const digits = f.unit === "°C/min" ? 3 : 2;
      tr.append(
        el("td", { class: "num" },
          v && v.mean !== null ? `${v.mean.toFixed(digits)} ± ${v.sd.toFixed(digits)} (${v.n})` : "–"),
      );
    }
    body.append(tr);
  }
  table.append(body);
  $("#summary").replaceChildren(table);
}

// --- start ---------------------------------------------------------------------

$("#spec-form").addEventListener("submit", submit);
$("#save-spec").addEventListener("click", saveSpec);
$("#run").addEventListener("change", (e) => loadPreview(Number(e.target.value), false));
$("#toggle-table").addEventListener("click", (e) => {
  const box = $("#series-table");
  box.hidden = !box.hidden;
  e.target.setAttribute("aria-expanded", String(!box.hidden));
  e.target.textContent = box.hidden ? "Show table" : "Hide table";
  if (!box.hidden) drawTable();
});
window.addEventListener("resize", () => preview && drawChart());

fetch("/api/form")
  .then((r) => r.json())
  .then((m) => {
    meta = m;
    fillForm();
  });
loadCatalog();
