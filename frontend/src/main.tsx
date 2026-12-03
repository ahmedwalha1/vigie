import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import 'maplibre-gl/dist/maplibre-gl.css'
import './styles/tokens.css'
import './styles/app.css'
import './styles/dashboard.css'
import App from './App.tsx'
import { AuthGate } from './features/auth/AuthGate.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <AuthGate>{(user, onLogout) => <App user={user} onLogout={onLogout} />}</AuthGate>
  </StrictMode>,
)
