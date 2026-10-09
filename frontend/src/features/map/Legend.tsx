import { Info } from 'lucide-react'

interface Props {
  enabled: Record<string, boolean>
  durationH: number
}

const Sw = ({ color, round }: { color: string; round?: boolean }) => (
  <span className={`swatch${round ? ' round' : ''}`} style={{ background: color }} />
)

const Badge = ({ color, children }: { color: string; children: React.ReactNode }) => (
  <span className="legend-badge" style={{ background: color }}>
    <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      {children}
    </svg>
  </span>
)
const HouseIcon = ({ color }: { color: string }) => (
  <Badge color={color}>
    <path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8" />
    <path d="M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
  </Badge>
)
const SiteIcon = ({ color }: { color: string }) => (
  <Badge color={color}>
    <path d="M10 18v-7M14 18v-7M18 18v-7M6 18v-7M3 22h18M12 2 3.5 6h17z" />
  </Badge>
)
const StationIcon = () => (
  <Badge color="#551530">
    <path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z" />
  </Badge>
)
const RoadIcon = ({ color }: { color: string }) => (
  <Badge color={color}>
    <path d="M7 21 10 3M17 21 14 3M12 5v3M12 11v3M12 17v3M3 3l18 18" />
  </Badge>
)

export function Legend({ enabled, durationH }: Props) {
  const on = (id: string) => !!enabled[id]
  const dh = Math.round(durationH)
  return (
    <details className="map-card legend" open>
      <summary>
        <Info size={16} /> Légende
      </summary>
      <div className="legend-body">
        {on('polygons') && (
          <>
            <h5>Périmètre du feu</h5>
            <div className="ramp" style={{ background: 'linear-gradient(90deg,#ffe45e,#ff9a3c,#ff453a,#d6249f,#8f2a5a)' }} />
            <div className="ramp-labels">
              <span>H+0</span>
              <span>H+{dh} h</span>
            </div>
          </>
        )}
        {(on('buildings') || on('sites') || on('power') || on('gas')) && (
          <>
            <h5>Bâtiments, sites, réseaux</h5>
            {on('buildings') && (
              <>
                <div><HouseIcon color="#e5262b" />Bâtiment atteint (zoom ≥ 15)</div>
                <div><HouseIcon color="#f28a1a" />Bâtiment atteint dans l'heure</div>
                <div><HouseIcon color="#e8b400" />Bâtiment atteint dans les 3 h</div>
              </>
            )}
            {on('sites') && <div><SiteIcon color="#e5262b" />Site sensible (rouge : atteint)</div>}
            <div><Sw color="#ff3b30" round />Atteint à l'heure affichée</div>
            <div><Sw color="#ff9a3c" round />Atteint dans l'heure</div>
            <div><Sw color="#ffd23c" round />Atteint dans les 3 h</div>
            <div><Sw color="#9bd0ff" round />Atteint plus tard</div>
            <div><Sw color="#8fb4e3" round />Jamais atteint</div>
          </>
        )}
        {on('roads') && (
          <>
            <h5>Routes</h5>
            <div><Sw color="#f4f1e8" />Praticable</div>
            <div><Sw color="#ff3b30" />Coupée par le feu</div>
            <div><RoadIcon color="#e5262b" />Axe principal coupé</div>
            <div><RoadIcon color="#f28a1a" />Axe principal coupé dans l'heure</div>
          </>
        )}
        {on('toa') && (
          <>
            <h5>Heure d'arrivée</h5>
            <div className="ramp" style={{ background: 'linear-gradient(90deg,#ffe45e,#ff9a3c,#e5484d,#b5179e,#551530)' }} />
            <div className="ramp-labels">
              <span>H+0</span>
              <span>H+{dh} h</span>
            </div>
          </>
        )}
        {on('fuel') && (
          <>
            <h5>Combustible</h5>
            <div><Sw color="#166534" />Conifères / pin</div>
            <div><Sw color="#84cc16" />Feuillus</div>
            <div><Sw color="#34a064" />Mixte</div>
            <div><Sw color="#caa228" />Garrigue / maquis</div>
            <div><Sw color="#f0e082" />Herbe</div>
          </>
        )}
        {on('slope') && (
          <>
            <h5>Pente</h5>
            <div className="ramp" style={{ background: 'linear-gradient(90deg,#ffffb2,#fd8d3c,#bd0026,#500014)' }} />
            <div className="ramp-labels">
              <span>5°</span>
              <span>50°</span>
            </div>
          </>
        )}
        {on('wui') && <div style={{ marginTop: 6 }}><Sw color="#e11d8a" />Interface habitat-forêt</div>}
        {on('water') && <div style={{ marginTop: 6 }}><Sw color="#4aa3ff" />Eau</div>}
        {on('fire_stations') && <div style={{ marginTop: 6 }}><StationIcon />Caserne de pompiers</div>}
        {(on('buildings') || on('sites') || on('fire_stations')) && <div className="muted" style={{ marginTop: 6 }}>Les pastilles numérotées regroupent plusieurs éléments : cliquez pour zoomer.</div>}
      </div>
    </details>
  )
}
