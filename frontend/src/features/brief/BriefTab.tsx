import { useEffect, useState } from 'react'
import { Download, Save, Sparkles } from 'lucide-react'
import { api, streamBrief } from '../../api/client'
import type { Brief } from '../../api/types'
import { download } from '../../lib/download'
import { Markdown } from '../../lib/Markdown'

interface Props {
  incidentId: string
  briefs: Brief[]
  onChanged: () => void
}

export function BriefTab({ incidentId, briefs, onChanged }: Props) {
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
    await streamBrief(incidentId, {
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
          <Sparkles size={16} /> {busy ? 'Rédaction…' : latest ? 'Régénérer' : 'Générer la note'}
        </button>
        <button className="btn" onClick={save} disabled={!dirty || busy}>
          <Save size={16} /> Enregistrer
        </button>
        {latest && (
          <>
            <button className="btn" onClick={() => save_as('docx')} disabled={exporting !== null} title="Rapport Word avec carte du feu, météo et logos">
              <Download size={15} /> {exporting === 'docx' ? 'Préparation…' : 'Rapport Word'}
            </button>
            <button className="btn" onClick={() => save_as('md')} disabled={exporting !== null}>
              <Download size={15} /> Markdown
            </button>
          </>
        )}
        <span style={{ flex: 1 }} />
        <button className="chip" aria-pressed={mode === 'edit'} onClick={() => setMode(mode === 'edit' ? 'preview' : 'edit')}>
          {mode === 'edit' ? 'Aperçu' : 'Modifier'}
        </button>
      </div>
      {latest?.outdated && <div className="notice" style={{ margin: 12 }}>Cette note est obsolète : la situation a changé depuis sa rédaction.</div>}
      {error && <div className="notice" style={{ margin: 12, color: 'var(--critical)' }}>{error}</div>}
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
        <div className="scroll">
          {text ? (
            <Markdown text={text} streaming={busy} />
          ) : (
            <div className="empty">
              Aucune note pour le moment.
              <br />
              <span className="muted">Générez une note SAOIECL à partir de la situation et de la doctrine.</span>
            </div>
          )}
          {latest && !busy && (
            <p className="muted" style={{ fontSize: 11 }}>
              Version {latest.version} · {latest.model} · aide à la décision, le commandant décide.
            </p>
          )}
        </div>
      )}
    </div>
  )
}
