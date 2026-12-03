import { useMemo, useState } from 'react'
import { ChevronDown } from 'lucide-react'
import type { Finding, Situation } from '../../api/types'
import { fmtEta } from '../../lib/format'
import { allFindings, buckets, deadlines, inWindow, reading } from '../../lib/summary'

interface Props {
  situation: Situation | null
  t0: string | undefined
  horizon: number | null
  onSelect: (f: Finding) => void
}

/** First tab: what the fire does, what comes next, what it reaches, computed from situation.json (no LLM).
 *  The key figures and the late-ERP alert live in the band under the header. */
export function SummaryTab({ situation, t0, horizon, onSelect }: Props) {
  const [open, setOpen] = useState<string | null>(null)
  const data = useMemo(() => {
    if (!situation) return null
    const all = inWindow(allFindings(situation), horizon)
    return { sentence: reading(situation, horizon), next: deadlines(situation, t0, horizon, 8), buckets: buckets(all), total: all.length }
  }, [situation, t0, horizon])
  if (!data) return <div className="empty">Situation en cours de calcul…</div>

  return (
    <div className="scroll summary-tab">
      {data.sentence && (
        <section>
          <h2 className="eyebrow">En une phrase</h2>
          <p className="reading">{data.sentence}</p>
        </section>
      )}

      {data.next.length > 0 && (
        <section>
          <h2 className="eyebrow">Prochaines échéances</h2>
          <ol className="deadlines">
            {data.next.map((d) => (
              <li key={d.when + d.what}>
                <span className="mono">{d.when}</span>
                <span>{d.what}</span>
              </li>
            ))}
          </ol>
        </section>
      )}

      <section>
        <h2 className="eyebrow">
          Ce que le feu atteint <span className="muted">· mêmes symboles sur la carte</span>
        </h2>
        <div className="buckets">
          {data.buckets.map((b) => {
            const isOpen = open === b.label
            return (
              <div key={b.label} className="bucket">
                <button className="bucket-head" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : b.label)}>
                  <span className={`sym ${b.tone}`} aria-hidden />
                  <span className="bucket-label">{b.label}</span>
                  <span className="mono bucket-count">{b.count.toLocaleString('fr-FR')}</span>
                  <ChevronDown size={15} className="chev" aria-hidden />
                  {b.kinds && <span className="bucket-kinds">{b.kinds}</span>}
                </button>
                {isOpen && b.top.length > 0 && (
                  <ul className="bucket-items">
                    {b.top.map(({ finding: f, n }) => (
                      <li key={f.id}>
                        <button onClick={() => onSelect(f)} title="Voir sur la carte">
                          <span className="mono">{fmtEta(f.eta_min)}</span>
                          <span>
                            {f.title}
                            {n > 1 && <b className="times"> × {n}</b>}
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )
          })}
        </div>
      </section>
    </div>
  )
}
