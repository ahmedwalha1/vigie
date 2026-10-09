import { useMemo, useState } from 'react'
import { AlertOctagon, AlertTriangle, Droplet, Home, Info, Landmark, Mountain, Route, Signpost, Split, TriangleAlert, Trees, Wind, Zap } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { Finding, Severity } from '../../api/types'
import { SEVERITY_LABEL, fmtEta } from '../../lib/format'

interface Props {
  findings: Finding[]
  dataGaps: string[]
  selected: Finding | null
  onSelect: (f: Finding) => void
}

const ICON = { critical: AlertOctagon, high: TriangleAlert, medium: AlertTriangle, low: Info } as const
/** What each finding is about, shown as an icon + a plain-language label. */
function subject(f: Finding): { Icon: LucideIcon; label: string } {
  if (f.id.startsWith('exp:wui')) return { Icon: Home, label: 'Habitations' }
  if (f.id.startsWith('exp:site') || /^exp:(site|erp)/.test(f.id)) return { Icon: Landmark, label: 'Site sensible' }
  switch (f.kind) {
    case 'exposure':
      return { Icon: Home, label: 'Bâtiments' }
    case 'road_cut':
      return { Icon: Route, label: 'Route coupée' }
    case 'dead_end':
      return { Icon: Split, label: 'Cul-de-sac' }
    case 'single_access':
      return { Icon: Signpost, label: 'Accès unique' }
    case 'hazard':
      return { Icon: Zap, label: 'Danger' }
    case 'water_gap':
      return { Icon: Droplet, label: 'Eau' }
    case 'weather_event':
      return { Icon: Wind, label: 'Météo' }
    case 'thalweg':
    case 'ridge':
      return { Icon: Mountain, label: 'Relief' }
    case 'fuel_break':
      return { Icon: Trees, label: 'Végétation' }
    default:
      return { Icon: Info, label: 'Information' }
  }
}

const ORDER: Severity[] = ['critical', 'high', 'medium', 'low']

export function FindingsTab({ findings, selected, onSelect }: Props) {
  const [filter, setFilter] = useState<Severity | null>(null)
  const counts = useMemo(() => {
    const c: Record<Severity, number> = { critical: 0, high: 0, medium: 0, low: 0 }
    findings.forEach((f) => (c[f.severity] += 1))
    return c
  }, [findings])
  const shown = filter ? findings.filter((f) => f.severity === filter) : findings

  return (
    <div className="scroll">
      <div className="summary" role="group" aria-label="Filtrer par gravité">
        {ORDER.map((s) => (
          <button key={s} className="chip" aria-pressed={filter === s} onClick={() => setFilter(filter === s ? null : s)}>
            {SEVERITY_LABEL[s]} · {counts[s]}
          </button>
        ))}
      </div>
      {shown.length === 0 ? (
        <div className="empty">Aucun constat.</div>
      ) : (
        shown.map((f) => {
          const Icon = ICON[f.severity]
          const { Icon: SubjectIcon, label } = subject(f)
          return (
            <button key={f.id} className={`finding ${f.severity}`} aria-current={selected?.id === f.id} onClick={() => onSelect(f)}>
              <div className="row">
                <span className="subject-icon" aria-hidden>
                  <SubjectIcon size={18} />
                </span>
                <span className="subject-label">{label}</span>
                <span className={`sev ${f.severity}`}>
                  <Icon size={13} /> {SEVERITY_LABEL[f.severity]}
                </span>
                <span className="mono" style={{ color: 'var(--accent)', fontWeight: 700 }}>
                  {fmtEta(f.eta_min)}
                </span>
              </div>
              <div className="title">{f.title}</div>
              {f.evac_window_min !== null && (
                <div className="muted" style={{ fontSize: 12 }}>
                  Fenêtre d'évacuation : {Math.round(f.evac_window_min)} min
                  {f.evac_window_min <= 0 ? ' (dépassée)' : ''}
                </div>
              )}
              {f.doctrine.length > 0 && (
                <div style={{ display: 'flex', gap: 4, marginTop: 6, flexWrap: 'wrap' }}>
                  {f.doctrine.map((c) => (
                    <span key={c} className="cite">
                      {c}
                    </span>
                  ))}
                </div>
              )}
            </button>
          )
        })
      )}
    </div>
  )
}
