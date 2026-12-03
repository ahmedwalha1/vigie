import { ThinkingOrb, type OrbState } from 'thinking-orbs'

const reduceMotion = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

/** The "AI is working" mark: thinking-orbs in the brand ink (maroon, champagne in dark mode), still under reduced motion. */
export function Orb({ state, size = 20, label }: { state: OrbState; size?: 20 | 32 | 64; label: string }) {
  const dark = typeof document !== 'undefined' && document.documentElement.dataset.theme === 'dark'
  return <ThinkingOrb state={state} size={size} color={dark ? '#e3c893' : '#551530'} paused={reduceMotion} role="img" aria-label={label} />
}
