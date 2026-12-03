import { useEffect, useRef, useState } from 'react'
import { Send, Target, Trash2, X } from 'lucide-react'
import { api, streamChat } from '../../api/client'
import type { ChatMessage, Focus } from '../../api/types'
import { Orb } from '../../components/Orb'
import { Markdown } from '../../lib/Markdown'

interface Props {
  incidentId: string
  focus: Focus | null
  horizon: number | null
  onClearFocus: () => void
}

const SUGGESTIONS = [
  'Quels sont les enjeux les plus urgents ?',
  'Quelles routes risquent d’être coupées et quand ?',
  'Quelles consignes de sécurité pour les personnels engagés ?',
]

export function ChatTab({ incidentId, focus, horizon, onClearFocus }: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [live, setLive] = useState('')
  const [error, setError] = useState('')
  const [warnings, setWarnings] = useState<string[]>([])
  const end = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let cancelled = false
    api.chatHistory(incidentId).then((m) => !cancelled && setMessages(m)).catch(() => !cancelled && setMessages([]))
    return () => {
      cancelled = true
    }
  }, [incidentId])

  useEffect(() => {
    end.current?.scrollIntoView({ block: 'end' })
  }, [messages, live])

  const ask = async (q: string) => {
    const question = q.trim()
    if (!question || busy) return
    setInput('')
    setError('')
    setWarnings([])
    setBusy(true)
    setLive('')
    setMessages((m) => [...m, { id: `tmp-${Date.now()}`, role: 'user', text: question, created_at: new Date().toISOString(), citations: [] }])
    let acc = ''
    await streamChat(incidentId, question, focus, horizon, {
      onToken: (t) => {
        acc += t
        setLive(acc)
      },
      onDone: async (p) => {
        setWarnings((p.warnings as string[] | undefined) ?? [])
        // the server is the source of truth for the saved exchange
        try {
          setMessages(await api.chatHistory(incidentId))
        } catch {
          setMessages((m) => [...m, { id: `a-${Date.now()}`, role: 'assistant', text: acc, created_at: new Date().toISOString(), citations: [] }])
        }
        setLive('')
        setBusy(false)
      },
      onError: (m) => {
        setError(m)
        setLive('')
        setBusy(false)
      },
    })
  }

  const clear = async () => {
    await api.clearChat(incidentId)
    setMessages([])
  }

  return (
    <div className="tab-body">
      {focus && (
        <div className="focus-bar">
          <span>
            <Target size={13} style={{ verticalAlign: -2 }} /> Question centrée sur la zone sélectionnée ({Math.round(focus.radius_m / 100) / 10} km)
          </span>
          <button className="icon-btn" style={{ width: 24, height: 24 }} onClick={onClearFocus} aria-label="Retirer la zone">
            <X size={14} />
          </button>
        </div>
      )}
      <div className="scroll">
        {messages.length === 0 && !busy && (
          <div>
            <div className="empty" style={{ paddingBottom: 8 }}>
              Posez une question sur la situation.
              <br />
              <span className="muted">Cliquez sur la carte puis « Poser une question ici » pour cibler une zone.</span>
            </div>
            <div className="suggestions">
              {SUGGESTIONS.map((s) => (
                <button key={s} onClick={() => ask(s)}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m) => (
          <div key={m.id} className={`msg ${m.role}`}>
            <div className="bubble">{m.role === 'user' ? m.text : <Markdown text={m.text} />}</div>
          </div>
        ))}
        {busy && (
          <div className="msg assistant">
            <div className="bubble">{live ? <Markdown text={live} streaming /> : <span className="thinking" role="status"><Orb state="searching" label="Recherche dans la situation et la doctrine" /><span className="muted">Vigie cherche dans la situation et la doctrine…</span></span>}</div>
          </div>
        )}
        {error && <div className="notice error">{error}</div>}
        {warnings.length > 0 && (
          <div className="notice">
            {warnings.map((w) => (
              <div key={w}>{w}</div>
            ))}
          </div>
        )}
        <div ref={end} />
      </div>
      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault()
          void ask(input)
        }}
      >
        <button type="button" className="icon-btn" style={{ color: 'var(--text-muted)' }} onClick={clear} disabled={busy || messages.length === 0} aria-label="Effacer la conversation" title="Effacer la conversation">
          <Trash2 size={17} />
        </button>
        <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="Poser une question tactique…" aria-label="Question" disabled={busy} />
        <button className="btn primary" type="submit" disabled={busy || !input.trim()} aria-label="Envoyer">
          <Send size={16} />
        </button>
      </form>
    </div>
  )
}
