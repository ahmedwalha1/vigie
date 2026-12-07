import { useCallback, useEffect, useState } from 'react'
import { PanelRightClose, PanelRightOpen, X } from 'lucide-react'
import { api, auth } from './api/client'
import type { Brief, BuildStatus, Finding, Focus, Health, Incident, LayerCatalog, Situation } from './api/types'
import { Orb } from './components/Orb'
import { SidePanel, type TabId } from './components/SidePanel'
import { Sidebar, type Page } from './components/Sidebar'
import { ChatWidget } from './features/chat/ChatWidget'
import { IncidentModal } from './features/incidents/IncidentModal'
import type { BasemapId } from './features/map/basemaps'
import { LayerPanel } from './features/map/LayerPanel'
import { Legend } from './features/map/Legend'
import { MapView } from './features/map/MapView'
import { TimeSlider } from './features/map/TimeSlider'
import { WeatherCard } from './features/map/WeatherCard'
import { Profile, initials } from './features/profile/Profile'
import { Dashboard } from './features/summary/Dashboard'
import { fmtWindow, inWindow, windowMismatch } from './lib/summary'

const store = {
  get: (k: string) => {
    try {
      return localStorage.getItem(k)
    } catch {
      return null
    }
  },
  set: (k: string, v: string) => {
    try {
      localStorage.setItem(k, v)
    } catch {
      /* private mode */
    }
  },
}

const TITLES: Record<TabId, string> = {
  summary: 'Tableau de bord',
  findings: 'Constats',
  brief: 'Note pour le COS',
  doctrine: 'Doctrine',
}

