import { useEffect, useState } from 'react'
import type { Brief, Finding, Focus, Situation } from '../api/types'
import { BriefTab } from '../features/brief/BriefTab'
import { ChatTab } from '../features/chat/ChatTab'
import { DoctrineTab } from '../features/doctrine/DoctrineTab'
import { FindingsTab } from '../features/findings/FindingsTab'
import { SummaryTab } from '../features/summary/SummaryTab'
import { inWindow } from '../lib/summary'

export type TabId = 'summary' | 'findings' | 'brief' | 'doctrine' | 'chat'

interface Props {
  incidentId: string
  situation: Situation | null
  t0: string | undefined
  /** Analysis window in minutes since t0; null = the whole simulation. */
  horizon: number | null
  findings: Finding[]
  dataGaps: string[]
  briefs: Brief[]
  selected: Finding | null
  onSelect: (f: Finding) => void
  focus: Focus | null
  onClearFocus: () => void
  onBriefsChanged: () => void
  tab: TabId
  onTab: (t: TabId) => void
}

const TABS: [TabId, string][] = [
  ['summary', 'Synthèse'],
  ['findings', 'Constats'],
  ['brief', 'Note COS'],
  ['doctrine', 'Doctrine'],
  ['chat', 'Questions'],
]

export function SidePanel(p: Props) {
  const [mounted, setMounted] = useState<Record<string, boolean>>({ [p.tab]: true })
  const select = (t: TabId) => {
    setMounted((m) => ({ ...m, [t]: true }))
    p.onTab(t)
  }
  // the section can also change from outside (sidebar, a click on the map): mount it, and keep it mounted afterwards
  useEffect(() => setMounted((m) => (m[p.tab] ? m : { ...m, [p.tab]: true })), [p.tab])
  const on = (t: TabId) => mounted[t] || p.tab === t
  // keep visited tabs mounted so streaming output and drafts are not lost on tab switches
  const show = (t: TabId) => ({ display: p.tab === t ? 'flex' : 'none', flex: 1, minHeight: 0, flexDirection: 'column' as const })
  const findings = inWindow(p.findings, p.horizon)
  return (
    <aside className="side" aria-label="Panneau d'analyse">
      <div className="tabs" role="tablist">
        {TABS.map(([id, label]) => (
          <button key={id} className="tab" role="tab" aria-selected={p.tab === id} onClick={() => select(id)}>
            {label}
            {id === 'findings' && <span className="badge">{findings.length}</span>}
            {id === 'brief' && p.briefs.at(-1)?.outdated && <span className="tabdot" title="Note obsolète : la situation a changé" aria-label="obsolète" />}
          </button>
        ))}
      </div>
      <div style={show('summary')}>
        <SummaryTab situation={p.situation} t0={p.t0} horizon={p.horizon} onSelect={p.onSelect} />
      </div>
      {on('findings') && (
        <div style={show('findings')}>
          <FindingsTab findings={findings} dataGaps={p.dataGaps} selected={p.selected} onSelect={p.onSelect} />
        </div>
      )}
      {on('brief') && (
        <div style={show('brief')}>
          <BriefTab incidentId={p.incidentId} horizon={p.horizon} briefs={p.briefs} onChanged={p.onBriefsChanged} />
        </div>
      )}
      {on('doctrine') && (
        <div style={show('doctrine')}>
          <DoctrineTab incidentId={p.incidentId} briefs={p.briefs} />
        </div>
      )}
      {on('chat') && (
        <div style={show('chat')}>
          <ChatTab incidentId={p.incidentId} focus={p.focus} horizon={p.horizon} onClearFocus={p.onClearFocus} />
        </div>
      )}
    </aside>
  )
}
