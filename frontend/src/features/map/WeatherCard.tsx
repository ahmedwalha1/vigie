import { useState } from 'react'
import { ChevronDown, ChevronUp, Droplets, RefreshCw, Sunset, Thermometer, Wind } from 'lucide-react'
import type { Weather } from '../../api/types'
import { fmtElapsed } from '../../lib/format'

const CARDINALS = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSO', 'SO', 'OSO', 'O', 'ONO', 'NO', 'NNO']
const cardinal = (deg: number) => CARDINALS[Math.round((((deg % 360) + 360) % 360) / 22.5) % 16]
const DRYNESS: Record<string, string> = { low: 'faible', moderate: 'modérée', high: 'élevée', extreme: 'extrême' }
const hhmm = (iso: string) => iso.slice(11, 16).replace(':', 'h')

interface Props {
  weather: Weather | undefined
  timeMin: number
  /** Refetch weather and rebuild the situation (FR-63); disabled while a build runs. */
  onRefresh: () => void
  refreshing: boolean
  /** Shown inside the map's layer panel ("Météo"): always open, no floating chip. */
  inline?: boolean
}

function RefreshButton({ onRefresh, refreshing }: Pick<Props, 'onRefresh' | 'refreshing'>) {
  return (
    <button className="btn wx-refresh" onClick={onRefresh} disabled={refreshing}>
      <RefreshCw size={12} /> {refreshing ? 'Actualisation…' : 'Actualiser la météo'}
    </button>
  )
}

function Chart({ hours, now }: { hours: Weather['hourly']; now: number }) {
  const W = 330
  const H = 96
  const t0 = hours[0].t_min
  const t1 = hours[hours.length - 1].t_min
  const maxV = Math.max(40, ...hours.map((h) => h.gust_kmh)) * 1.1
  const x = (t: number) => 6 + ((t - t0) / Math.max(1, t1 - t0)) * (W - 12)
  const y = (v: number) => H - 14 - (v / maxV) * (H - 24)
  const line = (key: 'wind_kmh' | 'gust_kmh') => hours.map((h) => `${x(h.t_min).toFixed(1)},${y(h[key]).toFixed(1)}`).join(' ')
  const xn = x(Math.min(Math.max(now, t0), t1))
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Vent et rafales sur la période simulée">
      <polyline points={line('gust_kmh')} fill="none" stroke="var(--critical)" strokeWidth="1.6" strokeDasharray="4 3" />
      <polyline points={line('wind_kmh')} fill="none" stroke="var(--primary)" strokeWidth="2.2" />
      <line x1={xn} x2={xn} y1="4" y2={H - 14} stroke="var(--accent)" strokeWidth="1.6" />
      {hours
        .filter((_, i) => i % 3 === 0)
        .map((h) => (
          <text key={h.t_min} x={x(h.t_min)} y={H - 2} fontSize="9" textAnchor="middle" fill="var(--text-muted)">
            {hhmm(h.datetime)}
          </text>
        ))}
      <text x="6" y="10" fontSize="9" fill="var(--text-muted)">
        km/h
      </text>
    </svg>
  )
}

export function WeatherCard({ weather, timeMin, onRefresh, refreshing, inline = false }: Props) {
  const [toggled, setOpen] = useState(false)
  const open = inline || toggled
  const shell = inline ? 'weather-inline' : 'map-card weather-card'
  const hours = weather?.hourly ?? []
  if (!hours.length) {
    return (
      <div className={shell}>
        <div className="wx-main muted">
          <Wind size={16} /> Météo indisponible
        </div>
        <div className="wx-detail">
          <RefreshButton onRefresh={onRefresh} refreshing={refreshing} />
        </div>
      </div>
    )
  }
  const cur = hours.reduce((a, b) => (Math.abs(b.t_min - timeMin) < Math.abs(a.t_min - timeMin) ? b : a))
  const dry = weather?.dryness
  const fetched = weather?.provenance?.fetched_at
  return (
    <div className={shell} aria-label="Météo">
      <button className="wx-main" onClick={() => setOpen(!toggled)} aria-expanded={open} disabled={inline}>
        <span className="wind-dial" title={`Vent de ${cardinal(cur.wind_dir_deg)} (${Math.round(cur.wind_dir_deg)}°) : souffle vers ${cardinal(cur.wind_dir_deg + 180)}`}>
          <svg viewBox="0 0 40 40" width="30" height="30" aria-hidden>
            <circle cx="20" cy="20" r="18" fill="none" stroke="var(--border)" strokeWidth="1.5" />
            <text x="20" y="8" fontSize="7" textAnchor="middle" fill="var(--text-muted)">
              N
            </text>
            <g transform={`rotate(${cur.wind_dir_deg + 180} 20 20)`}>
              <path d="M20 7 L26 24 L20 20 L14 24 Z" fill="var(--accent)" />
              <line x1="20" y1="20" x2="20" y2="33" stroke="var(--accent)" strokeWidth="2.5" strokeLinecap="round" />
            </g>
          </svg>
        </span>
        <span className="wx-text">
          <strong>
            {Math.round(cur.wind_kmh)} km/h <small>de {cardinal(cur.wind_dir_deg)}</small>
          </strong>
          <span>
            rafales {Math.round(cur.gust_kmh)} · <Thermometer size={12} /> {Math.round(cur.temp_c)} °C · <Droplets size={12} /> {Math.round(cur.rh_pct)} %
          </span>
        </span>
        {!inline && (open ? <ChevronUp size={16} /> : <ChevronDown size={16} />)}
      </button>
      {open && (
        <div className="wx-detail">
          <Chart hours={hours} now={timeMin} />
          <div className="wx-legend">
            <span><i style={{ background: 'var(--primary)' }} /> vent moyen</span>
            <span><i style={{ background: 'var(--critical)' }} /> rafales</span>
            <span><i style={{ background: 'var(--accent)' }} /> instant affiché ({fmtElapsed(timeMin)})</span>
          </div>
          <dl>
            {dry && (
              <>
                <dt>Sécheresse du combustible</dt>
                <dd>
                  {DRYNESS[dry.class] ?? dry.class} · {dry.days_since_rain} j sans pluie · HR min {Math.round(dry.rh_min)} %
                </dd>
              </>
            )}
            {weather?.sunset_local && (
              <>
                <dt>
                  <Sunset size={12} /> Coucher du soleil
                </dt>
                <dd>{hhmm(weather.sunset_local)}</dd>
              </>
            )}
            {weather?.wind_shifts && weather.wind_shifts.length > 0 && (
              <>
                <dt>Bascules de vent</dt>
                <dd>{weather.wind_shifts.map((s) => `${fmtElapsed(s.time_min)} (${Math.round(s.from_deg)}°→${Math.round(s.to_deg)}°)`).join(', ')}</dd>
              </>
            )}
            <dt>Source</dt>
            <dd>
              {weather?.provenance?.source}
              {weather?.provenance?.model ? ` · ${weather.provenance.model}` : ''}
              {fetched ? ` · récupérée le ${new Date(fetched).toLocaleString('fr-FR')}` : ''}
            </dd>
          </dl>
          <RefreshButton onRefresh={onRefresh} refreshing={refreshing} />
        </div>
      )}
    </div>
  )
}
