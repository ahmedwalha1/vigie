import { useRef, useState, type FormEvent } from 'react'
import { Camera, Flame, KeyRound } from 'lucide-react'
import { auth } from '../../api/client'
import type { Incident } from '../../api/types'
import { fmtT0 } from '../../lib/format'

interface Props {
  user: string
  /** Photo URL, or null to show the initials. */
  photo: string | null
  onPhotoChanged: () => void
  incidents: Incident[]
  onOpen: (id: string) => void
}

export const initials = (user: string) =>
  user
    .split('@')[0]
    .split(/[._-]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join('') || '?'

/** The signed-in user's page: photo, password change, and the fires they created. */
export function Profile({ user, photo, onPhotoChanged, incidents, onOpen }: Props) {
  const fileRef = useRef<HTMLInputElement>(null)
  const [photoMsg, setPhotoMsg] = useState('')
  const [pw, setPw] = useState({ current: '', next: '', confirm: '' })
  const [pwMsg, setPwMsg] = useState<{ ok: boolean; text: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const mine = incidents.filter((i) => i.created_by === user)
  const unowned = incidents.filter((i) => !i.created_by).length

  const upload = async (f: File | undefined) => {
    if (!f) return
    setPhotoMsg('')
    try {
      await auth.uploadPhoto(f)
      onPhotoChanged()
      setPhotoMsg('Photo mise à jour.')
    } catch (e) {
      setPhotoMsg((e as Error).message)
    }
  }

  const changePassword = async (e: FormEvent) => {
    e.preventDefault()
    if (pw.next !== pw.confirm) return setPwMsg({ ok: false, text: 'Les deux nouveaux mots de passe ne sont pas identiques.' })
    setBusy(true)
    setPwMsg(null)
    try {
      await auth.changePassword(pw.current, pw.next)
      setPw({ current: '', next: '', confirm: '' })
      setPwMsg({ ok: true, text: 'Mot de passe modifié.' })
    } catch (err) {
      setPwMsg({ ok: false, text: (err as Error).message })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="profile">
      <section className="card pf-id">
        <div className="pf-photo">
          {photo ? <img src={photo} alt="Photo de profil" /> : <span aria-hidden>{initials(user)}</span>}
          <button className="round" onClick={() => fileRef.current?.click()} aria-label="Changer la photo" title="Changer la photo">
            <Camera size={16} />
          </button>
          <input ref={fileRef} type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={(e) => upload(e.target.files?.[0])} />
        </div>
        <h2>{user}</h2>
        <p className="muted">Cellule de planification</p>
        <p className="pf-stat">
          <b>{mine.length}</b> sinistre{mine.length > 1 ? 's' : ''} créé{mine.length > 1 ? 's' : ''}
        </p>
        {photoMsg && <p className="pf-msg">{photoMsg}</p>}
        <p className="pf-hint">PNG, JPEG ou WebP, 2 Mo au plus.</p>
      </section>

      <section className="card pf-pw">
        <header className="card-h">
          <h3>
            <KeyRound size={17} aria-hidden /> Mot de passe
          </h3>
        </header>
        <form onSubmit={changePassword}>
          <label>
            Mot de passe actuel
            <input type="password" autoComplete="current-password" value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} required />
          </label>
          <label>
            Nouveau mot de passe <small>8 caractères minimum</small>
            <input type="password" autoComplete="new-password" minLength={8} value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} required />
          </label>
          <label>
            Confirmer le nouveau mot de passe
            <input type="password" autoComplete="new-password" minLength={8} value={pw.confirm} onChange={(e) => setPw({ ...pw, confirm: e.target.value })} required />
          </label>
          {pwMsg && <p className={`pf-msg${pwMsg.ok ? ' ok' : ' err'}`}>{pwMsg.text}</p>}
          <button className="pill primary" disabled={busy}>
            {busy ? 'Modification…' : 'Changer le mot de passe'}
          </button>
        </form>
      </section>

      <section className="card pf-fires">
        <header className="card-h">
          <h3>Mes sinistres</h3>
        </header>
        {mine.length ? (
          <ul className="pf-list">
            {mine.map((i) => (
              <li key={i.id}>
                <Flame size={18} aria-hidden />
                <span>
                  <b>{i.name}</b>
                  <small>
                    Département {i.departement} · {Math.round(i.duration_min / 60)} h simulées · créé le {fmtT0(i.created_at)}
                  </small>
                </span>
                <button className="pill sm" onClick={() => onOpen(i.id)}>
                  Ouvrir
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">Vous n'avez pas encore créé de sinistre.</p>
        )}
        {unowned > 0 && (
          <p className="pf-hint">
            {unowned} sinistre{unowned > 1 ? 's' : ''} créé{unowned > 1 ? 's' : ''} avant le suivi des comptes, visible{unowned > 1 ? 's' : ''} dans « Sinistres ».
          </p>
        )}
      </section>
    </div>
  )
}
