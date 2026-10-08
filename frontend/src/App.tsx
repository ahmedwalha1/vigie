import { useEffect, useState } from 'react'
import { Flame, Moon, Sun, FolderPlus } from 'lucide-react'
import {
  type Brief,
  type ChatMessage,
  type Finding,
  type Incident,
  fetchHealth,
  getFindings,
  getIncident,
  listBriefs,
  listIncidents,
  getChatHistory,
  getSituation,
} from './api'
import { MapViewer } from './components/MapViewer'
import { TimeSlider } from './components/TimeSlider'
import { RightPanel } from './components/RightPanel'
import { IncidentModal } from './components/IncidentModal'

export function App() {
  const [theme, setTheme] = useState<'dark' | 'light'>('dark')
  const [isHealthOk, setIsHealthOk] = useState(false)
  const [incidents, setIncidents] = useState<Incident[]>([])
  const [activeIncidentId, setActiveIncidentId] = useState<string | null>(null)
  const [activeIncident, setActiveIncident] = useState<Incident | null>(null)

  // Incident data
  const [currentMin, setCurrentMin] = useState<number>(0)
  const [findings, setFindings] = useState<Finding[]>([])
  const [dataGaps, setDataGaps] = useState<string[]>([])
  const [briefs, setBriefs] = useState<Brief[]>([])
  const [chatHistory, setChatHistory] = useState<ChatMessage[]>([])
  const [selectedFinding, setSelectedFinding] = useState<Finding | null>(null)
  const [focusPoint, setFocusPoint] = useState<[number, number] | null>(null)

  const [isModalOpen, setIsModalOpen] = useState(false)
  const [activeLayers] = useState<Record<string, boolean>>({
    polygons: true,
    exposure: true,
    roads_cut: true,
    water: true,
    hazards: true,
  })

  // Theme effect
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
  }, [theme])

  // Initial load
  useEffect(() => {
    fetchHealth().then((h) => setIsHealthOk(h?.status === 'ok')).catch(() => setIsHealthOk(false))
    listIncidents().then((list) => {
      setIncidents(list)
      if (list.length > 0 && !activeIncidentId) {
        setActiveIncidentId(list[0].id)
      }
    })
  }, [])

  // Load active incident details
  const loadIncidentData = async (id: string) => {
    try {
      const inc = await getIncident(id)
      setActiveIncident(inc)
      setCurrentMin(inc.duration_min || 180)

      const sit = await getSituation(id)
      setDataGaps(sit?.data_gaps || [])

      const fList = await getFindings(id)
      setFindings(fList)

      const bList = await listBriefs(id)
      setBriefs(bList)

      const cList = await getChatHistory(id)
      setChatHistory(cList)
    } catch (e) {
      console.error(e)
    }
  }

  useEffect(() => {
    if (activeIncidentId) {
      loadIncidentData(activeIncidentId)
    }
  }, [activeIncidentId])

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
      {/* Top Navigation Bar */}
      <header
        style={{
          height: 52,
          background: 'var(--bg-secondary)',
          borderBottom: '1px solid var(--border-color)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '0 18px',
          zIndex: 20,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              color: 'var(--fire-orange)',
              fontWeight: 800,
              fontSize: 16,
              letterSpacing: '-0.02em',
            }}
          >
            <Flame size={22} />
            CELLULE DE PLANIFICATION
          </div>
          <span style={{ fontSize: 11, background: 'var(--bg-tertiary)', padding: '2px 8px', borderRadius: 10, color: 'var(--text-secondary)' }}>
            v0.1.0 • Sécurité Civile
          </span>
        </div>

        {/* Center: Incident Switcher */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <button
            onClick={() => setIsModalOpen(true)}
            style={{
              background: 'var(--bg-primary)',
              border: '1px solid var(--border-color)',
              color: 'var(--text-primary)',
              padding: '6px 14px',
              borderRadius: 6,
              fontSize: 13,
              fontWeight: 600,
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              cursor: 'pointer',
            }}
          >
            <FolderPlus size={16} color="var(--accent-blue)" />
            {activeIncident ? `${activeIncident.name} (${activeIncident.departement})` : 'Sélectionner un sinistre'}
          </button>
        </div>

        {/* Right: Status and Theme toggle */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, color: 'var(--text-secondary)' }}>
            <span
              style={{
                width: 8,
                height: 8,
                borderRadius: '50%',
                background: isHealthOk ? '#22c55e' : '#ef4444',
                boxShadow: isHealthOk ? '0 0 6px #22c55e' : 'none',
              }}
            />
            {isHealthOk ? 'Système opérationnel' : 'Serveur déconnecté'}
          </div>

          <button
            onClick={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
            style={{
              background: 'none',
              border: 'none',
              color: 'var(--text-secondary)',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
            }}
          >
            {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
          </button>
        </div>
      </header>

      {/* Main Content Area */}
      <div style={{ display: 'flex', flex: 1, position: 'relative', overflow: 'hidden' }}>
        {/* Map View */}
        <div style={{ flex: 1, position: 'relative', height: '100%' }}>
          <MapViewer
            incidentId={activeIncidentId}
            currentHourMin={currentMin}
            selectedFinding={selectedFinding}
            activeLayers={activeLayers}
            focusPoint={focusPoint}
            onSetFocusPoint={setFocusPoint}
          />

          {/* Time Slider */}
          <TimeSlider
            durationMin={activeIncident?.duration_min || 720}
            currentMin={currentMin}
            onChange={setCurrentMin}
          />
        </div>

        {/* Right Panel Tabs */}
        {activeIncidentId && (
          <RightPanel
            incidentId={activeIncidentId}
            findings={findings}
            dataGaps={dataGaps}
            briefs={briefs}
            chatHistory={chatHistory}
            selectedFinding={selectedFinding}
            onSelectFinding={setSelectedFinding}
            focusPoint={focusPoint}
            onRefreshData={() => loadIncidentData(activeIncidentId)}
          />
        )}
      </div>

      {/* Incident Modal */}
      <IncidentModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        incidents={incidents}
        activeIncidentId={activeIncidentId}
        onSelectIncident={(id) => {
          setActiveIncidentId(id)
          loadIncidentData(id)
        }}
        onCreated={(newInc) => {
          setIncidents((prev) => [newInc, ...prev])
          setActiveIncidentId(newInc.id)
        }}
      />
    </div>
  )
}

export default App
