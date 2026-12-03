import { useMemo, useState } from 'react'
import { Droplet, Home, Info, Landmark, Mountain, Route, Signpost, Split, Trees, Wind, Zap } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { Finding, Severity } from '../../api/types'
import { SEVERITY_LABEL, fmtEta } from '../../lib/format'

interface Props {
  findings: Finding[]
  dataGaps: string[]
  selected: Finding | null
  onSelect: (f: Finding) => void
}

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
            <span className={`dot ${s}`} aria-hidden /> {SEVERITY_LABEL[s]} · {counts[s]}
          </button>
        ))}
      </div>
      {shown.length === 0 ? (
        <div className="empty">Aucun constat.</div>
      ) : (
        shown.map((f) => {
          const { Icon: SubjectIcon, label } = subject(f)
          return (
            <button key={f.id} className="finding" aria-current={selected?.id === f.id} onClick={() => onSelect(f)}>
              <span className={`dot ${f.severity}`} title={SEVERITY_LABEL[f.severity]} aria-label={SEVERITY_LABEL[f.severity]} />
              <span className="finding-main">
                <span className="finding-title">{f.title}</span>
                <span className="finding-meta">
                  <SubjectIcon size={13} aria-hidden /> {label}
                  {f.evac_window_min !== null && (
                    <span className={f.evac_window_min <= 0 ? 'late' : undefined}>
                      · évacuation {f.evac_window_min <= 0 ? `dépassée (${Math.round(f.evac_window_min)} min)` : `${Math.round(f.evac_window_min)} min`}
                    </span>
                  )}
                  {f.doctrine.map((c) => (
                    <span key={c} className="cite">
                      {c}
                    </span>
                  ))}
                </span>
              </span>
              <span className="mono finding-eta">{fmtEta(f.eta_min)}</span>
            </button>
          )
        })
      )}
    </div>
  )
}
