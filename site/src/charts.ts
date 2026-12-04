// Charts for the selected district/area, built with Observable Plot.
import * as Plot from "@observablehq/plot";
import type { Data } from "./data";
import { nf, t } from "./i18n";

const css = (v: string) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();

function base(width: number, height: number) {
  return {
    width, height,
    marginLeft: 44, marginRight: 12, marginTop: 14, marginBottom: 30,
    style: { fontFamily: "system-ui, -apple-system, 'Segoe UI', sans-serif", fontSize: "11px",
             color: css("--text-secondary"), background: "transparent", overflow: "visible" },
  };
}
const gridY = () => Plot.gridY({ stroke: css("--grid"), strokeOpacity: 1 });
const axisX = (label: string, extra = {}) =>
  Plot.axisX({ label, labelAnchor: "right", labelArrow: "none", tickSize: 0, ...extra });
const axisY = (label: string | null) =>
  Plot.axisY({ label, labelArrow: "none", tickSize: 0, ticks: 5, tickFormat: (d: number) => nf(d) });

interface Week { week: number; q1: number; q2: number; q3: number; cases: number | null; conf: number | null }

export function weeksFor(data: Data, key: string): Week[] {
  const y = String(data.meta.year);
  const ch = data.endemic.channels[key];
  const cur = data.weekly.series[key]?.[y] ?? [];
  const conf = data.weekly.confirmed[key] ?? [];
  return ch.q2.map((_, i) => ({
    week: i + 1, q1: ch.q1[i], q2: ch.q2[i], q3: ch.q3[i],
    cases: i < data.meta.week ? (cur[i] ?? 0) : null,
    conf: i < data.meta.week ? (conf[i] ?? 0) : null,
  }));
}

export function channelChart(data: Data, key: string, width: number) {
  const weeks = weeksFor(data, key);
  const observed = weeks.filter((w) => w.cases !== null) as (Week & { cases: number })[];
  const p = data.meta.provisional_weeks, last = data.meta.week;
  const top = Math.max(2, ...weeks.map((w) => w.q3), ...observed.map((w) => w.cases)) * 1.15;
  const firm = observed.filter((w) => w.week <= last - p + 1);
  const prov = observed.filter((w) => w.week >= last - p);
  const zoneOf = (w: Week & { cases: number }) =>
    w.cases > w.q3 ? "epidemia" : w.cases > w.q2 ? "alerta" : w.cases >= w.q1 && w.cases > 0 ? "seguridad" : "exito";
  const band = (y1: (w: Week) => number, y2: (w: Week) => number, fill: string) =>
    Plot.areaY(weeks, { x: "week", y1, y2, fill: css(fill), curve: "step" as never });

  return Plot.plot({
    ...base(width, 280),
    x: { domain: [1, weeks.length], },
    y: { domain: [0, top] },
    marks: [
      band(() => 0, (w) => w.q1, "--band-exito"),
      band((w) => w.q1, (w) => w.q2, "--band-seguridad"),
      band((w) => w.q2, (w) => w.q3, "--band-alerta"),
      band((w) => w.q3, () => top, "--band-epidemia"),
      Plot.rect([0], { x1: last - p + 0.5, x2: last + 0.5, y1: 0, y2: top, fill: css("--text-secondary"), fillOpacity: 0.12 }),
      Plot.text([0], { x: last - p / 2 + 0.5, y: top, text: () => t("provisional"), dy: -6, fill: css("--text-secondary"), fontSize: 10 }),
      gridY(),
      axisY(t("cases")),
      axisX(t("week"), { ticks: 13 }),
      Plot.ruleY([0], { stroke: css("--axis") }),
      Plot.lineY(firm, { x: "week", y: "cases", stroke: css("--text-primary"), strokeWidth: 2 }),
      Plot.lineY(prov, { x: "week", y: "cases", stroke: css("--text-primary"), strokeWidth: 2, strokeDasharray: "4 3" }),
      Plot.dot(observed.slice(-1), { x: "week", y: "cases", r: 4, fill: css("--text-primary"), stroke: css("--surface-1"), strokeWidth: 2 }),
      Plot.ruleX(weeks, Plot.pointerX({ x: "week", stroke: css("--axis") })),
      Plot.tip(observed, Plot.pointerX({
        x: "week", y: "cases",
        title: (w: Week & { cases: number }) =>
          `${t("week")} ${w.week}${w.week > last - p ? ` (${t("provisional")})` : ""}\n` +
          `${nf(w.cases)} ${t("cases")} · ${t(zoneOf(w))}\n` +
          `${t("alerta")} > ${nf(w.q2, 1)} · ${t("epidemia")} > ${nf(w.q3, 1)}`,
      })),
    ],
  });
}

