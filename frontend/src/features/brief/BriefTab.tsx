import { useEffect, useState } from 'react'
import { Download, Save, Sparkles } from 'lucide-react'
import { api, streamBrief } from '../../api/client'
import type { Brief } from '../../api/types'
import { Orb } from '../../components/Orb'
import { download } from '../../lib/download'
import { fmtWindow, windowMismatch } from '../../lib/summary'
import { NoteView } from './NoteView'

interface Props {
  incidentId: string
  horizon: number | null
  briefs: Brief[]
  onChanged: () => void
}

export function BriefTab({ incidentId, horizon, briefs, onChanged }: Props) {
  const latest = briefs.length ? briefs[briefs.length - 1] : null
  const [text, setText] = useState(latest?.markdown ?? '')
  const [dirty, setDirty] = useState(false)
  const [mode, setMode] = useState<'preview' | 'edit'>('preview')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [warnings, setWarnings] = useState<string[]>([])
  const [exporting, setExporting] = useState<string | null>(null)

  const save_as = async (format: 'md' | 'docx') => {
    if (!latest) return
    setExporting(format)
    setError('')
    try {
      await download(`/incidents/${incidentId}/briefs/${latest.version}/export?format=${format}`, `note_v${latest.version}.${format}`)
    } catch (e) {
      setError(`Téléchargement impossible : ${(e as Error).message}`)
    } finally {
      setExporting(null)
    }
  }

  useEffect(() => {
    if (!busy) {
      setText(latest?.markdown ?? '')
      setDirty(false)
    }
  }, [latest?.version, latest?.markdown, busy])

  const generate = async () => {
    setBusy(true)
    setError('')
    setWarnings([])
    setText('')
    setMode('preview')
    let acc = ''
    await streamBrief(incidentId, horizon, {
      onToken: (t) => {
        acc += t
        setText(acc)
      },
      onDone: (p) => {
        setWarnings((p.warnings as string[] | undefined) ?? [])
        setBusy(false)
        onChanged()
      },
      onError: (m) => {
        setBusy(false)
        setError(m)
      },
    })
  }

  const save = async () => {
    try {
      await api.saveBrief(incidentId, text)
      setDirty(false)
      onChanged()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <div className="tab-body">
      <div className="toolbar">
        <button className="btn primary" onClick={generate} disabled={busy}>
          {busy ? <Orb state="composing" label="Rédaction en cours" /> : <Sparkles size={16} aria-hidden />} {busy ? 'Rédaction…' : latest ? 'Régénérer' : 'Rédiger la note'}
        </button>
        {dirty && !busy && (
          <button className="btn" onClick={save}>
            <Save size={16} aria-hidden /> Enregistrer
          </button>
        )}
        {latest && (
          <details className="menu">
            <summary className="btn">
              <Download size={15} aria-hidden /> {exporting ? 'Préparation…' : 'Exporter'}
            </summary>
            <div className="menu-list">
              <button onClick={() => save_as('docx')} disabled={exporting !== null}>
                Rapport Word <small>carte, météo, logos</small>
              </button>
              <button onClick={() => save_as('md')} disabled={exporting !== null}>
                Markdown
              </button>
            </div>
          </details>
        )}
        <span style={{ flex: 1 }} />
        <button className="btn ghost" aria-pressed={mode === 'edit'} onClick={() => setMode(mode === 'edit' ? 'preview' : 'edit')} disabled={busy}>
          {mode === 'edit' ? 'Aperçu' : 'Modifier'}
        </button>
      </div>
      {latest?.outdated && <div className="notice" style={{ margin: 12 }}>Cette note est obsolète : la situation a changé depuis sa rédaction.</div>}
      {latest && !busy && windowMismatch(latest, horizon) && (
        <div className="notice" style={{ margin: 12 }}>
          Note rédigée pour {fmtWindow(latest.horizon_min)} ; fenêtre choisie : {fmtWindow(horizon)}. Régénérez pour une note limitée à cette fenêtre.
        </div>
      )}
      {error && <div className="notice error" style={{ margin: 12 }}>{error}</div>}
      {warnings.length > 0 && (
        <div className="notice" style={{ margin: 12 }}>
          {warnings.map((w) => (
            <div key={w}>{w}</div>
          ))}
        </div>
      )}
      {mode === 'edit' && !busy ? (
        <textarea
          className="editor"
          value={text}
          onChange={(e) => {
            setText(e.target.value)
            setDirty(true)
          }}
          aria-label="Texte de la note"
        />
      ) : (
        <div className="scroll note">
          {text ? (
            <NoteView text={text} streaming={busy} />
          ) : busy ? (
            <div className="empty" role="status">
              <Orb state="composing" size={64} label="Rédaction de la note" />
              <p>Rédaction de la note à partir de la situation et de la doctrine…</p>
            </div>
          ) : (
            <div className="empty">
              Aucune note pour le moment.
              <br />
              <span className="muted">La note SAOIECL est rédigée à partir de la situation et de la doctrine, pour aider le COS à décider.</span>
            </div>
          )}
          {latest && !busy && (
            <p className="note-meta">
              Version {latest.version} · {fmtWindow(latest.horizon_min)} · {latest.model} · aide à la décision : le COS décide.
            </p>
          )}
        </div>
      )}
    </div>
  )
}
