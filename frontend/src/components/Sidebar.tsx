import { BookOpen, ChevronsUpDown, Clock, FileText, Flame, LayoutDashboard, List, PanelLeftClose, PanelLeftOpen, Plus } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { Incident } from '../api/types'
import { Logo } from './Logo'
import { PRODUCT } from '../lib/brand'
import { fmtT0 } from '../lib/format'
import type { TabId } from './SidePanel'

export type Page = TabId

const MENU: [TabId, string, LucideIcon][] = [
  ['summary', 'Tableau de bord', LayoutDashboard],
  ['findings', 'Constats', List],
  ['brief', 'Note COS', FileText],
  ['doctrine', 'Doctrine', BookOpen],
]

interface Props {
  page: Page
  onPage: (p: Page) => void
  findingsCount: number
  noteNeedsUpdate: boolean
  incident: Incident | null
  /** Analysis window in minutes since t0; null = whole simulation. */
  horizon: number | null
  onHorizon: (min: number | null) => void
  onOpenIncidents: () => void
  onNewIncident: () => void
  collapsed: boolean
  onToggleCollapsed: () => void
}

/** Left navigation: sections, general actions, then the open fire (switcher) with its analysis hour under the menu. */
export function Sidebar(p: Props) {
  const hours = p.incident ? Math.max(1, Math.ceil(p.incident.duration_min / 60)) : 0
  return (
    <aside className={`sb${p.collapsed ? ' collapsed' : ''}`} aria-label="Navigation">
      <div className="sb-brand">
        <Logo size={40} />
        <span className="sb-name">{PRODUCT}</span>
        <button className="icon-btn sb-fold" onClick={p.onToggleCollapsed} aria-label={p.collapsed ? 'Déplier le menu' : 'Replier le menu'} title={p.collapsed ? 'Déplier le menu' : 'Replier le menu'}>
          {p.collapsed ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
        </button>
      </div>

      <p className="sb-label">Menu</p>
      <nav className="sb-nav">
        {MENU.map(([id, label, Icon]) => (
          <button key={id} className="sb-item" aria-current={p.page === id ? 'page' : undefined} onClick={() => p.onPage(id)} disabled={!p.incident} title={label}>
            <Icon size={18} aria-hidden />
            <span>{label}</span>
            {id === 'findings' && p.findingsCount > 0 && <b className="sb-badge">{p.findingsCount > 99 ? '99+' : p.findingsCount}</b>}
            {id === 'brief' && p.noteNeedsUpdate && <span className="tabdot" title="La note est à régénérer" aria-label="à régénérer" />}
          </button>
        ))}
      </nav>

      <p className="sb-label">Sinistre</p>
      <button className="sb-new" onClick={p.onNewIncident} title="Ajouter un nouveau sinistre">
        <Plus size={18} aria-hidden />
        <span>Ajouter un sinistre</span>
      </button>
      <div className="sb-ctx">
        <button className="sb-fire" onClick={p.onOpenIncidents} title={p.incident ? 'Changer de sinistre' : 'Ouvrir ou créer un sinistre'}>
          <span className="sb-fire-ic" aria-hidden>
            <Flame size={16} />
          </span>
          <span className="sb-fire-txt">
            <b>{p.incident ? p.incident.name.replace(/\s*-\s*t0.*$/i, '') : 'Aucun sinistre'}</b>
            <small>{p.incident ? (<><span className="sb-chip">Dép. {p.incident.departement}</span>t0 {fmtT0(p.incident.t0)}</>) : 'Ouvrir ou créer'}</small>
          </span>
          <ChevronsUpDown size={16} aria-hidden />
        </button>
        {p.incident && (
          <label className="sb-window">
            <Clock size={15} aria-hidden />
            <span>Analyse jusqu'à</span>
            <select value={p.horizon ?? 'all'} onChange={(e) => p.onHorizon(e.target.value === 'all' ? null : Number(e.target.value))}>
              {Array.from({ length: hours - 1 }, (_, i) => (
                <option key={i} value={(i + 1) * 60}>
                  H+{i + 1}
                </option>
              ))}
              <option value="all">Tout (H+{hours})</option>
            </select>
          </label>
        )}
      </div>

      <div className="sb-foot brand-logos">
        <img className="edhec" src="/brand/edhec-white.png" alt="EDHEC Business School" />
        <img className="climate" src="/brand/climateinnov-white.png" alt="Climate Innov" />
      </div>
    </aside>
  )
}
