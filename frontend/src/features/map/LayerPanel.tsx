import { ChevronLeft, Droplets, Flame, Fuel, Home, Landmark, Layers, Mountain, Route, Siren, Sun, Timer, TreePine, Trees, Zap } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { LayerInfo } from '../../api/types'
import { BASEMAPS, type BasemapId } from './basemaps'

interface Props {
  open: boolean
  onOpen: (open: boolean) => void
  layers: LayerInfo[]
  enabled: Record<string, boolean>
  onToggle: (id: string) => void
  basemap: BasemapId
  onBasemap: (b: BasemapId) => void
  brightness: number
  onBrightness: (pct: number) => void
}

const ICONS: Record<string, LucideIcon> = {
  polygons: Flame,
  toa: Timer,
  buildings: Home,
  sites: Landmark,
  wui: TreePine,
  roads: Route,
  water: Droplets,
  power: Zap,
  gas: Fuel,
  fire_stations: Siren,
  fuel: Trees,
  slope: Mountain,
}
const ZOOM_HINT: Record<string, string> = { buildings: 'tous dès le zoom 12', wui: 'dès le zoom 11', water: 'dès le zoom 10' }
const GROUP_ORDER = ['Simulation', 'Enjeux', 'Réseau', 'Dangers', 'Terrain']
const BASEMAP_TONE: Record<BasemapId, string> = {
  ign: 'linear-gradient(135deg,#1f3a22,#5b6b3a)',
  esri: 'linear-gradient(135deg,#243b2a,#7d6f4a)',
  plan: 'linear-gradient(135deg,#e9e4d6,#c9d8c0)',
}

export function LayerPanel({ open, onOpen, layers, enabled, onToggle, basemap, onBasemap, brightness, onBrightness }: Props) {
  const active = layers.filter((l) => l.available && enabled[l.id]).length
  return (
    <>
      <button className={`drawer-tab${open ? ' hidden' : ''}`} onClick={() => onOpen(true)} aria-label="Ouvrir le panneau des couches">
        <Layers size={18} />
        <span>Couches</span>
        {active > 0 && <b>{active}</b>}
      </button>
      <aside className={`drawer${open ? ' open' : ''}`} aria-label="Couches de la carte" aria-hidden={!open}>
        <header className="drawer-head">
          <Layers size={18} />
          <h3>Couches</h3>
          <span className="drawer-count">{active} active{active > 1 ? 's' : ''}</span>
          <button className="icon-btn" onClick={() => onOpen(false)} aria-label="Replier le panneau">
            <ChevronLeft size={18} />
          </button>
        </header>
        <div className="drawer-scroll">
          <section className="drawer-section">
            <h4>Fond de carte</h4>
            <div className="basemap-grid" role="group" aria-label="Fond de carte">
              {BASEMAPS.map((b) => (
                <button key={b.id} className="basemap-tile" aria-pressed={basemap === b.id} onClick={() => onBasemap(b.id)}>
                  <span className="basemap-swatch" style={{ background: BASEMAP_TONE[b.id] }} />
                  {b.label.replace('Satellite ', 'Sat. ')}
                </button>
              ))}
            </div>
            <label className="lum">
              <span className="lum-row">
                <Sun size={14} /> Luminosité du fond
                <output>{brightness} %</output>
              </span>
              <input type="range" min={20} max={100} step={5} value={brightness} onChange={(e) => onBrightness(Number(e.target.value))} aria-valuetext={`${brightness} pour cent`} />
            </label>
          </section>
          {GROUP_ORDER.map((g) => {
            const items = layers.filter((l) => l.group === g)
            if (!items.length) return null
            return (
              <section className="drawer-section" key={g}>
                <h4>{g}</h4>
                {items.map((l) => {
                  const Icon = ICONS[l.id] ?? Layers
                  const on = !!enabled[l.id] && l.available
                  return (
                    <label key={l.id} className={`layer-item${on ? ' on' : ''}${l.available ? '' : ' off'}`} title={l.available ? undefined : 'Données non construites pour ce département'}>
                      <span className="layer-ico">
                        <Icon size={16} />
                      </span>
                      <span className="layer-name">
                        {l.label}
                        {!l.available ? <small>indisponible</small> : ZOOM_HINT[l.id] ? <small>{ZOOM_HINT[l.id]}</small> : null}
                      </span>
                      <input type="checkbox" className="switch" checked={on} disabled={!l.available} onChange={() => onToggle(l.id)} />
                    </label>
                  )
                })}
              </section>
            )
          })}
        </div>
      </aside>
    </>
  )
}