export default function App({ user, onLogout }: { user: string; onLogout: () => void }) {
  const [theme, setTheme] = useState<'dark' | 'light'>(store.get('theme') === 'dark' ? 'dark' : 'light')
  const [health, setHealth] = useState<Health | null>(null)
  const [incidents, setIncidents] = useState<Incident[]>([])
  const [activeId, setActiveId] = useState<string | null>(store.get('incident'))
  const [incident, setIncident] = useState<Incident | null>(null)
  const [status, setStatus] = useState<BuildStatus | null>(null)
  const [buildKick, setBuildKick] = useState(0) // bumped when a rebuild is requested, restarts the status loop

  const [findings, setFindings] = useState<Finding[]>([])
  const [situation, setSituation] = useState<Situation | null>(null)
  const [briefs, setBriefs] = useState<Brief[]>([])
  const [catalog, setCatalog] = useState<LayerCatalog | null>(null)
  const [enabled, setEnabled] = useState<Record<string, boolean>>({})

  const [timeMin, setTimeMin] = useState(0)
  const [horizon, setHorizon] = useState<number | null>(null) // analysis window; null = whole simulation
  const [basemap, setBasemap] = useState<BasemapId>('ign')
  const [brightness, setBrightness] = useState(75) // a muted basemap keeps the fire and the threats readable
  const [focus, setFocus] = useState<Focus | null>(null) // a question's spatial focus (set from findings)
  const [selected, setSelected] = useState<Finding | null>(null)
  const [page, setPage] = useState<Page>('summary')
  const tab: TabId = page
  const [modal, setModal] = useState(false)
  const [newFire, setNewFire] = useState(false) // the incident modal opens on its creation form
  const [profileOpen, setProfileOpen] = useState(false)
  const [chatOpen, setChatOpen] = useState(false)
  const [sbOff, setSbOff] = useState(store.get('sb-off') === '1')
  const [panelOff, setPanelOff] = useState(store.get('panel-off') === '1')
  const fold = (get: boolean, set: (v: boolean) => void, key: string) => {
    set(!get)
    store.set(key, get ? '' : '1')
  }
  const [hasPhoto, setHasPhoto] = useState(false)
  const [photoV, setPhotoV] = useState(0) // bumped after an upload so the browser reloads the photo

  useEffect(() => {
    auth.me().then((m) => setHasPhoto(!!m?.has_photo)).catch(() => undefined)
  }, [photoV])
  const photo = hasPhoto ? auth.photoUrl(photoV) : null

  /** The analysis hour is remembered per incident: chosen at creation or in the sidebar, kept across visits. */
  const changeHorizon = (h: number | null) => {
    setHorizon(h)
    setTimeMin(h ?? incident?.duration_min ?? 0) // show the fire as it is at the end of the window
    if (incident) store.set(`horizon:${incident.id}`, h === null ? '' : String(h))
  }

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    store.set('theme', theme)
  }, [theme])

  const refreshList = useCallback(async () => {
    const list = await api.incidents().catch(() => [] as Incident[])
    setIncidents(list)
    setIncident((cur) => (cur ? (list.find((i) => i.id === cur.id) ?? cur) : cur)) // picks up a rename
    setActiveId((cur) => (cur && list.some((i) => i.id === cur) ? cur : (list[0]?.id ?? null)))
  }, [])

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null))
    void refreshList()
  }, [refreshList])

  const loadResults = useCallback(async (id: string) => {
    const [f, s, b, c] = await Promise.all([
      api.findings(id).catch(() => [] as Finding[]),
      api.situation(id).catch(() => null),
      api.briefs(id).catch(() => [] as Brief[]),
      api.layers(id).catch(() => null),
    ])
    setFindings(f)
    setSituation(s)
    setBriefs(b)
    setCatalog(c)
    if (c) setEnabled((cur) => (Object.keys(cur).length ? cur : Object.fromEntries(c.layers.map((l) => [l.id, l.default]))))
  }, [])

  // load the active incident
  useEffect(() => {
    if (!activeId) {
      setIncident(null)
      setCatalog(null)
      setFindings([])
      setSituation(null)
      return
    }
    store.set('incident', activeId)
    setSelected(null)
    setFocus(null)
    setCatalog(null)
    let cancelled = false
    api
      .incident(activeId)
      .then((inc) => {
        if (cancelled) return
        setIncident(inc)
        const saved = Number(store.get(`horizon:${inc.id}`)) || null
        const h = saved !== null && saved < inc.duration_min ? saved : null
        setHorizon(h)
        setTimeMin(h ?? inc.duration_min)
      })
      .catch(() => {
        // the incident no longer exists (deleted): fall back to the empty state
        if (cancelled) return
        setIncident(null)
        setActiveId(null)
        store.set('incident', '')
      })
    void loadResults(activeId)
    return () => {
      cancelled = true
    }
  }, [activeId, loadResults])

  // follow a running build, then reload results
  useEffect(() => {
    if (!activeId) return
    let stop = false
    const tick = async () => {
      const s = await api.status(activeId).catch(() => null)
      if (stop) return
      setStatus(s)
      if (s?.state === 'running') window.setTimeout(tick, 2000)
      else if (s?.state === 'done') void loadResults(activeId)
    }
    // after a requested rebuild, give the background job time to mark itself running
    const first = window.setTimeout(tick, buildKick ? 1500 : 0)
    return () => {
      stop = true
      window.clearTimeout(first)
    }
  }, [activeId, loadResults, buildKick])

  const running = status?.state === 'running'

  const refreshWeather = async () => {
    if (!activeId) return
    try {
      await api.refreshWeather(activeId)
    } catch (e) {
      window.alert((e as Error).message)
      return
    }
    setStatus({ state: 'running', steps: [] })
    api.briefs(activeId).then(setBriefs).catch(() => undefined) // shows the "obsolète" banner now
    setBuildKick((k) => k + 1)
  }
  const runningStep = status?.steps.find((s) => s.state === 'running')?.name
  const step = runningStep === 'dept_cache' ? 'préparation des données du département (une seule fois, quelques minutes)' : runningStep
  const latest = briefs.at(-1)
  const noteNeedsUpdate = !!latest && (latest.outdated || windowMismatch(latest, horizon))

  return (
    <div className={`shell${sbOff ? ' sb-off' : ''}`}>
      <Sidebar
        page={page}
        onPage={setPage}
        findingsCount={inWindow(findings, horizon).length}
        noteNeedsUpdate={noteNeedsUpdate}
        incident={incident}
        horizon={horizon}
        onHorizon={changeHorizon}
        onOpenIncidents={() => {
          setNewFire(false)
          setModal(true)
        }}
        onNewIncident={() => {
          setNewFire(true)
          setModal(true)
        }}
        collapsed={sbOff}
        onToggleCollapsed={() => fold(sbOff, setSbOff, 'sb-off')}
      />
      <div className={`content${page === 'summary' ? ' fit' : ''}`}>
        <div className="ph">
          <div className="ph-text">
            <h1>{TITLES[tab]}</h1>
            <p>
              {incident ? `${incident.name.replace(/\s*-\s*t0.*$/i, '')} · analyse ${fmtWindow(horizon)}` : 'Aucun sinistre ouvert'}
            </p>
          </div>
          <div className="ph-actions">
            {page !== 'summary' && (
              <button className="icon-btn" onClick={() => fold(panelOff, setPanelOff, 'panel-off')} aria-label={panelOff ? 'Afficher le panneau' : 'Masquer le panneau'} title={panelOff ? 'Afficher le panneau' : 'Masquer le panneau'}>
                {panelOff ? <PanelRightOpen size={18} /> : <PanelRightClose size={18} />}
              </button>
            )}
            <button className="tb-user" onClick={() => setProfileOpen(true)} title="Profil">
              <span className="avatar" aria-hidden>
                {photo ? <img src={photo} alt="" /> : initials(user)}
              </span>
              <span>
                <b>{user.split('@')[0]}</b>
                <small>Voir le profil</small>
              </span>
            </button>
          </div>
        </div>

        <div className={`board ${page === 'summary' ? 'is-dash' : 'is-section'}${panelOff ? ' side-off' : ''}${chatOpen ? ' chat-on' : ''}`}>
          <div className="map-area card">
            {catalog && (
              <LayerPanel
                layers={catalog.layers}
                enabled={enabled}
                onToggle={(id) => setEnabled((e) => ({ ...e, [id]: !e[id] }))}
                basemap={basemap}
                onBasemap={setBasemap}
                brightness={brightness}
                onBrightness={setBrightness}
                weather={incident && <WeatherCard inline weather={situation?.weather} timeMin={timeMin} onRefresh={() => void refreshWeather()} refreshing={running} />}
              />
            )}
            <MapView
              incidentId={activeId}
              t0={incident?.t0}
              catalog={catalog}
              enabled={enabled}
              timeMin={timeMin}
              basemap={basemap}
              brightness={brightness}
              focus={focus}
              selected={selected}
            />
            <Legend enabled={enabled} durationH={(incident?.duration_min ?? 720) / 60} />
            {incident && <TimeSlider durationMin={horizon ?? incident.duration_min} value={timeMin} t0={incident.t0} onChange={setTimeMin} />}
            {running && (
              <div className="map-card build-banner" role="status">
                <Orb state="working" label="Analyse en cours" /> Analyse en cours{step ? ` · ${step}` : ''}…
              </div>
            )}
            {!activeId && (
              <div className="map-card build-banner">
                <button className="btn primary" onClick={() => setModal(true)}>
                  Ouvrir ou créer un sinistre
                </button>
              </div>
            )}
          </div>
          {activeId && page === 'summary' && <Dashboard situation={situation} t0={incident?.t0} horizon={horizon} briefs={briefs} onGo={setPage} />}
          {activeId && <ChatWidget incidentId={activeId} focus={focus} horizon={horizon} onClearFocus={() => setFocus(null)} open={chatOpen} onToggle={() => setChatOpen((o) => !o)} />}
          {activeId && (
            <SidePanel
              incidentId={activeId}
              situation={situation}
              t0={incident?.t0}
              horizon={horizon}
              findings={findings}
              dataGaps={situation?.data_gaps ?? []}
              briefs={briefs}
              selected={selected}
              onSelect={(f) => {
                setSelected(f)
                setFocus(null)
              }}
              onBriefsChanged={() => api.briefs(activeId).then(setBriefs).catch(() => undefined)}
              tab={tab}
              onTab={setPage}
            />
          )}
        </div>
      </div>
      {profileOpen && (
        <div className="overlay" onClick={() => setProfileOpen(false)}>
          <div className="modal profile-modal" role="dialog" aria-label="Profil" onClick={(e) => e.stopPropagation()}>
            <div className="modal-head">
              <h2>Profil</h2>
              <button className="icon-btn" onClick={() => setProfileOpen(false)} aria-label="Fermer">
                <X size={18} />
              </button>
            </div>
            <div className="modal-body">
              <Profile
                user={user}
                photo={photo}
                onPhotoChanged={() => setPhotoV((v) => v + 1)}
                incidents={incidents}
                theme={theme}
                onToggleTheme={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
                onLogout={onLogout}
              />
            </div>
          </div>
        </div>
      )}
      {modal && (
        <IncidentModal
          startNew={newFire}
          incidents={incidents}
          health={health}
          activeId={activeId}
          onSelect={(id, horizonMin) => {
            if (horizonMin !== undefined) store.set(`horizon:${id}`, horizonMin === null ? '' : String(horizonMin))
            if (id !== activeId) {
              setEnabled({})
              setActiveId(id)
            }
          }}
          onChanged={() => void refreshList()}
          onClose={() => setModal(false)}
        />
      )}
    </div>
  )
}
