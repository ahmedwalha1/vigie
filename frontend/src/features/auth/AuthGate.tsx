import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { Check, Eye, EyeOff, KeyRound, UserPlus } from 'lucide-react'
import { UNAUTH_EVENT, auth } from '../../api/client'

interface Props {
  children: (user: string, onLogout: () => void) => ReactNode
}

/** Shows the app once signed in; otherwise the login / sign-up screen. */
export function AuthGate({ children }: Props) {
  const [user, setUser] = useState<string | null>(null)
  const [checking, setChecking] = useState(true)

  useEffect(() => {
    auth
      .me()
      .then((me) => setUser(me?.username ?? null))
      .catch(() => setUser(null))
      .finally(() => setChecking(false))
    const gone = () => setUser(null)
    window.addEventListener(UNAUTH_EVENT, gone)
    return () => window.removeEventListener(UNAUTH_EVENT, gone)
  }, [])

  const logout = useCallback(() => {
    void auth.logout().finally(() => setUser(null))
  }, [])

  if (checking) return <div className="auth-screen" aria-busy="true" />
  if (!user) return <LoginScreen onSignedIn={setUser} />
  return <>{children(user, logout)}</>
}

function PasswordField({ label, value, onChange, autoComplete, id }: { label: string; value: string; onChange: (v: string) => void; autoComplete: string; id: string }) {
  const [shown, setShown] = useState(false)
  return (
    <div className="auth-field">
      <label htmlFor={id}>{label}</label>
      <div className="pw-wrap">
        <input id={id} type={shown ? 'text' : 'password'} value={value} onChange={(e) => onChange(e.target.value)} autoComplete={autoComplete} />
        <button type="button" className="pw-eye" onClick={() => setShown(!shown)} aria-label={shown ? 'Masquer le mot de passe' : 'Afficher le mot de passe'} aria-pressed={shown}>
          {shown ? <EyeOff size={18} /> : <Eye size={18} />}
        </button>
      </div>
    </div>
  )
}

function Rule({ ok, children }: { ok: boolean; children: string }) {
  return (
    <li className={ok ? 'ok' : ''}>
      <Check size={13} /> {children}
    </li>
  )
}

const USERNAME_OK = /^[a-z0-9][a-z0-9._@+-]{2,63}$/

function LoginScreen({ onSignedIn }: { onSignedIn: (u: string) => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    const name = username.trim().toLowerCase()
    if (!name || !password) {
      setError('Renseignez l’identifiant et le mot de passe')
      return
    }
    if (mode === 'register') {
      if (!USERNAME_OK.test(name)) {
        setError('Identifiant invalide : 3 caractères minimum, sans espace ni accent (lettres, chiffres, . _ - @ +)')
        return
      }
      if (password.length < 8) {
        setError('Le mot de passe doit contenir au moins 8 caractères')
        return
      }
      if (password !== confirm) {
        setError('Les deux mots de passe ne correspondent pas')
        return
      }
    }
    setBusy(true)
    try {
      const r = mode === 'login' ? await auth.login(name, password) : await auth.register(name, password)
      onSignedIn(r.username)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth-screen">
      <form className="auth-card" onSubmit={submit} noValidate>
        <div className="auth-logos">
          <img src="/brand/edhec-white.png" alt="EDHEC Business School" />
          <span className="brand-sep" />
          <img src="/brand/climateinnov-white.png" alt="Climate Innov" />
        </div>
        <h1>Vigie</h1>
        <p className="auth-sub">Feux de forêt · aide à la décision</p>
        <div className="auth-tabs" role="tablist">
          <button type="button" role="tab" aria-selected={mode === 'login'} onClick={() => { setMode('login'); setError('') }}>
            <KeyRound size={15} /> Connexion
          </button>
          <button type="button" role="tab" aria-selected={mode === 'register'} onClick={() => { setMode('register'); setError('') }}>
            <UserPlus size={15} /> Créer un compte
          </button>
        </div>
        <div className="auth-field">
          <label htmlFor="auth-user">{mode === 'login' ? 'Identifiant' : 'Choisissez un identifiant'}</label>
          <input id="auth-user" value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" autoCapitalize="none" spellCheck={false} autoFocus />
          {mode === 'register' && <small>3 caractères minimum, sans espace ni accent. Votre adresse e-mail convient.</small>}
        </div>
        <PasswordField id="auth-pass" label={mode === 'login' ? 'Mot de passe' : 'Choisissez un mot de passe'} value={password} onChange={setPassword} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} />
        {mode === 'register' && (
          <>
            <PasswordField id="auth-confirm" label="Confirmez le mot de passe" value={confirm} onChange={setConfirm} autoComplete="new-password" />
            <ul className="pw-rules" aria-live="polite">
              <Rule ok={password.length >= 8}>8 caractères minimum</Rule>
              <Rule ok={confirm.length > 0 && password === confirm}>Les deux mots de passe sont identiques</Rule>
            </ul>
          </>
        )}
        {error && <div className="auth-error" role="alert">{error}</div>}
        <button className="auth-submit" disabled={busy}>
          {busy ? 'Veuillez patienter…' : mode === 'login' ? 'Se connecter' : 'Créer mon compte'}
        </button>
      </form>
    </main>
  )
}
