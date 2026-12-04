import "./style.css";
import { channelChart, compositionChart, weeklyTable, yearsChart } from "./charts";
import { loadData, TOTAL, ZONES, type Data, type District, type Indicators } from "./data";
import { fmtDate, getLang, locale, nf, pct, setLang, t, type Lang } from "./i18n";
import { renderMap, type Metric } from "./map";

interface State { zone: string; metric: Metric; selected: string; sort: [string, 1 | -1]; q: string; showAll: boolean }

const params = new URLSearchParams(location.hash.slice(1));
const state: State = {
  zone: params.get("zone") ?? TOTAL,
  metric: (params.get("m") as Metric) ?? "incidencia",
  selected: params.get("d") ?? params.get("zone") ?? TOTAL,
  sort: ["casos", -1], q: "", showAll: false,
};
let data: Data;
const $ = <T extends HTMLElement>(sel: string) => document.querySelector(sel) as T;

function syncHash() {
  const p = new URLSearchParams();
  if (state.zone !== TOTAL) p.set("zone", state.zone);
  if (state.metric !== "incidencia") p.set("m", state.metric);
  if (state.selected !== state.zone) p.set("d", state.selected);
  history.replaceState(null, "", p.toString() ? `#${p}` : location.pathname);
}

const areaLabel = (k: string) => (k === TOTAL ? t("all") : k);
const summary = (k: string) => data.zones.find((z) => z.key === k)!;
const district = (ub: string) => data.districts.find((d) => d.ubigeo === ub);
const inArea = () => data.districts.filter((d) => state.zone === TOTAL || d.zone === state.zone);

function delta(x: number | null) {
  if (x === null || !isFinite(x)) return `<span class="delta">—</span>`;
  return `<span class="delta ${x > 0 ? "up" : "down"}">${x > 0 ? "▲" : "▼"} ${pct(x)}</span>`;
}

function seg<T extends string>(items: [T, string][], cur: T, on: (v: T) => void) {
  const div = document.createElement("div");
  div.className = "seg";
  for (const [v, label] of items) {
    const b = document.createElement("button");
    b.textContent = label;
    b.setAttribute("aria-pressed", String(v === cur));
    b.onclick = () => on(v);
    div.append(b);
  }
  return div;
}

function renderHeader() {
  const m = data.meta;
  $("#title").textContent = t("title");
  $("#subtitle").textContent = t("subtitle");
  $("#asof").innerHTML = `${t("dataTo")} <strong>${fmtDate(m.cutoff)} (${t("week")} ${m.week}-${m.year})</strong><br>
    ${m.sala_updated ? `${t("updated")} ${fmtDate(m.sala_updated)}` : ""}`;
  const langSeg = seg<Lang>([["es", "ES"], ["en", "EN"]], getLang(), (l) => { setLang(l); renderAll(); });
  $("#asof").append(document.createElement("br"), langSeg);
  document.title = t("title");
}

function renderFilters() {
  const f = $("#filters");
  f.replaceChildren();
  const zl = document.createElement("span"); zl.innerHTML = `<label>${t("zone")}</label>`;
  zl.append(seg([[TOTAL, t("all")], ...ZONES.map((z) => [z, z] as [string, string])], state.zone, (z) => {
    state.zone = z; state.selected = z; state.showAll = false; renderAll();
  }));
  const ml = document.createElement("span"); ml.innerHTML = `<label>${t("metric")}</label>`;
  ml.append(seg<Metric>([["incidencia", t("m_incidencia")], ["incidencia_last4", t("m_incidencia_last4")],
    ["casos", t("m_casos")]], state.metric, (m) => { state.metric = m; renderAll(); }));
  f.append(zl, ml);
}

function renderKpis() {
  const s = summary(state.zone);
  const ds = inArea();
  const withCases = ds.filter((d) => d.last_week > 0).length;
  const epi = ds.filter((d) => d.alert === "epidemia").length;
  const yoy = s.casos_prev_year_same_period ? (s.casos - s.casos_prev_year_same_period) / s.casos_prev_year_same_period : null;
  const severe = s.con_signos + s.grave;
  $("#kpis").innerHTML = `
    <div class="tile"><div class="label">${t("kCases")} ${data.meta.year}</div><div class="value">${nf(s.casos)}</div>
      <div class="note">${delta(yoy)} ${t("kVsPrev")} ${data.meta.year - 1}</div></div>
    <div class="tile"><div class="label">${t("kLast4")}</div><div class="value">${nf(s.last4)}</div>
      <div class="note">${delta(s.growth)} ${t("kVsPrev4")}</div></div>
    <div class="tile"><div class="label">${t("kDeaths")} ${data.meta.year}</div><div class="value">${nf(s.defunciones)}</div>
      <div class="note">${t("kDeathsSub", { d: s.defunciones_dengue, i: s.defunciones_investigacion })}</div></div>
    <div class="tile"><div class="label">${t("kConfirmed")}</div><div class="value">${s.casos ? nf(s.confirmados / s.casos * 100) : "—"} %</div>
      <div class="note">${nf(severe)} ${t("kSevere")}</div></div>
    <div class="tile"><div class="label">${t("kEpidemic")}</div><div class="value">${nf(epi)}</div>
      <div class="note">${t("kEpidemicSub", { n: withCases })} (${t("week")} ${data.meta.week})</div></div>`;
}

