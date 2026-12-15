const SQM = 10.7639; // ft² per m²
const $ = (id) => document.getElementById(id);
const usd = (v) => "$" + Math.round(v).toLocaleString("en-US");
const short = (v) => v >= 1e6 ? "$" + (v / 1e6).toFixed(2) + "M" : "$" + Math.round(v / 1000) + "k";

let META, unit = "sqft", timelineChart, markers = {}, timer;

// ---------- unit handling (the API always works in ft²) ----------
const AREA_INPUTS = ["area", "lot", "bsmt"];
function toSqft(v) { return unit === "m2" ? v * SQM : v; }
function setUnit(next) {
  if (next === unit) return;
  const f = next === "m2" ? 1 / SQM : SQM;
  for (const id of AREA_INPUTS) {
    const el = $(id), v = +el.value;
    ["min", "max"].forEach((a) => (el[a] = Math.round(+el[a] * f)));
    el.step = next === "m2" ? 1 : id === "lot" ? 100 : 10;
    el.value = Math.round(v * f);
  }
  unit = next;
  document.querySelectorAll(".toggle button").forEach((b) => b.classList.toggle("on", b.dataset.unit === unit));
  document.querySelectorAll(".unit-l").forEach((s) => (s.textContent = unit === "m2" ? "m²" : "ft²"));
  updateLabels(); schedule();
}

function updateLabels() {
  $("o-area").textContent = (+$("area").value).toLocaleString() + (unit === "m2" ? " m²" : " ft²");
  $("o-qual").textContent = `${$("qual").value}/10 · ${META.quality_labels[$("qual").value - 1]}`;
  $("o-kit").textContent = META.kitchen_labels[$("kit").value - 1];
  $("o-year").textContent = $("year").value;
}

function payload() {
  return {
    Gr_Liv_Area: Math.round(toSqft(+$("area").value)),
    Lot_Area: Math.round(toSqft(+$("lot").value)),
    Total_Bsmt_SF: Math.round(toSqft(+$("bsmt").value)),
    Year_Built: +$("built").value,
    Year_Remod_Add: $("remod").value ? +$("remod").value : null,
    Overall_Qual: +$("qual").value, Kitchen_Qual: +$("kit").value,
    Full_Bath: +$("fbath").value, Half_Bath: +$("hbath").value,
    Bedroom_AbvGr: +$("beds").value, Garage_Cars: +$("garage").value, Fireplaces: +$("fire").value,
    Central_Air: $("air").checked, Neighborhood: $("nb").value, Bldg_Type: $("bldg").value,
    target_year: +$("year").value,
  };
}

function schedule() { clearTimeout(timer); $("price").classList.add("loading"); timer = setTimeout(predict, 180); }

async function predict() {
  const res = await fetch("/api/predict", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload()) });
  const d = await res.json();
  $("price").classList.remove("loading");
  const warn = $("warn");
  if (!res.ok) { $("price").textContent = "—"; $("range").textContent = ""; warn.hidden = false; warn.textContent = d.error; return; }

  const yr = d.target_year;
  $("price-label").textContent = `Estimated value in ${yr}`;
  $("price").textContent = usd(d.price);
  $("range").textContent = `Likely range ${usd(d.low)} – ${usd(d.high)}`;
  const per = unit === "m2" ? `${usd(d.price_per_sqft * SQM)} / m²` : `${usd(d.price_per_sqft)} / ft²`;
  $("ppsf").textContent = per;
  const badge = $("badge");
  badge.textContent = d.projected ? "Projection" : "Based on index data";
  badge.className = "chip" + (d.projected ? " proj" : "");
  warn.hidden = !d.built_after_target;
  warn.textContent = d.built_after_target ? `Heads up: this house is built after ${yr} — this is what the same house would have been worth then.` : "";
  drawTimeline(d.timeline, yr);
}

// ---------- charts ----------
Chart.defaults.font.family = "Inter, system-ui, sans-serif";
Chart.defaults.color = "#52525b";

