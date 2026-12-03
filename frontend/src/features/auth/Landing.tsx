import type { ReactNode } from 'react'
import { Logo } from '../../components/Logo'
import { PERIMETERS, PRODUCT } from '../../lib/brand'

const PRINCIPLES = ['Chiffres calculés, jamais inventés', 'Doctrine citée avec sa page', 'IA locale, aucune donnée envoyée', 'Le commandant décide']

/** Sign-in page, one screen: the real fire fronts drawing themselves on the left; promise, sign-in and principles on the right. */
export function Landing({ children }: { children: ReactNode }) {
  return (
    <div className="lp">
      <div className="lp-visual" aria-hidden>
        <span className="lp-brand">
          <Logo size={30} />
          {PRODUCT}
        </span>
        <svg viewBox="120 40 760 620" className="lp-iso">
          {[...PERIMETERS].reverse().map((d, i) => (
            <path key={d.slice(0, 12)} d={d} pathLength={1} className={`iso iso-${3 - i}`} strokeLinejoin="round" />
          ))}
        </svg>
        <span className="lp-cap">Fronts d'une simulation réelle (Ribaute, Aude) à H+2, H+4, H+8 et H+12</span>
      </div>
      <main className="lp-side">
        <div className="brand-logos">
          <img className="edhec" src="/brand/edhec-white.png" alt="EDHEC Business School" />
          <img className="climate" src="/brand/climateinnov-white.png" alt="Climate Innov" />
        </div>
        <div className="lp-main">
          <span className="eyebrow">Aide à la décision · feux de forêt</span>
          <h1>Anticiper le feu, heure par heure.</h1>
          <p className="lp-lead">
            {PRODUCT} transforme une simulation de propagation en situation claire pour la cellule de planification, puis prépare la note du commandant des opérations de secours.
          </p>
          {children}
        </div>
        <ul className="lp-principles">
          {PRINCIPLES.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      </main>
    </div>
  )
}
