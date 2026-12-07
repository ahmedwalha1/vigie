import { useState } from 'react'
import { FileUp, Flame, Pencil, Trash2, X } from 'lucide-react'
import { api } from '../../api/client'
import type { Health, Incident, ValidationReport } from '../../api/types'
import { deptLabel } from '../../lib/departements'

interface Props {
  incidents: Incident[]
  health: Health | null
  activeId: string | null
  /** `horizonMin`: analysis window chosen when creating (minutes; null = whole simulation). */
  onSelect: (id: string, horizonMin?: number | null) => void
  onChanged: () => void
  onClose: () => void
  /** Open on the creation form even when fires exist. */
  startNew?: boolean
}

export function IncidentModal({ incidents, health, activeId, onSelect, onChanged, onClose, startNew }: Props) {
  const [tab, setTab] = useState<'list' | 'new'>(incidents.length && !startNew ? 'list' : 'new')
  const [name, setName] = useState('')
  const [t0, setT0] = useState('')
  const [hours, setHours] = useState('12')
  const [analysis, setAnalysis] = useState('all') // hour of analysis, chosen with the polygons
  const nHours = Math.max(1, Math.ceil(Number(hours) || 1))
  const [file, setFile] = useState<File | null>(null)
  const [report, setReport] = useState<ValidationReport | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const form = (f: File | null = file, when: string = t0) => {
    const fd = new FormData()
    if (f) fd.append('file', f)
    if (when) fd.append('t0', new Date(when).toISOString())
    if (hours) fd.append('duration_min', String(Number(hours) * 60))
    return fd
  }

  const revalidate = async (f: File | null, when: string) => {
    if (!f) return
    setReport(null)
    setError('')
    try {
      setReport(await api.validate(form(f, when)))
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const pick = async (f: File | undefined) => {
    if (!f) return
    setFile(f)
    if (!name) setName(f.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' '))
    await revalidate(f, t0)
  }

  const deptCode = report?.departement ?? null
  const deptReady = deptCode ? (health?.cached_departements ?? []).includes(deptCode) : false

  const create = async () => {
    if (!file || !name.trim()) return
    setBusy(true)
    setError('')
    try {
      const fd = form()
      fd.append('name', name.trim())
      const inc = await api.create(fd)
      onChanged()
      onSelect(inc.id, analysis === 'all' || Number(analysis) >= nHours ? null : Number(analysis) * 60)
      onClose()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const [edit, setEdit] = useState<Incident | null>(null) // the fire being edited in its own modal
  const [editName, setEditName] = useState('')
  const [confirmDel, setConfirmDel] = useState(false)

  const openEdit = (inc: Incident) => {
    setEdit(inc)
    setEditName(inc.name)
    setConfirmDel(false)
    setError('')
  }

  const save = async () => {
    const next = editName.trim()
    if (!edit || !next) return
    if (next !== edit.name) {
      try {
        await api.rename(edit.id, next)
        onChanged()
      } catch (e) {
        return setError((e as Error).message)
      }
    }
    setEdit(null)
  }

  const remove = async () => {
    if (!edit) return
    try {
      await api.remove(edit.id)
      onChanged()
      setEdit(null)
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label="Gestion des sinistres" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <h2>Sinistres</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Fermer">
            <X size={18} />
          </button>
        </div>
        <div className="tabs">
          <button className="tab" aria-selected={tab === 'list'} onClick={() => setTab('list')}>
            Sinistres existants ({incidents.length})
          </button>
          <button className="tab" aria-selected={tab === 'new'} onClick={() => setTab('new')}>
            Nouveau sinistre
          </button>
        </div>
        <div className="modal-body">
          {tab === 'list' ? (
            incidents.length === 0 ? (
              <div className="empty">Aucun sinistre. Créez-en un à partir d'un fichier de polygones.</div>
            ) : (
              incidents.map((i) => (
                <div key={i.id} style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                  <button
                    className="incident-item"
                    aria-current={i.id === activeId}
                    onClick={() => {
                      onSelect(i.id)
                      onClose()
                    }}
                  >
                    <span>
                      <strong>{i.name}</strong>
                      <br />
                      <span className="muted" style={{ fontSize: 12 }}>
                        Département {i.departement} · {i.n_steps} polygones · {Math.round(i.duration_min / 60)} h
                      </span>
                    </span>
                    <Flame size={18} color="var(--accent)" />
                  </button>
                  <button className="icon-btn" style={{ color: 'var(--text-muted)', marginBottom: 8 }} onClick={() => openEdit(i)} aria-label={`Modifier ${i.name}`}>
                    <Pencil size={16} />
                  </button>
                </div>
              ))
            )
          ) : (
            <>
              <div className="form-grid">
                <div className="field full">
                  <label htmlFor="inc-file">Polygones de simulation (GeoJSON, GeoPackage ou shapefile .zip)</label>
                  <input id="inc-file" type="file" accept=".geojson,.json,.gpkg,.zip" onChange={(e) => pick(e.target.files?.[0])} />
                </div>
                <div className="field full">
                  <label htmlFor="inc-name">Nom</label>
                  <input id="inc-name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Feu de …" />
                </div>
                <div className="field">
                  <label htmlFor="inc-hours">Durée simulée (heures)</label>
                  <input id="inc-hours" type="number" min={1} step={0.5} value={hours} onChange={(e) => setHours(e.target.value)} />
                </div>
                <div className="field full">
                  <label htmlFor="inc-analysis">Analyser jusqu'à</label>
                  <select id="inc-analysis" value={analysis} onChange={(e) => setAnalysis(e.target.value)}>
                    {Array.from({ length: nHours - 1 }, (_, i) => (
                      <option key={i} value={i + 1}>
                        H+{i + 1}
                      </option>
                    ))}
                    <option value="all">H+{nHours} · toute la simulation</option>
                  </select>
                  <small className="muted">La carte, la synthèse, la note et les réponses s'arrêtent à cette heure. Modifiable ensuite dans la barre latérale.</small>
                </div>
                <div className="field full">
                  <label htmlFor="inc-t0">Date et heure du début de la simulation (t0)</label>
                  <input
                    id="inc-t0"
                    type="datetime-local"
                    required
                    value={t0}
                    onChange={(e) => {
                      setT0(e.target.value)
                      revalidate(file, e.target.value)
                    }}
                  />
                  <small className="muted">Obligatoire : détermine la météo réelle utilisée pour toute l'analyse.</small>
                </div>
              </div>
              {error && <div className="report err">{error}</div>}
              {report && (
                <div className="report">
                  {report.errors.map((x, i) => (
                    <div key={i} className="err">✕ {x.message}</div>
                  ))}
                  {report.warnings.map((x, i) => (
                    <div key={i} className="warn">▲ {x.message}</div>
                  ))}
                  {report.is_valid && report.errors.length === 0 && <div className="good">✓ Fichier valide</div>}
                  {deptCode && (
                    <div className="good">
                      ✓ Département détecté : {deptLabel(deptCode)}
                      {deptReady ? ' · données prêtes' : ' · données préparées automatiquement à la création (quelques minutes, une seule fois)'}
                    </div>
                  )}
                </div>
              )}
              <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 16 }}>
                <button className="btn primary" onClick={create} disabled={busy || !file || !t0 || !name.trim() || !report?.is_valid}>
                  <FileUp size={16} /> {busy ? 'Création…' : 'Créer le sinistre'}
                </button>
              </div>
            </>
          )}
        </div>
      </div>
      {edit && (
        <div className="overlay" role="dialog" aria-modal="true" aria-label="Modifier le sinistre" onClick={(e) => { e.stopPropagation(); setEdit(null) }}>
          <div className="modal edit-modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-head">
              <h2>Modifier le sinistre</h2>
              <button className="icon-btn" onClick={() => setEdit(null)} aria-label="Fermer">
                <X size={18} />
              </button>
            </div>
            <form
              className="modal-body"
              onSubmit={(e) => {
                e.preventDefault()
                void save()
              }}
            >
              <div className="field">
                <label htmlFor="edit-name">Nom</label>
                <input id="edit-name" value={editName} onChange={(e) => setEditName(e.target.value)} autoFocus />
                <small className="muted">
                  Département {edit.departement} · {edit.n_steps} polygones · {Math.round(edit.duration_min / 60)} h. Le fichier de polygones et t0 ne se modifient pas : créez un nouveau sinistre pour les changer.
                </small>
              </div>
              {error && <div className="report err">{error}</div>}
              <div className="edit-actions">
                {confirmDel ? (
                  <button type="button" className="btn danger" onClick={() => void remove()}>
                    <Trash2 size={16} /> Confirmer la suppression
                  </button>
                ) : (
                  <button type="button" className="btn ghost-danger" onClick={() => setConfirmDel(true)}>
                    <Trash2 size={16} /> Supprimer
                  </button>
                )}
                <span style={{ flex: 1 }} />
                <button type="button" className="btn" onClick={() => setEdit(null)}>
                  Annuler
                </button>
                <button className="btn primary" disabled={!editName.trim()}>
                  Enregistrer
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