function drawTimeline(points, selected) {
  const labels = points.map((p) => p.year);
  const lastReal = META.last_data_year;
  const real = points.map((p) => (p.year <= lastReal ? p.price : null));
  const proj = points.map((p) => (p.year >= lastReal ? p.price : null));
  const sel = points.map((p) => (p.year === selected ? p.price : null));
  const data = { labels, datasets: [
    { data: real, borderColor: "#2563eb", backgroundColor: "rgba(37,99,235,.12)", fill: true, tension: .3, pointRadius: 0, borderWidth: 2.5 },
    { data: proj, borderColor: "#ea580c", borderDash: [6, 4], tension: .3, pointRadius: 0, borderWidth: 2.5 },
    { data: sel, borderColor: "#18181b", backgroundColor: "#fff", pointRadius: 6, pointBorderWidth: 3, showLine: false },
  ] };
  if (timelineChart) { timelineChart.data = data; timelineChart.update("none"); return; }
  timelineChart = new Chart($("timeline"), {
    type: "line", data,
    options: {
      maintainAspectRatio: false, animation: false, interaction: { mode: "index", intersect: false },
      plugins: { legend: { display: false }, tooltip: { filter: (i) => i.datasetIndex < 2 && i.raw != null,
        callbacks: { label: (c) => usd(c.raw) + (c.datasetIndex === 1 ? " (projected)" : "") } } },
      scales: { x: { grid: { display: false }, ticks: { maxTicksLimit: 8 } },
                y: { grid: { color: "#f4f4f5" }, ticks: { callback: short } } },
      onClick: (_, els) => { if (els[0]) { $("year").value = labels[els[0].index]; updateLabels(); schedule(); } },
    },
  });
}

function drawModelCharts() {
  // table
  const rows = Object.entries(META.cv_results).sort((a, b) => b[1].r2 - a[1].r2);
  $("cv-table").innerHTML = "<tr><th>Model</th><th>R²</th><th>MAE</th><th>% err</th></tr>" +
    rows.map(([n, r]) => `<tr class="${n === META.best_model ? "best" : ""}"><td>${n}</td><td>${r.r2.toFixed(3)}</td><td>${short(r.mae)}</td><td>${r.mape}%</td></tr>`).join("");

  // scatter
  const pts = META.scatter.map(([x, y]) => ({ x, y }));
  const max = Math.max(...META.scatter.flat());
  new Chart($("scatter"), {
    type: "scatter",
    data: { datasets: [
      { data: pts, backgroundColor: "rgba(37,99,235,.4)", pointRadius: 2.5 },
      { type: "line", data: [{ x: 0, y: 0 }, { x: max, y: max }], borderColor: "#ea580c", borderWidth: 2, pointRadius: 0 },
    ] },
    options: { plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => `actual ${short(c.raw.x)} · predicted ${short(c.raw.y)}` } } },
      scales: { x: { title: { display: true, text: "Actual (2010 $)" }, ticks: { callback: short }, grid: { color: "#f4f4f5" } },
                y: { title: { display: true, text: "Predicted" }, ticks: { callback: short }, grid: { color: "#f4f4f5" } } } },
  });

  // importance
  const NAMES = { Gr_Liv_Area: "Living area", Overall_Qual: "Overall quality", Year_Built: "Year built", Total_Bsmt_SF: "Basement area",
    Neighborhood: "Neighborhood", Lot_Area: "Lot size", Garage_Cars: "Garage", Year_Remod_Add: "Remodel year", Kitchen_Qual: "Kitchen quality",
    Fireplaces: "Fireplaces", Full_Bath: "Full baths", Bldg_Type: "Building type", Central_Air: "Central air", Half_Bath: "Half baths", Bedroom_AbvGr: "Bedrooms" };
  // bars are coloured by what kind of feature they are
  const GROUPS = {
    Size: ["#2563eb", ["Gr_Liv_Area", "Total_Bsmt_SF", "Lot_Area"]],
    Quality: ["#ea580c", ["Overall_Qual", "Kitchen_Qual"]],
    Age: ["#0d9488", ["Year_Built", "Year_Remod_Add"]],
    Location: ["#ca8a04", ["Neighborhood"]],
    Features: ["#9333ea", ["Garage_Cars", "Fireplaces", "Full_Bath", "Half_Bath", "Bedroom_AbvGr", "Bldg_Type", "Central_Air"]],
  };
  const groupColor = (f) => Object.values(GROUPS).find(([, list]) => list.includes(f))[0];
  const top = META.importance.slice(0, 10);
  $("importance-key").innerHTML = Object.entries(GROUPS).filter(([, [, list]]) => top.some((t) => list.includes(t.feature)))
    .map(([name, [color]]) => `<span><i style="background:${color}"></i>${name}</span>`).join("");
  new Chart($("importance"), {
    type: "bar",
    data: { labels: top.map((t) => NAMES[t.feature] || t.feature), datasets: [{ data: top.map((t) => t.importance), backgroundColor: top.map((t) => groupColor(t.feature)), borderRadius: 4 }] },
    options: { indexAxis: "y", plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => "importance " + c.raw.toFixed(3) } } },
      scales: { x: { grid: { color: "#f4f4f5" }, title: { display: true, text: "Permutation importance" } }, y: { grid: { display: false }, ticks: { autoSkip: false, font: { size: 11 } } } } },
  });
}