function renderMapCard() {
  renderMap($("#map"), $("#legend"), data, {
    zone: state.zone, metric: state.metric, selected: state.selected,
    onSelect: (ub) => { state.selected = ub; renderAll(); },
  });
  $("#map-title").textContent = `${t(`m_${state.metric}` as const)} · ${areaLabel(state.zone)}`;
  $("#map-sub").textContent = `${data.meta.year}, ${t("week")} 1–${data.meta.week}`;
  $("#map-hint").textContent = t("clickHint");
}

function renderPanel() {
  const d = district(state.selected);
  const s: Indicators = d ?? summary(state.selected);
  const key = state.selected;
  const name = d ? d.distrito : areaLabel(key);
  const meta = d ? `${d.provincia} · ${d.zone} · ${t("population")} ${nf(d.poblacion)}` : `${t("population")} ${nf(s.poblacion)}`;
  const el = $("#panel");
  const w = Math.max(320, el.clientWidth - 32);
  el.innerHTML = `
    <div class="panel-head"><div><div class="name">${name}</div><div class="meta">${meta}</div></div>
      <span class="badge ${s.alert}" title="${t("week")} ${data.meta.week}"><span>${t(s.alert)}</span></span></div>
    ${d ? `<button class="back" id="back">${t("backToArea", { z: areaLabel(state.zone) })}</button>` : ""}
    <div class="chips">
      <span><b>${nf(s.casos)}</b> ${t("cases")} ${data.meta.year}</span>
      <span><b>${s.incidencia === null ? "—" : nf(s.incidencia, 1)}</b> ${t("per100k")}</span>
      <span>${t("kLast4")}: <b>${nf(s.last4)}</b> ${delta(s.growth)}</span>
      <span>${t("kDeaths")}: <b>${nf(s.defunciones)}</b></span>
    </div>
    <div class="chips">
      <span>${t("severity")}:</span>
      <span>${t("sinSignos")} <b>${nf(s.sin_signos)}</b></span>
      <span>${t("conSignos")} <b>${nf(s.con_signos)}</b></span>
      <span>${t("grave")} <b>${nf(s.grave)}</b></span>
    </div>
    <h3>${t("channelTitle")}</h3>
    <div class="csub">${t("channelSub", { y: data.meta.year, ref: data.endemic.reference_years.join(", ") })}</div>
    <div class="chart-legend">
      <span><i class="line"></i>${data.meta.year}</span>
      ${(["exito", "seguridad", "alerta", "epidemia"] as const).map((z) => `<span><i style="background:var(--band-${z})"></i>${t(z)}</span>`).join("")}
    </div>
    <div class="chart" id="c-channel"></div>
    <div class="hint">${t("provisionalNote", { n: data.meta.provisional_weeks })}</div>
    <h3>${t("compTitle")}</h3>
    <div class="chart-legend"><span><i style="background:var(--series-1)"></i>${t("confirmed")}</span>
      <span><i style="background:var(--series-2)"></i>${t("probable")}</span></div>
    <div class="chart" id="c-comp"></div>
    <h3>${t("yearsTitle")}</h3>
    <div class="csub">${t("yearsSub", { y: data.meta.year, w: data.meta.week })}</div>
    <div class="chart" id="c-years"></div>
    ${weeklyTable(data, key)}`;
  $("#c-channel").append(channelChart(data, key, w));
  $("#c-comp").append(compositionChart(data, key, w));
  $("#c-years").append(yearsChart(data, key, w));
  const back = document.getElementById("back");
  if (back) back.onclick = () => { state.selected = state.zone; renderAll(); };
}

const COLS: [keyof District | "growth", string, boolean][] = [
  ["distrito", "colDistrict", false], ["provincia", "colProvince", false], ["casos", "colCases", true],
  ["incidencia", "colInc", true], ["last4", "colLast4", true], ["growth", "colChange", true],
  ["defunciones", "colDeaths", true], ["alert", "colStatus", false],
];
const ALERT_RANK = { exito: 0, seguridad: 1, alerta: 2, epidemia: 3 };

