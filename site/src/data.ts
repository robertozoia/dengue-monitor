// Types and loaders for the JSON written by pipeline/build.py.
import type { Topology } from "topojson-specification";

export type AlertZone = "exito" | "seguridad" | "alerta" | "epidemia";
export type ZoneName = "Lima Metropolitana" | "Lima Provincias" | "Callao";
export const ZONES: ZoneName[] = ["Lima Metropolitana", "Lima Provincias", "Callao"];
export const TOTAL = "TOTAL";

export interface Indicators {
  casos: number;
  casos_prev_year_same_period: number;
  last_week: number;
  last4: number;
  prev4: number;
  growth: number | null;
  incidencia: number | null;
  incidencia_last4: number | null;
  alert: AlertZone;
  poblacion: number;
  confirmados: number;
  probables: number;
  grave: number;
  con_signos: number;
  sin_signos: number;
  defunciones: number;
  defunciones_dengue: number;
  defunciones_investigacion: number;
}

export interface District extends Indicators {
  ubigeo: string;
  distrito: string;
  provincia: string;
  zone: ZoneName;
  lat: number;
  lon: number;
}

export interface ZoneSummary extends Indicators {
  key: ZoneName | typeof TOTAL;
}

export interface Meta {
  generated_at: string;
  cutoff: string;
  year: number;
  week: number;
  week_start: string;
  sala_updated: string | null;
  csv_last_modified: string | null;
  csv_max_year: number;
  provisional_weeks: number;
  endemic_reference_years: number[];
  epidemic_years_excluded: number[];
  first_year: number;
  snapshots: string[];
}

export interface Weekly {
  year: number;
  series: Record<string, Record<string, number[]>>;
  confirmed: Record<string, number[]>;
}

export interface Channel { q1: number[]; q2: number[]; q3: number[] }
export interface Endemic { year: number; reference_years: number[]; channels: Record<string, Channel> }

export interface RefreshEntry {
  date: string;
  previous: string;
  added: number;
  by_district: Record<string, number>;
  by_week: Record<string, number>;
}

export interface Data {
  meta: Meta;
  districts: District[];
  zones: ZoneSummary[];
  weekly: Weekly;
  endemic: Endemic;
  refresh: RefreshEntry[];
  topo: Topology;
}

async function get<T>(name: string): Promise<T> {
  const r = await fetch(`./data/${name}`);
  if (!r.ok) throw new Error(`${name}: HTTP ${r.status}`);
  return r.json() as Promise<T>;
}

export async function loadData(): Promise<Data> {
  const [meta, d, weekly, endemic, refresh, topo] = await Promise.all([
    get<Meta>("meta.json"),
    get<{ districts: District[]; zones: ZoneSummary[] }>("districts.json"),
    get<Weekly>("weekly.json"),
    get<Endemic>("endemic.json"),
    get<RefreshEntry[]>("refresh_log.json"),
    get<Topology>("districts.topo.json"),
  ]);
  return { meta, districts: d.districts, zones: d.zones, weekly, endemic, refresh, topo };
}
