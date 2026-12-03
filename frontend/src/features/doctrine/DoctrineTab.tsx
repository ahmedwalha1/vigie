import { useEffect, useState } from 'react'
import { BookOpen, CircleHelp, ScrollText } from 'lucide-react'
import { api } from '../../api/client'
import type { Brief, DoctrineCard, DoctrineReport } from '../../api/types'

interface Props {
  incidentId: string
  briefs: Brief[]
}

const docName = (file: string) => file.replace(/\.(pdf|docx?)$/i, '').replace(/[-_]+/g, ' ')

/** What the doctrine says about this situation: rule cards matched by code, then the passages cited in the note. */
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
    <div className="scroll doctrine">
      {error && <div className="notice error">{error}</div>}
      <p className="doc-intro">
        Règles de doctrine qui correspondent à la situation, reconnues par le code (sans IA), puis les extraits cités dans la note.
      </p>
      <button className="chip" aria-pressed={onlyReviewed} onClick={() => setOnlyReviewed(!onlyReviewed)}>
        Fiches relues seulement
      </button>

      <h2 className="eyebrow">
        <BookOpen size={13} aria-hidden /> Règles qui s'appliquent · {applying.length}
      </h2>
      {cards && applying.length === 0 && <div className="empty">Aucune règle déclenchée par les données disponibles.</div>}
      {applying.map((c) => (
        <article key={c.id} className="doc-card">
          <header>
            <span className="cite">{c.citation_id}</span>
            {!c.reviewed && <span className="doc-flag">fiche non relue</span>}
          </header>
          <h3>{c.statement}</h3>
          {c.why && (
            <p className="doc-why">
              <b>Pourquoi ici</b> {c.why}
            </p>
          )}
          <blockquote>« {c.quote} »</blockquote>
          {c.action && (
            <p className="doc-action">
              <b>Piste d'action</b> {c.action}
            </p>
          )}
          <footer>
            {docName(c.doc)} · p. {c.page}
          </footer>
        </article>
      ))}

      {unknown.length > 0 && (
        <>
          <h2 className="eyebrow">
            <CircleHelp size={13} aria-hidden /> À vérifier sur le terrain · {unknown.length}
          </h2>
          {unknown.map((c) => (
            <article key={c.id} className="doc-card muted-card">
              <header>
                <span className="cite">{c.citation_id}</span>
              </header>
              <h3>{c.statement}</h3>
              <p className="doc-why">
                <b>Il manque</b> {c.missing.join(', ') || 'à préciser'}
              </p>
              <footer>
                {docName(c.doc)} · p. {c.page}
              </footer>
            </article>
          ))}
        </>
      )}

      <h2 className="eyebrow">
        <ScrollText size={13} aria-hidden /> Extraits cités dans la note · {report?.passages.length ?? 0}
      </h2>
      {!report?.passages.length && <div className="empty">Les extraits apparaissent une fois la note pour le COS rédigée.</div>}
      {report?.passages.map((p) => (
        <article key={p.citation_id} className="doc-card">
          <header>
            <span className="cite">{p.citation_id}</span>
            <span className="doc-section">{p.section}</span>
          </header>
          <h3>{p.title}</h3>
          <details>
            <summary>
              <blockquote>{p.text}</blockquote>
            </summary>
          </details>
          <footer>{docName(p.source_file)}</footer>
        </article>
      ))}
    </div>
  )
}
