export type Lang = "es" | "en";

const STRINGS = {
  title: { es: "Monitor de dengue · Lima y Callao", en: "Dengue monitor · Lima and Callao" },
  subtitle: {
    es: "Casos por distrito: Lima Metropolitana, Lima Provincias y Callao",
    en: "Cases by district: Lima Metropolitana, Lima Provincias and Callao",
  },
  dataTo: { es: "Datos hasta", en: "Data up to" },
  updated: { es: "actualizado por MINSA", en: "updated by MINSA" },
  week: { es: "SE", en: "Week" },
  zone: { es: "Ámbito", en: "Area" },
  all: { es: "Todo (Lima + Callao)", en: "All (Lima + Callao)" },
  metric: { es: "Mapa", en: "Map" },
  m_incidencia: { es: "Incidencia acumulada", en: "Cumulative incidence" },
  m_incidencia_last4: { es: "Incidencia últimas 4 SE", en: "Incidence, last 4 weeks" },
  m_casos: { es: "Casos acumulados", en: "Cumulative cases" },
  per100k: { es: "por 100 mil hab.", en: "per 100k pop." },
  kCases: { es: "Casos", en: "Cases" },
  kVsPrev: { es: "vs. mismo periodo", en: "vs. same period" },
  kLast4: { es: "Últimas 4 SE", en: "Last 4 weeks" },
  kVsPrev4: { es: "vs. 4 SE previas", en: "vs. previous 4 weeks" },
  kDeaths: { es: "Defunciones", en: "Deaths" },
  kDeathsSub: { es: "{d} por dengue · {i} en investigación", en: "{d} dengue · {i} under investigation" },
  kConfirmed: { es: "Confirmados", en: "Confirmed" },
  kSevere: { es: "con signos de alarma o grave", en: "with warning signs or severe" },
  kEpidemic: { es: "Distritos en zona de epidemia", en: "Districts in epidemic zone" },
  kEpidemicSub: { es: "de {n} con casos esta SE", en: "of {n} with cases this week" },
  clickHint: { es: "Haga clic en un distrito para ver su detalle.", en: "Click a district to see its details." },
  channelTitle: { es: "Casos por semana vs. canal endémico", en: "Weekly cases vs. endemic channel" },
  channelSub: {
    es: "Por semana de inicio de síntomas, {y}. Canal: cuartiles de {ref}.",
    en: "By week of symptom onset, {y}. Channel: quartiles of {ref}.",
  },
  compTitle: { es: "Confirmados y probables por semana", en: "Confirmed and probable cases by week" },
  yearsTitle: { es: "Casos por año", en: "Cases per year" },
  yearsSub: { es: "{y} hasta la SE {w}", en: "{y} up to week {w}" },
  provisional: { es: "provisional", en: "provisional" },
  provisionalNote: {
    es: "Las últimas {n} semanas son provisionales: siguen llegando notificaciones.",
    en: "The last {n} weeks are provisional: notifications are still arriving.",
  },
  exito: { es: "Éxito", en: "Success" },
  seguridad: { es: "Seguridad", en: "Safety" },
  alerta: { es: "Alerta", en: "Alert" },
  epidemia: { es: "Epidemia", en: "Epidemic" },
  confirmed: { es: "Confirmados", en: "Confirmed" },
  probable: { es: "Probables", en: "Probable" },
  cases: { es: "casos", en: "cases" },
  severity: { es: "Forma clínica", en: "Clinical form" },
  sinSignos: { es: "Sin signos de alarma", en: "Without warning signs" },
  conSignos: { es: "Con signos de alarma", en: "With warning signs" },
  grave: { es: "Grave", en: "Severe" },
  population: { es: "Población", en: "Population" },
  tableTitle: { es: "Distritos", en: "Districts" },
  search: { es: "Buscar distrito…", en: "Search district…" },
  colDistrict: { es: "Distrito", en: "District" },
  colProvince: { es: "Provincia", en: "Province" },
  colCases: { es: "Casos {y}", en: "Cases {y}" },
  colInc: { es: "Incid. ×100k", en: "Incid. ×100k" },
  colLast4: { es: "Últ. 4 SE", en: "Last 4 wks" },
  colChange: { es: "Cambio", en: "Change" },
  colDeaths: { es: "Def.", en: "Deaths" },
  colStatus: { es: "Estado SE {w}", en: "Status wk {w}" },
  showAll: { es: "Mostrar los {n} distritos", en: "Show all {n} districts" },
  showLess: { es: "Mostrar menos", en: "Show fewer" },
  refreshTitle: { es: "Casos añadidos por actualización", en: "Cases added per update" },
  refreshSub: {
    es: "Cada actualización semanal se guarda; la diferencia muestra cuántos casos nuevos se notificaron y a qué semanas de inicio se asignaron.",
    en: "Every weekly update is saved; the difference shows how many new cases were reported and which onset weeks they were assigned to.",
  },
  refreshEmpty: {
    es: "Primera captura guardada el {d}. La próxima actualización de MINSA mostrará aquí los casos añadidos.",
    en: "First snapshot saved on {d}. The next MINSA update will show the added cases here.",
  },
  added: { es: "añadidos", en: "added" },
  topDistricts: { es: "Principales distritos", en: "Top districts" },
  methodsTitle: { es: "Métodos y advertencias", en: "Methods and caveats" },
  viewTable: { es: "Ver datos", en: "View data" },
  noData: { es: "Sin casos", en: "No cases" },
  selected: { es: "Seleccionado", en: "Selected" },
  backToArea: { es: "← Volver a {z}", en: "← Back to {z}" },
} as const;

export type Key = keyof typeof STRINGS;

let lang: Lang = (localStorage.getItem("lang") as Lang) || (navigator.language.startsWith("es") ? "es" : "en");

export const getLang = () => lang;
export function setLang(l: Lang) {
  lang = l;
  localStorage.setItem("lang", l);
  document.documentElement.lang = l;
}

export function t(key: Key, vars: Record<string, string | number> = {}): string {
  let s: string = STRINGS[key][lang];
  for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, String(v));
  return s;
}

export const nf = (n: number, digits = 0) =>
  n.toLocaleString(lang === "es" ? "es-PE" : "en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits });

export const pct = (x: number | null) =>
  x === null || !isFinite(x) ? "—" : `${x > 0 ? "+" : ""}${nf(x * 100, 0)} %`;

export const fmtDate = (iso: string) =>
  new Date(iso + "T12:00:00").toLocaleDateString(lang === "es" ? "es-PE" : "en-GB", {
    day: "numeric", month: "short", year: "numeric",
  });
