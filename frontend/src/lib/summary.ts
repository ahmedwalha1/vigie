import type { Finding, Severity, Situation } from '../api/types'
import { fmtElapsed } from './format'

/** Every finding in the situation (same lists as SituationObject.all_findings). */
export function allFindings(s: Situation): Finding[] {
  return [
    ...(s.exposure ?? []),
    ...(s.weather_events ?? []),
    ...(s.access?.roads_cut ?? []),
    ...(s.access?.dead_ends_affected ?? []),
    ...(s.access?.single_access_zones ?? []),
    ...(s.terrain?.thalweg_crossings ?? []),
    ...(s.terrain?.ridge_crossings ?? []),
    ...(s.fuel?.continuity_breaks ?? []),
    ...(s.water?.uncovered_exposed_zones ?? []),
    ...(s.hazards ?? []),
    ...(s.safety ?? []),
  ]
}

const isWui = (f: Finding) => f.id.startsWith('exp:wui')
const kindOf = (f: Finding) => (isWui(f) ? 'wui' : f.kind)
const buildings = (f: Finding) => Number(f.details?.building_count ?? 0)

/** French plural label of a finding kind, for counts ("142 routes coupées"). */
const KIND_FR: Record<string, string> = {
  road_cut: 'routes coupées',
  single_access: 'zones à accès unique',
  dead_end: 'culs-de-sac',
  wui: 'quartiers en lisière',
  exposure: 'sites sensibles',
  hazard: 'lignes ou ouvrages dangereux',
  thalweg: 'passages de talweg',
  ridge: 'passages de crête',
  water_gap: "zones sans point d'eau",
  weather_event: 'événements météo',
  fuel_break: 'ruptures de combustible',
}

export const BUCKETS = [
  { label: 'Déjà atteint', tone: 'critical', test: (e: number) => e <= 0 },
  { label: 'Dans l’heure', tone: 'high', test: (e: number) => e > 0 && e <= 60 },
  { label: 'Entre 1 h et 3 h', tone: 'medium', test: (e: number) => e > 60 && e <= 180 },
  { label: 'Plus tard', tone: 'low', test: (e: number) => e > 180 },
] as const

const SEV_RANK: Record<Severity, number> = { critical: 0, high: 1, medium: 2, low: 3 }
const urgent = (a: Finding, b: Finding) => SEV_RANK[a.severity] - SEV_RANK[b.severity] || (a.eta_min ?? 1e9) - (b.eta_min ?? 1e9)

export interface Bucket {
  label: string
  tone: string
  count: number
  kinds: string
  /** Most urgent findings, identical titles merged ("Route coupée…" × 40). */
  top: { finding: Finding; n: number }[]
}

/** Findings grouped by when the fire reaches them; never-reached findings are left out. */
export function buckets(findings: Finding[]): Bucket[] {
  return BUCKETS.map(({ label, tone, test }) => {
    const inB = findings.filter((f) => f.eta_min !== null && test(f.eta_min))
    const counts = new Map<string, number>()
    for (const f of inB) counts.set(kindOf(f), (counts.get(kindOf(f)) ?? 0) + 1)
    const kinds = [...counts.entries()]
      .sort((a, b) => b[1] - a[1])
      .slice(0, 3)
      .map(([k, n]) => `${n.toLocaleString('fr-FR')} ${KIND_FR[k] ?? k}`)
      .join(' · ')
    // one wui finding per neighbourhood would drown the rest; generic titles repeat, so merge them
    const byTitle = new Map<string, { finding: Finding; n: number }>()
    for (const f of inB.filter((f) => !isWui(f)).sort(urgent)) {
      const g = byTitle.get(f.title)
      if (g) g.n += 1
      else byTitle.set(f.title, { finding: f, n: 1 })
    }
    const top = [...byTitle.values()].slice(0, 6)
    return { label, tone, count: inB.length, kinds, top }
  })
}

export interface Kpi {
  label: string
  value: string
  sub: string
  tone?: 'critical' | 'medium' | 'accent'
}

