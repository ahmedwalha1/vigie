import { useMemo } from 'react'
import { AlertTriangle, ArrowUpRight, CalendarClock, Compass, Flame, Gauge, Home, Route, Target } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { Brief, Situation } from '../../api/types'
import type { Page } from '../../components/Sidebar'
import { allFindings, buckets, deadlines, inWindow, kpis, lateErps, reading } from '../../lib/summary'

interface Props {
  situation: Situation | null
  t0: string | undefined
  horizon: number | null
  briefs: Brief[]
  onGo: (p: Page) => void
}

const KPI_ICON: [string, LucideIcon][] = [['Surface', Flame], ['Vitesse', Gauge], ['Bâtiments', Home], ['Routes', Route]]

const fr = (n: number) => n.toLocaleString('fr-FR').replace(/ /g, ' ')

/** Dashboard cards around the map, fitting one screen; all computed from situation.json (no LLM). Grid areas in dashboard.css. */
export function Dashboard({ situation, t0, horizon, onGo }: Props) {
  const d = useMemo(() => {
    if (!situation) return null
    const all = inWindow(allFindings(situation), horizon)
    return {
      figures: kpis(situation, all, horizon).filter((x) => !x.label.startsWith('ERP') && x.label !== 'Sécheresse'),
      late: lateErps(situation),
      next: deadlines(situation, t0, horizon, 6),
      buckets: buckets(all),
      sentence: reading(situation, horizon),
    }
  }, [situation, t0, horizon])
  if (!situation || !d) return <div className="card d-kpis empty">Situation en cours de calcul…</div>
  const reached = d.buckets.reduce((a, b) => a + b.count, 0)

  return (
    <>
      {d.late.length > 0 && (
        <div className="d-alert" role="note">
          <AlertTriangle size={18} aria-hidden />
          <b>{d.late.length} ERP en retard d'évacuation</b>
          <span>
            {d.late
              .slice(0, 2)
              .map((e) => `${e.name} : fenêtre dépassée de ${e.lateMin} min`)
              .join(' · ')}
          </span>
        </div>
      )}

      <div className="d-kpis">
        {d.figures.map((k, i) => {
          const value = k.value.replace(/ /g, ' ') // Geist draws the narrow no-break space almost invisibly
          const m = /^(.*\d)\s(ha|m\/min)$/.exec(value)
          const toFindings = k.label.startsWith('Bâtiments') || k.label.startsWith('Routes')
          const Icon = KPI_ICON.find(([p]) => k.label.startsWith(p))?.[1]
          return (
            <section key={k.label} className={`card d-kpi${i === 0 ? ' hero' : ''}`}>
              <header>
                <h3>
                  {Icon && (
                    <span className="d-kpi-ic" aria-hidden>
                      <Icon size={16} />
                    </span>
                  )}
                  {k.label}
                </h3>
                {toFindings && (
                  <button className="round" onClick={() => onGo('findings')} aria-label={`Voir les constats : ${k.label}`} title="Voir les constats">
                    <ArrowUpRight size={14} />
                  </button>
                )}
              </header>
              <div className="d-kpi-row">
                <p className="d-kpi-v">
                  {m ? m[1] : value}
                  {m && <small>{m[2]}</small>}
                </p>
                <p className="d-kpi-s">{k.sub}</p>
              </div>
            </section>
          )
        })}
      </div>

      <aside className="d-side">
        <section className="card d-next">
          <h3 className="d-title">
            <Compass size={17} aria-hidden />
            Lecture de la situation
          </h3>
          <p className="d-sentence">{d.sentence || 'Pas assez de données pour résumer la propagation.'}</p>
          <h3 className="d-title">
            <CalendarClock size={17} aria-hidden />
            Prochaines échéances
          </h3>
          {d.next.length ? (
            <ol className="d-list">
              {d.next.map((e) => (
                <li key={e.when + e.what}>
                  <span className="d-time">{e.when}</span>
                  <span>{e.what}</span>
                </li>
              ))}
            </ol>
          ) : (
            <p className="muted">Aucune échéance dans la fenêtre d'analyse.</p>
          )}
        </section>

        <section className="card d-reach">
          <header className="card-h">
            <h3 className="d-title">
              <Target size={17} aria-hidden />
              Ce que le feu atteint
            </h3>
            <button className="pill sm" onClick={() => onGo('findings')}>
              Constats
            </button>
          </header>
          <div className="d-bar" aria-hidden>
            {d.buckets.map((b) => (
              <span key={b.label} className={b.tone} style={{ flexGrow: Math.max(b.count, reached / 60) }} />
            ))}
          </div>
          <ul className="d-reach-rows">
            {d.buckets.map((b) => (
              <li key={b.label} title={b.kinds}>
                <span className={`sym ${b.tone}`} aria-hidden />
                <span className="lab">{b.label}</span>
                <b>{fr(b.count)}</b>
              </li>
            ))}
          </ul>
        </section>
      </aside>
    </>
  )
}