// ---------- neighborhoods ----------
function priceColor(p, lo, hi) {
  const t = (p - lo) / (hi - lo);
  const x = [212, 212, 216], y = [24, 24, 27], s = t; // zinc-300 (cheaper) to zinc-900 (pricier)
  return `rgb(${x.map((v, i) => Math.round(v + (y[i] - v) * s)).join(",")})`;
}

function selectNb(id, fly) {
  $("nb").value = id;
  document.querySelectorAll(".nb-list li").forEach((li) => li.classList.toggle("on", li.dataset.id === id));
  Object.entries(markers).forEach(([k, m]) => m.setStyle({ weight: k === id ? 4 : 1, color: k === id ? "#18181b" : "#fff" }));
  if (fly && markers[id]) markers[id].openPopup();
  schedule();
}

function buildMap() {
  const nbs = META.neighborhoods;
  const prices = nbs.map((n) => n.median_price), lo = Math.min(...prices), hi = Math.max(...prices);
  const map = L.map("leaflet", { scrollWheelZoom: false });
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap contributors", maxZoom: 18 }).addTo(map);
  const bounds = [];
  for (const n of nbs) {
    const m = L.circleMarker([n.lat, n.lon], { radius: 6 + Math.sqrt(n.count) * 0.9, fillColor: priceColor(n.median_price, lo, hi),
      fillOpacity: .85, color: "#fff", weight: 1 }).addTo(map)
      .bindPopup(`<b>${n.name}</b><br>Median ${usd(n.median_price)} (${META.last_data_year} $)<br>${n.count} sales · typical ${n.median_area.toLocaleString()} ft²`);
    m.on("click", () => selectNb(n.id));
    markers[n.id] = m; bounds.push([n.lat, n.lon]);
  }
  map.fitBounds(bounds, { padding: [30, 30] });

  $("nb-list").innerHTML = nbs.map((n) => `<li data-id="${n.id}"><span class="n">${n.name}</span><span class="p">${short(n.median_price)}</span>
    <span class="bar" style="width:${(n.median_price / hi) * 100}%"></span></li>`).join("");
  document.querySelectorAll(".nb-list li").forEach((li) => li.addEventListener("click", () => selectNb(li.dataset.id, true)));
}

// ---------- init ----------
async function init() {
  META = await (await fetch("/api/meta")).json();
  $("n-samples").textContent = META.n_samples.toLocaleString();
  const [ymin, ymax] = META.year_range;
  ["yr-min", "t-min"].forEach((i) => ($(i).textContent = ymin));
  ["yr-max", "t-max"].forEach((i) => ($(i).textContent = ymax));
  $("last-yr").textContent = META.last_data_year;
  $("growth").textContent = META.growth_rate + "%";
  Object.assign($("year"), { min: ymin, max: ymax, value: META.last_data_year });
  // place the "today" tick
  const tick = document.querySelector(".tick-now");
  tick.style.left = ((META.last_data_year - ymin) / (ymax - ymin) * 100) + "%";

  const byName = [...META.neighborhoods].sort((a, b) => a.name.localeCompare(b.name));
  $("nb").innerHTML = byName.map((n) => `<option value="${n.id}">${n.name}</option>`).join("");
  $("nb").value = "College_Creek";
  $("bldg").innerHTML = Object.entries(META.bldg_types).map(([k, v]) => `<option value="${k}">${v}</option>`).join("");
  $("bldg").value = "OneFam";

  document.querySelectorAll(".toggle button").forEach((b) => b.addEventListener("click", () => setUnit(b.dataset.unit)));
  $("form").addEventListener("input", (e) => { updateLabels(); if (e.target.id === "nb") selectNb(e.target.value); else schedule(); });
  $("year").addEventListener("input", () => { updateLabels(); schedule(); });

  updateLabels();
  buildMap();
  drawModelCharts();
  selectNb($("nb").value);
}
init();