export function compositionChart(data: Data, key: string, width: number) {
  const rows = weeksFor(data, key).filter((w) => w.cases !== null).flatMap((w) => [
    { week: w.week, type: t("confirmed"), n: w.conf! },
    { week: w.week, type: t("probable"), n: w.cases! - w.conf! },
  ]);
  return Plot.plot({
    ...base(width, 180),
    x: { domain: [0.5, data.meta.week + 0.5] },
    color: { domain: [t("confirmed"), t("probable")], range: [css("--series-1"), css("--series-2")] },
    marks: [
      gridY(),
      axisY(null),
      axisX(t("week"), { ticks: 12 }),
      Plot.rectY(rows, Plot.stackY({
        x1: (d: { week: number }) => d.week - 0.5, x2: (d: { week: number }) => d.week + 0.5,
        y: "n", fill: "type", insetLeft: 1, insetRight: 1, rx: 1,
        order: [t("confirmed"), t("probable")],
      })),
      Plot.ruleY([0], { stroke: css("--axis") }),
      Plot.tip(rows, Plot.pointerX(Plot.stackY({
        x: "week", y: "n", fill: "type", order: [t("confirmed"), t("probable")],
        title: (d: { week: number; type: string; n: number }) => `${t("week")} ${d.week}\n${d.type}: ${nf(d.n)}`,
      }))),
    ],
  });
}

export function yearsChart(data: Data, key: string, width: number) {
  const s = data.weekly.series[key] ?? {};
  const years = [];
  for (let y = Math.max(data.meta.first_year, 2010); y <= data.meta.year; y++) {
    years.push({ year: y, n: (s[String(y)] ?? []).reduce((a, b) => a + b, 0), partial: y === data.meta.year });
  }
  return Plot.plot({
    ...base(width, 170),
    x: { type: "band", padding: 0.2 },
    marks: [
      gridY(),
      axisY(null),
      axisX("", { tickFormat: (y: number) => (y % 2 === 0 ? String(y) : "") }),
      Plot.barY(years, { x: "year", y: "n", fill: (d: { partial: boolean }) => css(d.partial ? "--series-2" : "--series-1"), rx: 2 }),
      Plot.ruleY([0], { stroke: css("--axis") }),
      Plot.tip(years, Plot.pointerX({
        x: "year", y: "n",
        title: (d: { year: number; n: number; partial: boolean }) =>
          `${d.year}: ${nf(d.n)} ${t("cases")}${d.partial ? `\n${t("yearsSub", { y: d.year, w: data.meta.week })}` : ""}`,
      })),
    ],
  });
}

/** Accessible table view of the weekly numbers behind the charts. */
export function weeklyTable(data: Data, key: string): string {
  const rows = weeksFor(data, key).filter((w) => w.cases !== null);
  return `<details class="data-view"><summary>${t("viewTable")}</summary>
    <table class="dt"><thead><tr><th class="num">${t("week")}</th><th class="num">${t("confirmed")}</th>
    <th class="num">${t("probable")}</th><th class="num">${t("kCases")}</th>
    <th class="num">Q1</th><th class="num">${t("alerta")} (Q2)</th><th class="num">${t("epidemia")} (Q3)</th></tr></thead><tbody>
    ${rows.map((w) => `<tr><td class="num">${w.week}</td><td class="num">${nf(w.conf!)}</td>
      <td class="num">${nf(w.cases! - w.conf!)}</td><td class="num">${nf(w.cases!)}</td>
      <td class="num">${nf(w.q1, 1)}</td><td class="num">${nf(w.q2, 1)}</td><td class="num">${nf(w.q3, 1)}</td></tr>`).join("")}
    </tbody></table></details>`;
}
