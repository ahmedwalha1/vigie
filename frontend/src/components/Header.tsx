import { FolderOpen, LogOut, Moon, Sun, User } from 'lucide-react'
import type { Health, Incident } from '../api/types'

interface Props {
  incident: Incident | null
  health: Health | null
  theme: 'dark' | 'light'
  onToggleTheme: () => void
  onOpenIncidents: () => void
  user: string
  onLogout: () => void
}

export function Header({ incident, health, theme, onToggleTheme, onOpenIncidents, user, onLogout }: Props) {
  const ok = health?.status === 'ok'
  const llm = health ? health.ollama_reachable : false
  return (
    <header className="header">
      <div className="brand-logos">
        <img className="edhec" src="/brand/edhec-white.png" alt="EDHEC Business School" />
        <span className="brand-sep" />
        <img className="climate" src="/brand/climateinnov-white.png" alt="Climate Innov" />
      </div>
      <div className="app-title">
        <strong>Vigie</strong>
        <span>Feux de forêt · aide à la décision</span>
      </div>
      <div className="header-spacer" />
      <button className="header-btn" onClick={onOpenIncidents}>
        <FolderOpen size={17} />
        <span>{incident ? `${incident.name} (${incident.departement})` : 'Choisir un sinistre'}</span>
      </button>
      <div className="status" title={health ? `Modèle de langage ${llm ? 'disponible' : 'indisponible'} · doctrine ${health.rag_loaded ? 'chargée' : 'non chargée'}` : ''}>
        <span className={`dot${ok ? ' ok' : ''}`} />
        {ok ? (llm ? 'Système opérationnel' : 'LLM indisponible') : 'Serveur déconnecté'}
      </div>
      <span className="user-chip" title="Utilisateur connecté">
        <User size={15} /> {user}
      </span>
      <button className="icon-btn" onClick={onLogout} aria-label="Se déconnecter" title="Se déconnecter">
        <LogOut size={18} />
      </button>
      <button className="icon-btn" onClick={onToggleTheme} aria-label={theme === 'dark' ? 'Thème clair' : 'Thème sombre'}>
        {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
      </button>
    </header>
  )
}