function renderTable() {
  $("#table-title").textContent = `${t("tableTitle")} · ${areaLabel(state.zone)}`;
  const input = $("#search") as HTMLInputElement;
  input.placeholder = t("search");
  const q = state.q.toLowerCase();
  const [col, dir] = state.sort;
  const rows = inArea()
    .filter((d) => !q || d.distrito.toLowerCase().includes(q) || d.provincia.toLowerCase().includes(q))
    .sort((a, b) => {
      const va = col === "alert" ? ALERT_RANK[a.alert] : (a as never)[col];
      const vb = col === "alert" ? ALERT_RANK[b.alert] : (b as never)[col];
      if (va === vb) return b.casos - a.casos;
      if (va === null) return 1;
      if (vb === null) return -1;
      return (va < vb ? -1 : 1) * dir;
    });
  const shown = state.showAll || q ? rows : rows.slice(0, 20);
  const vars = { y: data.meta.year, w: data.meta.week };
  $("#table").innerHTML = `<table class="dt"><thead><tr>${COLS.map(([k, label, num]) =>
    `<th data-k="${k}" class="${num ? "num" : ""}" ${k === col ? `aria-sort="${dir > 0 ? "ascending" : "descending"}"` : ""}>${t(label as never, vars)}</th>`).join("")}</tr></thead>
    <tbody>${shown.map((d) => `<tr data-ub="${d.ubigeo}" class="${d.ubigeo === state.selected ? "sel" : ""}">
      <td>${d.distrito}</td><td>${d.provincia}</td><td class="num">${nf(d.casos)}</td>
      <td class="num">${d.incidencia === null ? "—" : nf(d.incidencia, 1)}</td><td class="num">${nf(d.last4)}</td>
      <td class="num">${d.prev4 || d.last4 ? delta(d.growth) : "—"}</td><td class="num">${nf(d.defunciones)}</td>
      <td><span class="badge ${d.alert}"><span>${t(d.alert)}</span></span></td></tr>`).join("")}</tbody></table>
    ${rows.length > 20 && !q ? `<button class="more" id="more">${state.showAll ? t("showLess") : t("showAll", { n: rows.length })}</button>` : ""}`;
  $("#table").querySelectorAll("th").forEach((th) => th.addEventListener("click", () => {
    const k = th.dataset.k!;
    state.sort = [k, state.sort[0] === k ? (state.sort[1] === 1 ? -1 : 1) : (k === "distrito" || k === "provincia" ? 1 : -1)];
    renderTable();
  }));
  $("#table").querySelectorAll("tbody tr").forEach((tr) => tr.addEventListener("click", () => {
    state.selected = (tr as HTMLElement).dataset.ub!; renderAll();
    $("#panel").scrollIntoView({ behavior: "smooth", block: "start" });
  }));
  document.getElementById("more")?.addEventListener("click", () => { state.showAll = !state.showAll; renderTable(); });
}

function renderRefresh() {
  $("#refresh-title").textContent = t("refreshTitle");
  $("#refresh-sub").textContent = t("refreshSub");
  const log = [...data.refresh].reverse();
  if (!log.length) {
    $("#refresh").innerHTML = `<p class="hint">${t("refreshEmpty", { d: fmtDate(data.meta.snapshots[0] ?? data.meta.cutoff) })}</p>`;
    return;
  }
  $("#refresh").innerHTML = `<div class="refresh-list">${log.map((e) => {
    const tops = Object.entries(e.by_district).slice(0, 5)
      .map(([ub, n]) => `${district(ub)?.distrito ?? ub} ${n > 0 ? "+" : ""}${nf(n)}`).join(" · ");
    const weeks = Object.entries(e.by_week).map(([w, n]) => `${t("week")} ${w}: ${nf(n)}`).join(" · ");
    return `<div class="refresh-item"><div class="r-head"><span class="r-added">+${nf(e.added)}</span>
      <span>${t("added")} · ${fmtDate(e.previous)} → ${fmtDate(e.date)}</span></div>
      <div class="r-tops">${t("topDistricts")}: ${tops}</div><div class="r-tops">${weeks}</div></div>`;
  }).join("")}</div>`;
}

