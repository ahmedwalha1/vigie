import React, { useState } from 'react'
import { X, CheckCircle, AlertCircle } from 'lucide-react'
import { type Incident, createIncident, validateIncidentFile } from '../api'

interface IncidentModalProps {
  isOpen: boolean
  onClose: () => void
  incidents: Incident[]
  activeIncidentId: string | null
  onSelectIncident: (id: string) => void
  onCreated: (newInc: Incident) => void
}

export const IncidentModal: React.FC<IncidentModalProps> = ({
  isOpen,
  onClose,
  incidents,
  activeIncidentId,
  onSelectIncident,
  onCreated,
}) => {
  const [tab, setTab] = useState<'list' | 'new'>('list')
  const [name, setName] = useState('')
  const [departement, setDepartement] = useState('11')
  const [file, setFile] = useState<File | null>(null)
  const [stepMinutes, setStepMinutes] = useState('')
  const [validationReport, setValidationReport] = useState<any>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  if (!isOpen) return null

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const selected = e.target.files[0]
      setFile(selected)
      // Run pre-flight validation
      const fd = new FormData()
      fd.append('file', selected)
      try {
        const rep = await validateIncidentFile(fd)
        setValidationReport(rep)
      } catch {
        setValidationReport(null)
      }
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!file || !name.trim()) return

    setIsSubmitting(true)
    const fd = new FormData()
    fd.append('name', name.trim())
    fd.append('departement', departement.trim())
    fd.append('file', file)
    if (stepMinutes) fd.append('step_minutes', stepMinutes)

    try {
      const created = await createIncident(fd)
      onCreated(created)
      onSelectIncident(created.id)
      onClose()
    } catch (err: any) {
      alert(err.message || 'Erreur lors de la création')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        background: 'rgba(0,0,0,0.6)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 100,
      }}
    >
      <div
        style={{
          background: 'var(--bg-secondary)',
          border: '1px solid var(--border-color)',
          borderRadius: 12,
          width: 520,
          maxWidth: '90%',
          overflow: 'hidden',
          boxShadow: '0 20px 40px rgba(0,0,0,0.5)',
        }}
      >
        {/* Header */}
        <div
          style={{
            padding: '16px 20px',
            borderBottom: '1px solid var(--border-color)',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <h2 style={{ fontSize: 16, fontWeight: 700 }}>Gestion des Incidents</h2>
          <button onClick={onClose} style={{ background: 'none', border: 'none', color: 'var(--text-muted)', cursor: 'pointer' }}>
            <X size={20} />
          </button>
        </div>

        {/* Tab Switcher */}
        <div style={{ display: 'flex', borderBottom: '1px solid var(--border-color)', background: 'var(--bg-primary)' }}>
          <button
            onClick={() => setTab('list')}
            style={{
              flex: 1,
              padding: 10,
              border: 'none',
              background: tab === 'list' ? 'var(--bg-secondary)' : 'transparent',
              color: tab === 'list' ? 'var(--text-primary)' : 'var(--text-muted)',
              cursor: 'pointer',
              fontWeight: 600,
              fontSize: 13,
            }}
          >
            Incidents Existants ({incidents.length})
          </button>
          <button
            onClick={() => setTab('new')}
            style={{
              flex: 1,
              padding: 10,
              border: 'none',
              background: tab === 'new' ? 'var(--bg-secondary)' : 'transparent',
              color: tab === 'new' ? 'var(--text-primary)' : 'var(--text-muted)',
              cursor: 'pointer',
              fontWeight: 600,
              fontSize: 13,
            }}
          >
            + Nouveau Sinistre
          </button>
        </div>

        {/* Content */}
        <div style={{ padding: 20, maxHeight: 400, overflowY: 'auto' }}>
          {tab === 'list' ? (
            <div>
              {incidents.length === 0 ? (
                <div style={{ textAlign: 'center', color: 'var(--text-muted)', padding: 30 }}>
                  Aucun incident enregistré. Créez-en un nouveau !
                </div>
              ) : (
                incidents.map((inc) => (
                  <div
                    key={inc.id}
                    onClick={() => {
                      onSelectIncident(inc.id)
                      onClose()
                    }}
                    style={{
                      padding: '12px 16px',
                      borderRadius: 8,
                      background: activeIncidentId === inc.id ? 'var(--bg-tertiary)' : 'var(--bg-primary)',
                      border: '1px solid var(--border-color)',
                      marginBottom: 10,
                      cursor: 'pointer',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                    }}
                  >
                    <div>
                      <div style={{ fontWeight: 700, fontSize: 14 }}>{inc.name}</div>
                      <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                        Département {inc.departement} • {inc.n_steps} étapes • {inc.duration_min} min
                      </div>
                    </div>
                    {activeIncidentId === inc.id && (
                      <span style={{ fontSize: 11, background: 'var(--accent-blue)', color: '#fff', padding: '2px 8px', borderRadius: 10 }}>
                        Actif
                      </span>
                    )}
                  </div>
                ))
              )}
            </div>
          ) : (
            <form onSubmit={handleSubmit}>
              <div style={{ marginBottom: 12 }}>
                <label style={{ display: 'block', fontSize: 12, marginBottom: 4, fontWeight: 600 }}>Nom du feu</label>
                <input
                  type="text"
                  placeholder="ex: Rebaute - Val-de-Dagne"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                  style={{
                    width: '100%',
                    padding: 8,
                    borderRadius: 6,
                    border: '1px solid var(--border-color)',
                    background: 'var(--bg-primary)',
                    color: 'var(--text-primary)',
                  }}
                />
              </div>

              <div style={{ marginBottom: 12 }}>
                <label style={{ display: 'block', fontSize: 12, marginBottom: 4, fontWeight: 600 }}>Département</label>
                <select
                  value={departement}
                  onChange={(e) => setDepartement(e.target.value)}
                  style={{
                    width: '100%',
                    padding: 8,
                    borderRadius: 6,
                    border: '1px solid var(--border-color)',
                    background: 'var(--bg-primary)',
                    color: 'var(--text-primary)',
                  }}
                >
                  <option value="11">11 — Aude</option>
                  <option value="83">83 — Var</option>
                </select>
              </div>

              <div style={{ marginBottom: 12 }}>
                <label style={{ display: 'block', fontSize: 12, marginBottom: 4, fontWeight: 600 }}>
                  Intervalle par pas (minutes, optionnel)
                </label>
                <input
                  type="number"
                  placeholder="ex: 15"
                  value={stepMinutes}
                  onChange={(e) => setStepMinutes(e.target.value)}
                  style={{
                    width: '100%',
                    padding: 8,
                    borderRadius: 6,
                    border: '1px solid var(--border-color)',
                    background: 'var(--bg-primary)',
                    color: 'var(--text-primary)',
                  }}
                />
              </div>

              <div style={{ marginBottom: 14 }}>
                <label style={{ display: 'block', fontSize: 12, marginBottom: 4, fontWeight: 600 }}>
                  Fichier de polygones (GeoJSON, GPKG)
                </label>
                <input type="file" accept=".geojson,.json,.gpkg,.zip" onChange={handleFileChange} required />
              </div>

              {validationReport && (
                <div
                  style={{
                    padding: 10,
                    borderRadius: 6,
                    background: validationReport.is_valid ? 'rgba(34, 197, 94, 0.1)' : 'rgba(239, 68, 68, 0.1)',
                    border: `1px solid ${validationReport.is_valid ? '#22c55e' : '#ef4444'}`,
                    marginBottom: 14,
                    fontSize: 12,
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 700 }}>
                    {validationReport.is_valid ? (
                      <>
                        <CheckCircle size={16} color="#22c55e" /> Fichier valide ({validationReport.times_min?.length} étapes)
                      </>
                    ) : (
                      <>
                        <AlertCircle size={16} color="#ef4444" /> Erreurs de validation
                      </>
                    )}
                  </div>
                </div>
              )}

              <button
                type="submit"
                disabled={isSubmitting || !file}
                style={{
                  width: '100%',
                  padding: 10,
                  borderRadius: 6,
                  border: 'none',
                  background: 'var(--accent-blue)',
                  color: '#fff',
                  fontWeight: 700,
                  cursor: 'pointer',
                }}
              >
                {isSubmitting ? 'Création et calcul en cours...' : 'Créer et lancer l’analyse'}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  )
}
