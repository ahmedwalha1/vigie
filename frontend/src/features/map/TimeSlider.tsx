import { useEffect, useRef, useState, type CSSProperties } from 'react'
import { Pause, Play } from 'lucide-react'
import { fmtClock, fmtElapsed } from '../../lib/format'
import { HOUR_STOPS } from './layers'

interface Props {
  durationMin: number
  value: number
  t0: string | undefined
  onChange: (min: number) => void
}

const SPEEDS = [1, 2, 4] as const

export function TimeSlider({ durationMin, value, t0, onChange }: Props) {
  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState<(typeof SPEEDS)[number]>(1)
  const valueRef = useRef(value)
  valueRef.current = value

  // 1 s of playback = 30 simulated minutes at 1x
  useEffect(() => {
    if (!playing) return
    const id = window.setInterval(() => {
      const next = valueRef.current + (30 * speed) / 5
      if (next >= durationMin) {
        onChange(durationMin)
        setPlaying(false)
      } else onChange(next)
    }, 200)
    return () => window.clearInterval(id)
  }, [playing, speed, durationMin, onChange])

  const hours = Math.max(1, Math.round(durationMin / 60))
  const clock = fmtClock(t0, value)
  // the track shows the fire's hour colours over the slider's range: it is the legend of the fronts
  const ramp = `linear-gradient(90deg, ${HOUR_STOPS.map(([h, c]) => `${c} ${((100 * h * 60) / durationMin).toFixed(1)}%`).join(', ')})`
  return (
    <div className="map-card slider-bar">
      <button
        className="play"
        aria-label={playing ? 'Pause' : 'Lecture'}
        onClick={() => {
          if (!playing && value >= durationMin) onChange(0)
          setPlaying((p) => !p)
        }}
      >
        {playing ? <Pause size={18} /> : <Play size={18} />}
      </button>
      <div className="slider-track" style={{ '--ramp': ramp } as CSSProperties} title="Les couleurs de la barre sont celles des fronts sur la carte">
        <input
          type="range"
          min={0}
          max={durationMin}
          step={5}
          value={value}
          aria-label="Temps de la simulation"
          onChange={(e) => onChange(Number(e.target.value))}
        />
        <div className="slider-ticks" aria-hidden>
          {Array.from({ length: hours + 1 }, (_, i) => (
            <span key={i}>{i}h</span>
          ))}
        </div>
      </div>
      <div className="slider-time mono">
        <strong>{fmtElapsed(value)}</strong>
        <span>{clock ? `à ${clock}` : ''}</span>
      </div>
      <button className="chip" onClick={() => setSpeed((s) => SPEEDS[(SPEEDS.indexOf(s) + 1) % SPEEDS.length])} aria-label="Vitesse de lecture">
        {speed}×
      </button>
    </div>
  )
}
