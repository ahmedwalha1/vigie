export interface Incident {
  id: string
  name: string
  departement: string
  t0: string
  n_steps: number
  step_minutes: number
  duration_min: number
  polygons_semantics: string
  created_at: string
  /** Username of the creator; "" for incidents created before this was recorded. */
  created_by?: string
}

export type Severity = 'critical' | 'high' | 'medium' | 'low'

export interface Finding {
  id: string
  kind: string
  severity: Severity
  title: string
  eta_min: number | null
  evac_window_min: number | null
  doctrine: string[]
  data_quality: string
  geometry_ref: { type: string; coordinates?: unknown; osm_id?: string }
  details?: Record<string, unknown>
}

export interface Brief {
  version: number
  created_at: string
  source: 'generated' | 'edited'
  markdown: string
  model: string
  outdated: boolean
  /** Analysis window the note was written for (minutes since t0); null = whole simulation. */
  horizon_min?: number | null
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  text: string
  created_at: string
  citations: string[]
}

export interface Focus {
  type: 'point'
  coordinates: [number, number]
  radius_m: number
}

export interface LayerInfo {
  id: string
  label: string
  group: string
  kind: 'vector' | 'raster'
  default: boolean
  available: boolean
}

export interface LayerCatalog {
  bbox: [number, number, number, number] | null
  layers: LayerInfo[]
}

export interface BuildStatus {
  state: 'idle' | 'running' | 'done' | 'failed'
  steps: { name: string; state: string; message?: string }[]
}

export interface Health {
  status: string
  rag_loaded: boolean
  ollama_reachable: boolean
  cached_departements: string[]
}

export interface ValidationReport {
  is_valid: boolean
  errors: { code: string; message: string }[]
  warnings: { code: string; message: string }[]
  /** Département code detected from the polygons. */
  departement?: string | null
  [key: string]: unknown
}

export interface WeatherHour {
  t_min: number
  datetime: string
  wind_kmh: number
  wind_dir_deg: number
  gust_kmh: number
  temp_c: number
  rh_pct: number
  precip_mm: number
}

export interface Weather {
  hourly: WeatherHour[]
  provenance?: { source: string; model?: string; fetched_at: string }
  dryness?: { class: string; days_since_rain: number; tmax_7d_mean: number; rh_min: number }
  wind_shifts?: { time_min: number; from_deg: number; to_deg: number }[]
  gust_peaks?: { time_min: number; gust_kmh: number }[]
  sunrise_local?: string
  sunset_local?: string
  history_15d?: { precip_sum_mm: number }
}

/** The parts of situation.json the UI reads (05 §3). */
export interface Situation {
  data_gaps: string[]
  weather?: Weather
  spread?: { time_min?: number[]; area_ha?: number[]; head_ros_m_min?: number[]; head_dir_deg?: number[]; events?: { hour: number; kind: string; value: number }[] }
  exposure?: Finding[]
  weather_events?: Finding[]
  hazards?: Finding[]
  safety?: Finding[]
  access?: { roads_cut?: Finding[]; dead_ends_affected?: Finding[]; single_access_zones?: Finding[] }
  terrain?: { thalweg_crossings?: Finding[]; ridge_crossings?: Finding[] }
  fuel?: { continuity_breaks?: Finding[] }
  water?: { uncovered_exposed_zones?: Finding[] }
}

export interface DoctrineCard {
  citation_id: string
  id: string
  applies: boolean
  reviewed: boolean
  statement: string
  doc: string
  page: number
  quote: string
  action: string | null
  why: string
  via: string | null
  missing: string[]
}

export interface DoctrinePassage {
  citation_id: string
  text: string
  source_file: string
  title: string
  section: string
  query: string
  finding_ids: string[]
}

export interface DoctrineReport {
  passages: DoctrinePassage[]
  queries: { rule_id: string; query: string; passage_ids: string[] }[]
}
