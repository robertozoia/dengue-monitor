// Choropleth of the 178 districts, drawn with d3-geo (no basemap tiles needed).
import * as d3 from "d3";
import { feature } from "topojson-client";
import type { Feature, FeatureCollection, Geometry } from "geojson";
import type { Data, District } from "./data";
import { nf, t } from "./i18n";
import { hideTip, showTip } from "./tooltip";

export type Metric = "incidencia" | "incidencia_last4" | "casos";
const SEQ = ["--seq-1", "--seq-2", "--seq-3", "--seq-4", "--seq-5", "--seq-6", "--seq-7"];

type F = Feature<Geometry, { ubigeo: string }>;
let features: F[] | null = null;

const css = (v: string) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();

function value(d: District, m: Metric): number {
  return (m === "casos" ? d.casos : d[m]) ?? 0;
}

/** Class breaks: zero gets its own neutral class; positive values split into
 *  up to 7 quantile classes with "nice" rounded thresholds. */
function breaks(values: number[]): number[] {
  const pos = values.filter((v) => v > 0).sort(d3.ascending);
  if (!pos.length) return [];
  const qs = d3.range(1, SEQ.length).map((i) => d3.quantileSorted(pos, i / SEQ.length)!);
  const nice = qs.map((q) => {
    if (q < 10) return Math.max(1, Math.round(q));
    const p = 10 ** Math.floor(Math.log10(q));
    return Math.round(q / p * 2) / 2 * p;
  });
  return Array.from(new Set(nice)).sort(d3.ascending);
}

export function renderMap(
  el: HTMLElement, legendEl: HTMLElement, data: Data, opts: {
    zone: string; metric: Metric; selected: string; onSelect: (ubigeo: string) => void;
  },
) {
  if (!features) {
    const obj = Object.values(data.topo.objects)[0];
    features = (feature(data.topo, obj) as unknown as FeatureCollection<Geometry, { ubigeo: string }>).features;
  }
  const byUb = new Map(data.districts.map((d) => [d.ubigeo, d]));
  const shown = features.filter((f) => opts.zone === "TOTAL" || byUb.get(f.properties.ubigeo)?.zone === opts.zone);

  const width = 640, height = opts.zone === "Callao" ? 520 : 600;
  const projection = d3.geoMercator().fitExtent([[6, 6], [width - 6, height - 6]],
    { type: "FeatureCollection", features: shown } as FeatureCollection);
  const path = d3.geoPath(projection);

  const vals = shown.map((f) => value(byUb.get(f.properties.ubigeo)!, opts.metric));
  const th = breaks(vals);
  const colors = SEQ.slice(SEQ.length - th.length - 1).map(css);
  const scale = d3.scaleThreshold<number, string>().domain(th).range(colors);
  const fill = (v: number) => (v > 0 ? scale(v) : css("--zero"));

  const svg = d3.create("svg").attr("viewBox", `0 0 ${width} ${height}`)
    .attr("role", "img").attr("aria-label", t(`m_${opts.metric}` as const));
  svg.append("g").selectAll("path").data(shown).join("path")
    .attr("class", (f) => "d" + (f.properties.ubigeo === opts.selected ? " sel" : ""))
    .attr("d", path as never)
    .attr("fill", (f) => fill(value(byUb.get(f.properties.ubigeo)!, opts.metric)))
    .on("mousemove", (ev: MouseEvent, f) => {
      const d = byUb.get(f.properties.ubigeo)!;
      showTip(ev, `<div class="tn">${d.distrito}</div><div class="tm">${d.provincia} · ${d.zone}</div>
        <div>${nf(d.casos)} ${t("cases")} · ${d.incidencia === null ? "—" : nf(d.incidencia, 1)} ${t("per100k")}</div>
        <div>${t("kLast4")}: ${nf(d.last4)}</div>
        <div><span class="badge ${d.alert}"><span>${t(d.alert)}</span></span></div>`);
    })
    .on("mouseleave", hideTip)
    .on("click", (_ev, f) => opts.onSelect(f.properties.ubigeo));
  // Draw the selected outline last so it sits on top.
  svg.select("path.sel").raise();
  el.replaceChildren(svg.node()!);

  const unit = opts.metric === "casos" ? t("cases") : t("per100k");
  const items = [`<span class="item"><span class="sw" style="background:${css("--zero")}"></span>0</span>`];
  const lo = [0, ...th];
  colors.forEach((c, i) => {
    const label = i < th.length ? `${nf(lo[i])}–${nf(th[i])}` : `≥ ${nf(lo[i])}`;
    items.push(`<span class="item"><span class="sw" style="background:${c}"></span>${label}</span>`);
  });
  legendEl.innerHTML = `<span class="ttl">${t(`m_${opts.metric}` as const)} (${unit})</span>${items.join("")}`;
}
