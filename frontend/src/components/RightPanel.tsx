import React, { useState } from 'react'
import {
  AlertTriangle,
  FileText,
  MessageSquare,
  Download,
  Sparkles,
  Send,
} from 'lucide-react'
import {
  type Brief,
  type ChatMessage,
  type Finding,
  streamBriefGenerate,
  streamChat,
} from '../api'

interface RightPanelProps {
  incidentId: string
  findings: Finding[]
  dataGaps: string[]
  briefs: Brief[]
  chatHistory: ChatMessage[]
  selectedFinding: Finding | null
  onSelectFinding: (f: Finding) => void
  focusPoint: [number, number] | null
  onRefreshData: () => void
}

export const RightPanel: React.FC<RightPanelProps> = ({
  incidentId,
  findings,
  dataGaps,
  briefs,
  chatHistory,
  selectedFinding,
  onSelectFinding,
  focusPoint,
  onRefreshData,
}) => {
  const [activeTab, setActiveTab] = useState<'findings' | 'brief' | 'chat'>('findings')

  // Brief state
  const latestBrief = briefs[briefs.length - 1] || null
  const [briefMarkdown, setBriefMarkdown] = useState<string>(latestBrief?.markdown || '')
  const [isGeneratingBrief, setIsGeneratingBrief] = useState(false)
  const [briefStreamText, setBriefStreamText] = useState('')

  // Chat state
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>(chatHistory)
  const [questionInput, setQuestionInput] = useState('')
  const [isChatStreaming, setIsChatStreaming] = useState(false)
  const [streamedChatAnswer, setStreamedChatAnswer] = useState('')

  const handleGenerateBrief = async () => {
    setIsGeneratingBrief(true)
    setBriefStreamText('')
    await streamBriefGenerate(
      incidentId,
      (tok) => setBriefStreamText((prev) => prev + tok),
      () => {
        setIsGeneratingBrief(false)
        onRefreshData()
      },
      (err) => {
        setIsGeneratingBrief(false)
        alert('Erreur: ' + err)
      }
    )
  }

  const handleSendChat = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!questionInput.trim() || isChatStreaming) return

    const q = questionInput.trim()
    setQuestionInput('')
    const userMsg: ChatMessage = {
      id: Date.now().toString(),
      role: 'user',
      text: q,
      created_at: new Date().toISOString(),
      citations: [],
    }
    setChatMessages((prev) => [...prev, userMsg])
    setIsChatStreaming(true)
    setStreamedChatAnswer('')

    const focusPayload = focusPoint
      ? { type: 'point', coordinates: focusPoint, radius_m: 1000.0 }
      : null

    await streamChat(
      incidentId,
      q,
      focusPayload,
      (tok) => setStreamedChatAnswer((prev) => prev + tok),
      () => {
        setIsChatStreaming(false)
        setChatMessages((prev) => [
          ...prev,
          {
            id: (Date.now() + 1).toString(),
            role: 'assistant',
            text: streamedChatAnswer,
            created_at: new Date().toISOString(),
            citations: [],
          },
        ])
        setStreamedChatAnswer('')
      },
      (err) => {
        setIsChatStreaming(false)
        alert(err)
      }
    )
  }

  return (
    <div
      style={{
        width: 440,
        height: '100%',
        background: 'var(--bg-secondary)',
        borderLeft: '1px solid var(--border-color)',
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      {/* Tabs Header */}
      <div
        style={{
          display: 'flex',
          borderBottom: '1px solid var(--border-color)',
          background: 'var(--bg-primary)',
        }}
      >
        <button
          onClick={() => setActiveTab('findings')}
          style={{
            flex: 1,
            padding: '12px 8px',
            background: activeTab === 'findings' ? 'var(--bg-secondary)' : 'transparent',
            color: activeTab === 'findings' ? 'var(--text-primary)' : 'var(--text-muted)',
            border: 'none',
            borderBottom: activeTab === 'findings' ? '2px solid var(--fire-orange)' : 'none',
            cursor: 'pointer',
            fontSize: 13,
            fontWeight: 600,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 6,
          }}
        >
          <AlertTriangle size={15} />
          Constats ({findings.length})
        </button>

        <button
          onClick={() => setActiveTab('brief')}
          style={{
            flex: 1,
            padding: '12px 8px',
            background: activeTab === 'brief' ? 'var(--bg-secondary)' : 'transparent',
            color: activeTab === 'brief' ? 'var(--text-primary)' : 'var(--text-muted)',
            border: 'none',
            borderBottom: activeTab === 'brief' ? '2px solid var(--fire-orange)' : 'none',
            cursor: 'pointer',
            fontSize: 13,
            fontWeight: 600,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 6,
          }}
        >
          <FileText size={15} />
          Note SAOIECL
        </button>

        <button
          onClick={() => setActiveTab('chat')}
          style={{
            flex: 1,
            padding: '12px 8px',
            background: activeTab === 'chat' ? 'var(--bg-secondary)' : 'transparent',
            color: activeTab === 'chat' ? 'var(--text-primary)' : 'var(--text-muted)',
            border: 'none',
            borderBottom: activeTab === 'chat' ? '2px solid var(--fire-orange)' : 'none',
            cursor: 'pointer',
            fontSize: 13,
            fontWeight: 600,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 6,
          }}
        >
          <MessageSquare size={15} />
          Questions
        </button>
      </div>

      {/* Tab 1: Findings */}
      {activeTab === 'findings' && (
        <div style={{ flex: 1, overflowY: 'auto', padding: 14 }}>
          {dataGaps.length > 0 && (
            <div
              style={{
                background: 'rgba(234, 179, 8, 0.1)',
                border: '1px solid rgba(234, 179, 8, 0.3)',
                padding: '8px 12px',
                borderRadius: 6,
                fontSize: 12,
                color: '#eab308',
                marginBottom: 12,
              }}
            >
              <strong>Lacunes de données :</strong>
              <ul style={{ paddingLeft: 18, marginTop: 4 }}>
                {dataGaps.map((gap, idx) => (
                  <li key={idx}>{gap}</li>
                ))}
              </ul>
            </div>
          )}

          {findings.length === 0 ? (
            <div style={{ textAlign: 'center', color: 'var(--text-muted)', marginTop: 40, fontSize: 13 }}>
              Aucun constat pour le moment.
            </div>
          ) : (
            findings.map((f) => {
              const sevColors = {
                critical: { bg: 'var(--critical-bg)', text: 'var(--critical-text)' },
                high: { bg: 'var(--high-bg)', text: 'var(--high-text)' },
                medium: { bg: 'var(--medium-bg)', text: 'var(--medium-text)' },
                low: { bg: 'var(--low-bg)', text: 'var(--low-text)' },
              }[f.severity]

              return (
                <div
                  key={f.id}
                  onClick={() => onSelectFinding(f)}
                  style={{
                    padding: '10px 12px',
                    borderRadius: 8,
                    background: selectedFinding?.id === f.id ? 'var(--bg-tertiary)' : 'var(--bg-primary)',
                    border: '1px solid var(--border-color)',
                    marginBottom: 8,
                    cursor: 'pointer',
                    transition: 'all 0.15s ease',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                    <span
                      style={{
                        background: sevColors.bg,
                        color: sevColors.text,
                        padding: '2px 8px',
                        borderRadius: 4,
                        fontSize: 10,
                        fontWeight: 700,
                        textTransform: 'uppercase',
                      }}
                    >
                      {f.severity}
                    </span>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: 12, color: 'var(--fire-orange)', fontWeight: 600 }}>
                      {f.eta_min !== null ? `ETA ${f.eta_min.toFixed(0)} min` : 'Échéance inconnue'}
                    </span>
                  </div>

                  <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 4 }}>{f.title}</div>

                  {f.evac_window_min !== null && (
                    <div style={{ fontSize: 11, color: f.evac_window_min <= 0 ? 'var(--fire-red)' : 'var(--text-secondary)' }}>
                      Fenêtre d'évacuation : {f.evac_window_min.toFixed(0)} min
                    </div>
                  )}

                  {f.doctrine && f.doctrine.length > 0 && (
                    <div style={{ display: 'flex', gap: 4, marginTop: 6 }}>
                      {f.doctrine.map((cid) => (
                        <span
                          key={cid}
                          style={{
                            background: 'rgba(59, 130, 246, 0.2)',
                            color: 'var(--accent-blue)',
                            fontSize: 10,
                            padding: '1px 5px',
                            borderRadius: 3,
                            fontFamily: 'var(--font-mono)',
                          }}
                        >
                          {cid}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              )
            })
          )}
        </div>
      )}

      {/* Tab 2: Brief */}
      {activeTab === 'brief' && (
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', padding: 14 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 12 }}>
            <button
              onClick={handleGenerateBrief}
              disabled={isGeneratingBrief}
              style={{
                background: 'var(--accent-blue)',
                color: '#fff',
                border: 'none',
                padding: '8px 14px',
                borderRadius: 6,
                fontSize: 13,
                fontWeight: 600,
                display: 'flex',
                alignItems: 'center',
                gap: 6,
                cursor: 'pointer',
              }}
            >
              <Sparkles size={16} />
              {isGeneratingBrief ? 'Génération...' : 'Générer la note'}
            </button>

            {latestBrief && (
              <div style={{ display: 'flex', gap: 8 }}>
                <a
                  href={`/incidents/${incidentId}/briefs/${latestBrief.version}/export?format=md`}
                  download
                  style={{
                    background: 'var(--bg-tertiary)',
                    color: 'var(--text-primary)',
                    padding: '8px 12px',
                    borderRadius: 6,
                    textDecoration: 'none',
                    fontSize: 12,
                    display: 'flex',
                    alignItems: 'center',
                    gap: 4,
                  }}
                >
                  <Download size={14} /> MD
                </a>
                <a
                  href={`/incidents/${incidentId}/briefs/${latestBrief.version}/export?format=docx`}
                  download
                  style={{
                    background: 'var(--bg-tertiary)',
                    color: 'var(--text-primary)',
                    padding: '8px 12px',
                    borderRadius: 6,
                    textDecoration: 'none',
                    fontSize: 12,
                    display: 'flex',
                    alignItems: 'center',
                    gap: 4,
                  }}
                >
                  <Download size={14} /> DOCX
                </a>
              </div>
            )}
          </div>

          <textarea
            value={isGeneratingBrief ? briefStreamText : briefMarkdown || latestBrief?.markdown || ''}
            onChange={(e) => setBriefMarkdown(e.target.value)}
            style={{
              flex: 1,
              width: '100%',
              background: 'var(--bg-primary)',
              color: 'var(--text-primary)',
              border: '1px solid var(--border-color)',
              borderRadius: 8,
              padding: 12,
              fontFamily: 'var(--font-mono)',
              fontSize: 12,
              lineHeight: 1.5,
              resize: 'none',
            }}
          />
        </div>
      )}

      {/* Tab 3: Chat */}
      {activeTab === 'chat' && (
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column' }}>
          {focusPoint && (
            <div
              style={{
                background: 'rgba(59, 130, 246, 0.1)',
                borderBottom: '1px solid var(--border-color)',
                padding: '6px 14px',
                fontSize: 11,
                color: 'var(--accent-blue)',
                display: 'flex',
                justifyContent: 'space-between',
              }}
            >
              <span>Focalisation active sur le secteur cliqué (1 000 m)</span>
            </div>
          )}

          {/* Messages list */}
          <div style={{ flex: 1, overflowY: 'auto', padding: 14 }}>
            {chatMessages.map((msg) => (
              <div
                key={msg.id}
                style={{
                  marginBottom: 12,
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: msg.role === 'user' ? 'flex-end' : 'flex-start',
                }}
              >
                <div
                  style={{
                    maxWidth: '85%',
                    padding: '8px 12px',
                    borderRadius: 8,
                    background: msg.role === 'user' ? 'var(--accent-blue)' : 'var(--bg-primary)',
                    color: '#fff',
                    fontSize: 13,
                    lineHeight: 1.4,
                    border: msg.role === 'assistant' ? '1px solid var(--border-color)' : 'none',
                  }}
                >
                  {msg.text}
                </div>
              </div>
            ))}

            {isChatStreaming && (
              <div style={{ marginBottom: 12 }}>
                <div
                  style={{
                    maxWidth: '85%',
                    padding: '8px 12px',
                    borderRadius: 8,
                    background: 'var(--bg-primary)',
                    fontSize: 13,
                    lineHeight: 1.4,
                    border: '1px solid var(--border-color)',
                  }}
                >
                  {streamedChatAnswer || 'Analyse tactique en cours...'}
                </div>
              </div>
            )}
          </div>

          {/* Input form */}
          <form
            onSubmit={handleSendChat}
            style={{
              padding: 10,
              borderTop: '1px solid var(--border-color)',
              display: 'flex',
              gap: 8,
              background: 'var(--bg-primary)',
            }}
          >
            <input
              type="text"
              placeholder="Poser une question tactique..."
              value={questionInput}
              onChange={(e) => setQuestionInput(e.target.value)}
              style={{
                flex: 1,
                background: 'var(--bg-secondary)',
                border: '1px solid var(--border-color)',
                borderRadius: 6,
                padding: '8px 12px',
                color: 'var(--text-primary)',
                fontSize: 13,
              }}
            />
            <button
              type="submit"
              disabled={isChatStreaming || !questionInput.trim()}
              style={{
                background: 'var(--accent-blue)',
                border: 'none',
                color: '#fff',
                padding: '8px 14px',
                borderRadius: 6,
                cursor: 'pointer',
              }}
            >
              <Send size={16} />
            </button>
          </form>
        </div>
      )}
    </div>
  )
}
