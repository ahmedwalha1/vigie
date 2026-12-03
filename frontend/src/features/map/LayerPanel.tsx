import { useState, type ReactNode } from 'react'
import { Droplets, Flame, Fuel, Home, Landmark, Layers, Map as MapIcon, Mountain, Route, Siren, Sun, Timer, TreePine, Trees, Wind, X, Zap } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { LayerInfo } from '../../api/types'
import { BASEMAPS, type BasemapId } from './basemaps'

interface Props {
  layers: LayerInfo[]
  enabled: Record<string, boolean>
  onToggle: (id: string) => void
  basemap: BasemapId
  onBasemap: (b: BasemapId) => void
  brightness: number
  onBrightness: (pct: number) => void
  /** Content of the "Météo" item (the weather panel), shown like a layer group. */
  weather?: ReactNode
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
const ZOOM_HINT: Record<string, string> = { buildings: 'dès le zoom 12', wui: 'dès le zoom 11', water: 'dès le zoom 10' }
/** Rail order and icon of each catalog group; "Fond" is the basemap. */
const GROUPS: [string, LucideIcon][] = [['Fond', MapIcon], ['Simulation', Flame], ['Enjeux', Home], ['Réseau', Route], ['Dangers', Zap], ['Terrain', Mountain]]

/** Icon rail on the left of the map; a group opens a small panel with its layer switches. */
export function LayerPanel({ layers, enabled, onToggle, basemap, onBasemap, brightness, onBrightness, weather }: Props) {
  const [open, setOpen] = useState<string | null>(null)
  const groups = [...GROUPS.filter(([g]) => g === 'Fond' || layers.some((l) => l.group === g)), ...(weather ? ([['Météo', Wind]] as [string, LucideIcon][]) : [])]
  const items = layers.filter((l) => l.group === open)
  return (
    <>
      <nav className="rail" aria-label="Couches de la carte">
        {groups.map(([g, Icon]) => {
          const on = layers.filter((l) => l.group === g && l.available && enabled[l.id]).length
          return (
            <button key={g} className="rail-btn" aria-expanded={open === g} onClick={() => setOpen(open === g ? null : g)} title={g === 'Fond' ? 'Fond de carte' : g}>
              <Icon size={18} aria-hidden />
              <span>{g}</span>
              {on > 0 && <b aria-label={`${on} couche${on > 1 ? 's' : ''} affichée${on > 1 ? 's' : ''}`}>{on}</b>}
            </button>
          )
        })}
      </nav>
      {open && (
        <section className="flyout" aria-label={open === 'Fond' ? 'Fond de carte' : `Couches ${open}`}>
          <header>
            <h3>{open === 'Fond' ? 'Fond de carte' : open}</h3>
            <button className="icon-btn" onClick={() => setOpen(null)} aria-label="Fermer">
              <X size={16} />
            </button>
          </header>
          {open === 'Météo' ? (
            weather
          ) : open === 'Fond' ? (
            <>
              <div className="seg" role="group" aria-label="Fond de carte">
                {BASEMAPS.map((b) => (
                  <button key={b.id} aria-pressed={basemap === b.id} onClick={() => onBasemap(b.id)}>
                    {b.label.replace('Satellite ', 'Sat. ')}
                  </button>
                ))}
              </div>
              <label className="lum">
                <span>
                  <Sun size={14} aria-hidden /> Luminosité <output>{brightness} %</output>
                </span>
                <input type="range" min={20} max={100} step={5} value={brightness} onChange={(e) => onBrightness(Number(e.target.value))} aria-valuetext={`${brightness} pour cent`} />
              </label>
            </>
          ) : (
            items.map((l) => {
              const Icon = ICONS[l.id] ?? Layers
              const on = !!enabled[l.id] && l.available
              return (
                <label key={l.id} className={`layer-item${l.available ? '' : ' off'}`} title={l.available ? undefined : 'Données non construites pour ce département'}>
                  <Icon size={16} aria-hidden />
                  <span className="layer-name">
                    {l.label}
                    {!l.available ? <small>indisponible</small> : ZOOM_HINT[l.id] ? <small>{ZOOM_HINT[l.id]}</small> : null}
                  </span>
                  <input type="checkbox" className="switch" checked={on} disabled={!l.available} onChange={() => onToggle(l.id)} />
                </label>
              )
            })
          )}
        </section>
      )}
    </>
  )
}