function renderMethods() {
  const m = data.meta;
  const es = getLang() === "es";
  $("#methods-title").textContent = t("methodsTitle");
  $("#methods").innerHTML = es ? `<ul>
    <li><b>Fuentes.</b> Años ${m.first_year}–${m.csv_max_year}: datos abiertos de vigilancia epidemiológica de dengue del CDC-Minsa, publicados en la Plataforma Nacional de Datos Abiertos (licencia ODC-BY). Año ${m.year}: Sala situacional de enfermedades metaxénicas del CDC-Minsa, que se actualiza cada semana e incluye las defunciones, la población y la forma clínica por distrito.</li>
    <li><b>No existen datos diarios públicos.</b> El nivel más detallado que se publica es la semana epidemiológica (SE) de inicio de síntomas por distrito. Este tablero guarda cada corte que publica el Minsa y muestra la diferencia entre cortes como serie de notificación.</li>
    <li><b>Distrito = lugar probable de infección</b>, que no siempre coincide con el distrito de residencia.</li>
    <li><b>Casos confirmados y probables.</b> No se incluyen los casos descartados. Las cifras son preliminares y cambian a medida que se cierran las investigaciones.</li>
    <li><b>Retraso en la notificación.</b> Las últimas ${m.provisional_weeks} SE siempre muestran menos casos de los que tendrán al final; por eso aparecen sombreadas como provisionales.</li>
    <li><b>Canal endémico</b> por cuartiles (Q1, mediana y Q3) de los casos semanales de ${m.endemic_reference_years.join(", ")}. Se excluyen los años epidémicos ${m.epidemic_years_excluded.join(" y ")}. En los distritos con pocos casos históricos el canal es prácticamente cero, así que un solo caso basta para ubicarlo en zona de epidemia.</li>
    <li><b>Incidencia</b> por 100 mil habitantes, calculada con la población que utiliza el CDC-Minsa en su sala situacional.</li>
    <li><b>Límites distritales:</b> HDX COD-AB Perú (IGN/INEI, CC BY-IGO), simplificados.</li>
    <li class="src">Generado el ${new Date(m.generated_at).toLocaleString(locale())} · Fecha de corte de la Sala: ${fmtDate(m.cutoff)}${m.csv_last_modified ? ` · Archivo de datos abiertos: ${m.csv_last_modified}` : ""}</li></ul>`
    : `<ul>
    <li><b>Sources.</b> ${m.first_year}–${m.csv_max_year}: CDC-MINSA dengue surveillance open data (Peru National Open Data Platform, ODC-BY licence). ${m.year}: CDC-MINSA "Sala situacional" for vector-borne diseases (updated weekly), including deaths, population and clinical form by district.</li>
    <li><b>No public daily data exists.</b> The finest published unit is the epidemiological week (SE) of symptom onset per district. The dashboard stores every update and shows the difference between snapshots as a reporting series.</li>
    <li><b>District = probable place of infection</b>, not necessarily residence.</li>
    <li><b>Confirmed and probable cases.</b> Discarded cases are excluded. Figures are provisional and change as investigations close.</li>
    <li><b>Reporting lag.</b> The last ${m.provisional_weeks} weeks always look lower than they will end up; they are shaded as provisional.</li>
    <li><b>Endemic channel</b> from quartiles (Q1, median, Q3) of weekly cases in ${m.endemic_reference_years.join(", ")}. The epidemic years ${m.epidemic_years_excluded.join(" and ")} are excluded. Where a district has had few cases historically the channel is near zero, so any case lands in the epidemic zone.</li>
    <li><b>Incidence</b> per 100,000 using the population figures CDC-MINSA uses in its Sala.</li>
    <li><b>District boundaries:</b> HDX COD-AB Peru (IGN/INEI, CC BY-IGO), simplified.</li>
    <li class="src">Generated ${new Date(m.generated_at).toLocaleString(locale())} · Sala snapshot: ${m.cutoff}${m.csv_last_modified ? ` · Open-data file: ${m.csv_last_modified}` : ""}</li></ul>`;
}

function renderAll() {
  syncHash();
  renderHeader();
  renderFilters();
  renderKpis();
  renderMapCard();
  renderPanel();
  renderTable();
  renderRefresh();
  renderMethods();
}

async function init() {
  setLang(getLang(), false);
  try {
    data = await loadData();
  } catch (e) {
    $("#app").innerHTML = `<div class="error">${t("loadError", { e: (e as Error).message })}</div>`;
    return;
  }
  if (!data.zones.some((z) => z.key === state.zone)) state.zone = TOTAL;
  if (!district(state.selected) && !data.zones.some((z) => z.key === state.selected)) state.selected = state.zone;
  $("#search").addEventListener("input", (e) => { state.q = (e.target as HTMLInputElement).value; renderTable(); });
  let last = window.innerWidth;
  window.addEventListener("resize", () => { if (Math.abs(window.innerWidth - last) > 40) { last = window.innerWidth; renderPanel(); } });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", renderAll);
  renderAll();
}

init();
