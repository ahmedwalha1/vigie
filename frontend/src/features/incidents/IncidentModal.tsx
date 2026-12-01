import { useState } from 'react'
import { FileUp, Flame, Pencil, Trash2, X } from 'lucide-react'
import { api } from '../../api/client'
import type { Health, Incident, ValidationReport } from '../../api/types'
import { DEPARTEMENTS, deptLabel, parseDept } from '../../lib/departements'

interface Props {
  incidents: Incident[]
  health: Health | null
  activeId: string | null
  onSelect: (id: string) => void
  onChanged: () => void
  onClose: () => void
}

export function IncidentModal({ incidents, health, activeId, onSelect, onChanged, onClose }: Props) {
  const [tab, setTab] = useState<'list' | 'new'>(incidents.length ? 'list' : 'new')
  const [name, setName] = useState('')
  const [dept, setDept] = useState(deptLabel('11'))
  const [t0, setT0] = useState('')
  const [hours, setHours] = useState('12')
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

  const deptCode = parseDept(dept)
  const deptReady = deptCode ? (health?.cached_departements ?? []).includes(deptCode) : false

  const create = async () => {
    if (!file || !name.trim() || !deptCode) return
    setBusy(true)
    setError('')
    try {
      const fd = form()
      fd.append('name', name.trim())
      fd.append('departement', deptCode ?? '')
      const inc = await api.create(fd)
      onChanged()
      onSelect(inc.id)
      onClose()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const rename = async (inc: Incident) => {
    const next = window.prompt('Nouveau nom du sinistre', inc.name)?.trim()
    if (!next || next === inc.name) return
    try {
      await api.rename(inc.id, next)
      onChanged()
    } catch (e) {
      window.alert((e as Error).message)
    }
  }

  const remove = async (inc: Incident) => {
    if (!window.confirm(`Supprimer « ${inc.name} » ?`)) return
    await api.remove(inc.id)
    onChanged()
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
                  <button className="icon-btn" style={{ color: 'var(--text-muted)', marginBottom: 8 }} onClick={() => rename(i)} aria-label={`Renommer ${i.name}`}>
                    <Pencil size={16} />
                  </button>
                  <button className="icon-btn" style={{ color: 'var(--text-muted)', marginBottom: 8 }} onClick={() => remove(i)} aria-label={`Supprimer ${i.name}`}>
                    <Trash2 size={16} />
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
                  <label htmlFor="inc-dept">Département</label>
                  <input
                    id="inc-dept"
                    list="dept-list"
                    value={dept}
                    onChange={(e) => setDept(e.target.value)}
                    onFocus={(e) => e.target.select()}
                    placeholder="Numéro ou nom (ex. 11, Aude)"
                    autoComplete="off"
                  />
                  <datalist id="dept-list">
                    {DEPARTEMENTS.map(([c, n]) => (
                      <option key={c} value={`${c} — ${n}`} />
                    ))}
                  </datalist>
                  {!deptCode && dept.trim() !== '' && <small className="muted">Département inconnu : choisissez dans la liste.</small>}
                  {deptCode && !deptReady && (
                    <small className="muted">Données du {deptLabel(deptCode)} non préparées : lancez « python -m cell.cli build-cache --dept {deptCode} » (analyses limitées sinon).</small>
                  )}
                </div>
                <div className="field">
                  <label htmlFor="inc-hours">Durée simulée (heures)</label>
                  <input id="inc-hours" type="number" min={1} step={0.5} value={hours} onChange={(e) => setHours(e.target.value)} />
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
                </div>
              )}
              <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 16 }}>
                <button className="btn primary" onClick={create} disabled={busy || !file || !t0 || !name.trim() || !deptCode || (report !== null && !report.is_valid)}>
                  <FileUp size={16} /> {busy ? 'Création…' : 'Créer le sinistre'}
                </button>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