const DRYNESS_FR: Record<string, string> = { low: 'Faible', moderate: 'Modérée', high: 'Élevée', extreme: 'Extrême' }
const n0 = (x: number) => Math.round(x).toLocaleString('fr-FR')

/** "jusqu'à H+3" / "toute la simulation" for an analysis window in minutes (null = whole simulation). */
export const fmtWindow = (min: number | null | undefined) => (min == null ? 'toute la simulation' : `jusqu'à H+${Math.round(min / 60)}`)

/** True when the note was written for another analysis window than the one chosen now (old notes = whole simulation). */
export const windowMismatch = (brief: { horizon_min?: number | null }, horizon: number | null) => (brief.horizon_min ?? null) !== horizon

/** Findings the fire reaches within the analysis window (null = whole simulation, never-reached kept). */
export function inWindow(findings: Finding[], horizon: number | null): Finding[] {
  return horizon === null ? findings : findings.filter((f) => f.eta_min !== null && f.eta_min <= horizon)
}

/** `findings` are already cut to the window; `horizon` cuts the per-step and per-hour spread series. */
export function kpis(s: Situation, findings: Finding[], horizon: number | null): Kpi[] {
  const sp = s.spread
  const times = sp?.time_min ?? []
  const areas = sp?.area_ha ?? []
  const upTo = horizon === null || times.length !== areas.length ? areas : areas.filter((_, i) => times[i] <= horizon)
  const area = (upTo.length ? upTo : areas.slice(0, 1)).at(-1)
  const hours = horizon === null ? undefined : Math.max(1, Math.ceil(horizon / 60))
  const ros = (sp?.head_ros_m_min ?? []).slice(0, hours)
  const dir = (sp?.head_dir_deg ?? []).slice(0, hours).at(-1)
  const inner = findings.filter((f) => isWui(f) && f.details?.zone_type === 'inner')
  const roads = findings.filter((f) => f.kind === 'road_cut')
  const lateErp = (s.exposure ?? []).filter((f) => f.evac_window_min !== null && f.evac_window_min <= 0)
  const dry = s.weather?.dryness
  const innerTotal = inner.reduce((a, f) => a + buildings(f), 0)
  return [
    { label: 'Surface brûlée', value: area !== undefined ? `${n0(area)} ha` : '—', sub: horizon === null ? 'fin de la simulation' : `à ${fmtElapsed(horizon)}` },
    {
      label: 'Vitesse de tête',
      value: ros.length ? `${n0(ros.reduce((a, b) => a + b, 0) / ros.length)} m/min` : '—',
      sub: ros.length ? `max ${n0(Math.max(...ros))}${dir !== undefined ? ` · cap ${n0(dir)}°` : ''}` : '',
    },
    {
      label: 'Bâtiments en lisière atteints',
      value: n0(innerTotal),
      sub: `dont ${n0(inner.filter((f) => (f.eta_min ?? 1) <= 0).reduce((a, f) => a + buildings(f), 0))} dès H+0`,
      tone: innerTotal > 0 ? 'critical' : undefined,
    },
    {
      label: 'Routes coupées',
      value: n0(roads.length),
      sub: `${n0(roads.filter((f) => (f.eta_min ?? 1) <= 0).length)} déjà coupées`,
      tone: roads.length > 0 ? 'medium' : undefined,
    },
    {
      label: 'ERP en retard d’évacuation',
      value: n0(lateErp.length),
      sub: lateErp.length ? lateErp.map((f) => f.title.split(/ \(| —/)[0]).slice(0, 2).join(', ') : 'aucun',
      tone: lateErp.length ? 'critical' : undefined,
    },
    {
      label: 'Sécheresse',
      value: dry ? (DRYNESS_FR[dry.class] ?? dry.class) : 'Inconnue',
      sub: dry ? `${dry.days_since_rain} j sans pluie · HR min ${n0(dry.rh_min)} %` : 'météo indisponible',
      tone: dry && (dry.class === 'extreme' || dry.class === 'high') ? 'accent' : undefined,
    },
  ]
}

/** Sensitive sites (ERP) the fire reaches before their evacuation window closes, most overdue first. */
export function lateErps(s: Situation): { name: string; lateMin: number }[] {
  return (s.exposure ?? [])
    .filter((f) => f.evac_window_min !== null && f.evac_window_min <= 0)
    .sort((a, b) => (a.evac_window_min ?? 0) - (b.evac_window_min ?? 0))
    .map((f) => ({ name: f.title.split(/ \(| —/)[0], lateMin: Math.round(-(f.evac_window_min ?? 0)) }))
}

const TOWARD = ['le nord', 'le nord-est', "l'est", 'le sud-est', 'le sud', 'le sud-ouest', "l'ouest", 'le nord-ouest']

/** One sentence on what the fire is doing within the window, from computed values only (no LLM). */
export function reading(s: Situation, horizon: number | null): string {
  const sp = s.spread
  const hours = horizon === null ? undefined : Math.max(1, Math.ceil(horizon / 60))
  const dir = (sp?.head_dir_deg ?? []).slice(0, hours).at(-1)
  const parts: string[] = []
  if (dir !== undefined) parts.push(`Le front avance vers ${TOWARD[Math.round((((dir % 360) + 360) % 360) / 45) % 8]} (cap ${n0(dir)}°).`)
  const ev = (sp?.events ?? []).filter((e) => horizon === null || e.hour * 60 <= horizon).sort((a, b) => a.hour - b.hour)
  const acc = ev.find((e) => e.kind === 'acceleration')
  if (acc) {
    const slow = ev.find((e) => e.kind !== 'acceleration' && e.hour > acc.hour)
    parts.push(`Il accélère à H+${acc.hour}${slow ? `, puis ralentit à H+${slow.hour}` : ''}.`)
  }
  const gusts = (s.weather?.gust_peaks ?? []).filter((g) => g.time_min >= 0 && (horizon === null || g.time_min <= horizon))
  if (gusts.length) parts.push(`Rafales jusqu'à ${Math.max(...gusts.map((g) => g.gust_kmh)).toLocaleString('fr-FR')} km/h.`)
  return parts.join(' ')
}

/** Upcoming events after t0, earliest first: spread changes, the first gust peaks, wind shifts, sunset. */
export function deadlines(s: Situation, t0: string | undefined, horizon: number | null, max = 6): { when: string; what: string }[] {
  const out: { t: number; when: string; what: string }[] = []
  for (const e of s.spread?.events ?? []) {
    const what = e.kind === 'acceleration' ? `Accélération du front (+${n0(e.value)} %)` : `Ralentissement du front (−${n0(e.value)} %)`
    out.push({ t: e.hour * 60, when: `H+${e.hour}`, what })
  }
  for (const g of (s.weather?.gust_peaks ?? []).filter((g) => g.time_min >= 0).slice(0, 2)) {
    out.push({ t: g.time_min, when: fmtElapsed(g.time_min), what: `Pic de rafale ${g.gust_kmh.toLocaleString('fr-FR')} km/h` })
  }
  for (const w of s.weather?.wind_shifts ?? []) {
    out.push({ t: w.time_min, when: fmtElapsed(w.time_min), what: `Bascule de vent (${n0(w.from_deg)}° → ${n0(w.to_deg)}°)` })
  }
  const sunset = s.weather?.sunset_local
  if (sunset && t0) {
    // sunset_local has no offset: read it in t0's offset (the incident's time zone), not the browser's
    const offset = /[+-]\d\d:\d\d$|Z$/.exec(t0)?.[0] ?? ''
    const t = (new Date(/[+-]\d\d:\d\d$|Z$/.test(sunset) ? sunset : sunset + offset).getTime() - new Date(t0).getTime()) / 60_000
    if (Number.isFinite(t) && t >= 0) out.push({ t, when: sunset.slice(11, 16).replace(':', 'h'), what: 'Coucher du soleil' })
  }
  return out
    .filter((e) => horizon === null || e.t <= horizon)
    .sort((a, b) => a.t - b.t)
    .slice(0, max)
    .map(({ when, what }) => ({ when, what }))
}
