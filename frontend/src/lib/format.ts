/** "H+2 h 15" style label for minutes since t0. */
export function fmtElapsed(min: number): string {
  const m = Math.round(min)
  const h = Math.floor(m / 60)
  const r = m % 60
  return h === 0 ? `H+${r} min` : r === 0 ? `H+${h} h` : `H+${h} h ${String(r).padStart(2, '0')}`
}

/** t0 + minutes as a Date shifted to the incident's own UTC offset (read it with getUTC*), not the browser's. */
function atIncidentClock(t0: string, min: number): Date | null {
  const m = /([+-])(\d\d):(\d\d)$/.exec(t0)
  const offsetMin = m ? (m[1] === '-' ? -1 : 1) * (Number(m[2]) * 60 + Number(m[3])) : 0
  const d = new Date(new Date(t0).getTime() + (min + offsetMin) * 60_000)
  return Number.isNaN(d.getTime()) ? null : d
}

const p2 = (n: number) => String(n).padStart(2, '0')

/** Wall-clock time at the incident of t0 + minutes, e.g. "14h35". */
export function fmtClock(t0: string | undefined, min: number): string {
  const d = t0 ? atIncidentClock(t0, min) : null
  return d ? `${p2(d.getUTCHours())}h${p2(d.getUTCMinutes())}` : ''
}

/** t0 as "05/08/2025 16:16", in the incident's time zone. */
export function fmtT0(t0: string): string {
  const d = atIncidentClock(t0, 0)
  return d ? `${p2(d.getUTCDate())}/${p2(d.getUTCMonth() + 1)}/${d.getUTCFullYear()} ${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())}` : ''
}

export function fmtEta(min: number | null | undefined): string {
  if (min === null || min === undefined) return 'non atteint'
  if (min <= 0) return 'déjà atteint'
  return fmtElapsed(min)
}

export const SEVERITY_LABEL: Record<string, string> = {
  critical: 'Critique',
  high: 'Élevé',
  medium: 'Moyen',
  low: 'Faible',
}

/** Geodesic circle as a GeoJSON polygon (for the chat focus area). */
export function circlePolygon(lon: number, lat: number, radiusM: number, steps = 64): number[][] {
  const out: number[][] = []
  const dLat = radiusM / 111_320
  const dLon = radiusM / (111_320 * Math.cos((lat * Math.PI) / 180))
  for (let i = 0; i <= steps; i++) {
    const a = (i / steps) * 2 * Math.PI
    out.push([lon + dLon * Math.cos(a), lat + dLat * Math.sin(a)])
  }
  return out
}

/** First [lon, lat] found in a (possibly nested) GeoJSON coordinates value. */
export function firstLonLat(coords: unknown): [number, number] | null {
  if (!Array.isArray(coords)) return null
  if (typeof coords[0] === 'number' && typeof coords[1] === 'number') return [coords[0], coords[1]]
  for (const c of coords) {
    const r = firstLonLat(c)
    if (r) return r
  }
  return null
}
