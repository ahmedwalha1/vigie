/** "H+2 h 15" style label for minutes since t0. */
export function fmtElapsed(min: number): string {
  const m = Math.round(min)
  const h = Math.floor(m / 60)
  const r = m % 60
  return h === 0 ? `H+${r} min` : r === 0 ? `H+${h} h` : `H+${h} h ${String(r).padStart(2, '0')}`
}

/** Wall-clock time (local) of t0 + minutes, e.g. "14h35". */
export function fmtClock(t0: string | undefined, min: number): string {
  if (!t0) return ''
  const d = new Date(new Date(t0).getTime() + min * 60_000)
  if (Number.isNaN(d.getTime())) return ''
  return `${String(d.getHours()).padStart(2, '0')}h${String(d.getMinutes()).padStart(2, '0')}`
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
