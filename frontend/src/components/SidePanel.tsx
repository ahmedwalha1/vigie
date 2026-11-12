import { useState } from 'react'
import { AlertTriangle, BookOpen, FileText, MessageSquare } from 'lucide-react'
import type { Brief, Finding, Focus } from '../api/types'
import { BriefTab } from '../features/brief/BriefTab'
import { ChatTab } from '../features/chat/ChatTab'
import { DoctrineTab } from '../features/doctrine/DoctrineTab'
import { FindingsTab } from '../features/findings/FindingsTab'

interface Props {
  incidentId: string
  findings: Finding[]
  dataGaps: string[]
  briefs: Brief[]
  selected: Finding | null
  onSelect: (f: Finding) => void
  focus: Focus | null
  onClearFocus: () => void
  onBriefsChanged: () => void
  tab: 'findings' | 'doctrine' | 'brief' | 'chat'
  onTab: (t: 'findings' | 'doctrine' | 'brief' | 'chat') => void
}

export function SidePanel(p: Props) {
  const [mounted, setMounted] = useState<Record<string, boolean>>({ [p.tab]: true })
  const select = (t: Props['tab']) => {
    setMounted((m) => ({ ...m, [t]: true }))
    p.onTab(t)
  }
  // keep visited tabs mounted so streaming output and drafts are not lost on tab switches
  const show = (t: Props['tab']) => ({ display: p.tab === t ? 'flex' : 'none', flex: 1, minHeight: 0, flexDirection: 'column' as const })
  return (
    <aside className="side" aria-label="Panneau d'analyse">
      <div className="tabs" role="tablist">
        <button className="tab" role="tab" aria-selected={p.tab === 'findings'} onClick={() => select('findings')}>
          <AlertTriangle size={16} /> Constats <span className="badge">{p.findings.length}</span>
        </button>
        <button className="tab" role="tab" aria-selected={p.tab === 'doctrine'} onClick={() => select('doctrine')}>
          <BookOpen size={16} /> Doctrine
        </button>
        <button className="tab" role="tab" aria-selected={p.tab === 'brief'} onClick={() => select('brief')}>
          <FileText size={16} /> Note SAOIECL
        </button>
        <button className="tab" role="tab" aria-selected={p.tab === 'chat'} onClick={() => select('chat')}>
          <MessageSquare size={16} /> Questions
        </button>
      </div>
      <div style={show('findings')}>
        <FindingsTab findings={p.findings} dataGaps={p.dataGaps} selected={p.selected} onSelect={p.onSelect} />
      </div>
      {mounted.doctrine && (
        <div style={show('doctrine')}>
          <DoctrineTab incidentId={p.incidentId} briefs={p.briefs} />
        </div>
      )}
      {mounted.brief && (
        <div style={show('brief')}>
          <BriefTab incidentId={p.incidentId} briefs={p.briefs} onChanged={p.onBriefsChanged} />
        </div>
      )}
      {mounted.chat && (
        <div style={show('chat')}>
          <ChatTab incidentId={p.incidentId} focus={p.focus} onClearFocus={p.onClearFocus} />
        </div>
      )}
    </aside>
  )
}
