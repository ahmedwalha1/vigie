import { useEffect, useState } from 'react'
import { api } from '../../api/client'
import type { Brief, DoctrineCard, DoctrineReport } from '../../api/types'

interface Props {
  incidentId: string
  briefs: Brief[]
}

/** What the doctrine says about this situation: rule cards matched by code, then the passages retrieved for the brief. */
export function DoctrineTab({ incidentId, briefs }: Props) {
  const [cards, setCards] = useState<DoctrineCard[] | null>(null)
  const [report, setReport] = useState<DoctrineReport | null>(null)
  const [error, setError] = useState('')
  const [onlyReviewed, setOnlyReviewed] = useState(false)

  useEffect(() => {
    setError('')
    api.cards(incidentId).then((r) => setCards(r.cards)).catch((e: Error) => setError(e.message))
  }, [incidentId])
  // passages exist once a brief has been generated for this incident
  useEffect(() => {
    api.doctrine(incidentId).then(setReport).catch(() => setReport(null))
  }, [incidentId, briefs.length])

  const shown = (cards ?? []).filter((c) => !onlyReviewed || c.reviewed)
  const applying = shown.filter((c) => c.applies)
  const unknown = shown.filter((c) => !c.applies)
  return (
    <div className="scroll">
      {error && <div className="notice error">{error}</div>}
      <div className="summary">
        <button className="chip" aria-pressed={onlyReviewed} onClick={() => setOnlyReviewed(!onlyReviewed)}>
          Fiches relues seulement
        </button>
      </div>
      <h3 className="dtitle">Règles qui s'appliquent · {applying.length}</h3>
      {cards && applying.length === 0 && <div className="empty">Aucune règle déclenchée par les données disponibles.</div>}
      {applying.map((c) => (
        <div key={c.id} className="finding dcard">
          <div>
            <span className="cite">{c.citation_id}</span> <strong>{c.statement}</strong>
          </div>
          {c.why && <div className="dmeta">Déclenché par : {c.why}</div>}
          <blockquote className="dquote">« {c.quote} »</blockquote>
          {c.action && <div className="dmeta">Piste d'action (relue) : {c.action}</div>}
          <div className="dmeta">
            {c.doc} p.{c.page} {!c.reviewed && <span className="chip">fiche non relue</span>}
          </div>
        </div>
      ))}
      {unknown.length > 0 && (
        <>
          <h3 className="dtitle">À vérifier sur le terrain · {unknown.length}</h3>
          {unknown.map((c) => (
            <div key={c.id} className="finding dcard">
              <div>
                <span className="cite">{c.citation_id}</span> {c.statement}
              </div>
              <div className="dmeta">Données manquantes : {c.missing.join(', ') || 'à préciser'}</div>
              <div className="dmeta">
                {c.doc} p.{c.page} {!c.reviewed && <span className="chip">fiche non relue</span>}
              </div>
            </div>
          ))}
        </>
      )}
      <h3 className="dtitle">Extraits cités dans la note · {report?.passages.length ?? 0}</h3>
      {!report?.passages.length && <div className="empty">Générez la note SAOIECL pour récupérer les extraits de doctrine.</div>}
      {report?.passages.map((p) => (
        <div key={p.citation_id} className="finding dcard">
          <div>
            <span className="cite">{p.citation_id}</span> <strong>{p.title}</strong>
          </div>
          <div className="dmeta">{p.section}</div>
          <blockquote className="dquote">{p.text}</blockquote>
          <div className="dmeta">Requête : {p.query}</div>
        </div>
      ))}
    </div>
  )
}
